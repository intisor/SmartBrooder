import argparse
import json
import sys
import threading
import time
from datetime import datetime
import cv2
import numpy as np
import requests


def parse_args():
    parser = argparse.ArgumentParser(
        description="PoultryGuard V1 - Top-Down Flock Activity & Spatial Distribution Engine"
    )
    parser.add_argument(
        "--source",
        type=str,
        default="0",
        help="Video source: webcam index (e.g. 0), video file path, or stream URL (e.g. http://127.0.0.1:81/stream)",
    )
    parser.add_argument(
        "--telemetry-url",
        type=str,
        default="http://127.0.0.1:5000/api/telemetry",
        help="Endpoint to POST JSON telemetry to Flask dashboard",
    )
    parser.add_argument(
        "--low-seconds",
        type=float,
        default=10.0,
        help="Sustained seconds below threshold before declaring LOW_ACTIVITY",
    )
    parser.add_argument(
        "--stampede-seconds",
        type=float,
        default=2.0,
        help="Sustained seconds above threshold before declaring HIGH_ACTIVITY_STAMPEDE",
    )
    parser.add_argument(
        "--no-gui",
        action="store_true",
        help="Run headless without opening OpenCV GUI windows",
    )
    return parser.parse_args()


def post_telemetry_async(url, payload):
    """Dispatch telemetry asynchronously to prevent network latency from stalling video capture."""
    def _worker():
        try:
            requests.post(url, json=payload, timeout=0.5)
        except Exception:
            pass

    threading.Thread(target=_worker, daemon=True).start()


def create_concentric_masks(h, w, r1_ratio=0.32, r2_ratio=0.68):
    """
    Creates circular concentric zone masks for a top-down brooder view:
    - Zone 1: Center Heat Zone (inner circle directly under lamp)
    - Zone 2: Middle Feeding & Comfort Ring (doughnut ring)
    - Zone 3: Outer Perimeter / Wall Ring (edges near brooder guard)
    """
    center_x = w // 2
    center_y = h // 2
    max_dim = min(w, h)

    r1 = int((max_dim / 2) * r1_ratio)
    r2 = int((max_dim / 2) * r2_ratio)

    y_grid, x_grid = np.ogrid[:h, :w]
    dist_from_center = np.sqrt((x_grid - center_x) ** 2 + (y_grid - center_y) ** 2)

    mask_heat = dist_from_center <= r1
    mask_mid = (dist_from_center > r1) & (dist_from_center <= r2)
    mask_outer = dist_from_center > r2

    return mask_heat, mask_mid, mask_outer, (center_x, center_y, r1, r2)


def main():
    args = parse_args()

    # Parse video source
    source = args.source
    if source.isdigit():
        source = int(source)

    cap = cv2.VideoCapture(source)
    if not cap.isOpened():
        offline_payload = {
            "activity_score": 0.0,
            "activity_status": "CAMERA_OFFLINE",
            "distribution_status": "EVEN_DISTRIBUTION",
            "huddling_ratio": 0.0,
            "asymmetry_index": 0.0,
            "zones": {"heat_center": 0.0, "comfort_mid": 0.0, "outer_wall": 1.0},
            "source": "cv",
            "timestamp": datetime.now().isoformat(),
        }
        print(json.dumps(offline_payload), flush=True)
        if args.telemetry_url:
            post_telemetry_async(args.telemetry_url, offline_payload)
        sys.exit(1)

    fgbg = cv2.createBackgroundSubtractorMOG2(history=300, varThreshold=25, detectShadows=False)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))

    last_loop_time = time.time()
    last_telemetry_time = 0.0
    low_activity_duration = 0.0
    stampede_duration = 0.0
    smoothed_score = 0.0
    current_status = "NORMAL"

    prev_gray = None

    # Pre-generate concentric zone masks for 640x480 resolution
    mask_heat, mask_mid, mask_outer, zone_geom = create_concentric_masks(480, 640)
    cx, cy, r1, r2 = zone_geom

    print(f"PoultryGuard Spatial & Activity Engine active [Source: {args.source}]")
    print("Concentric Brooder Zones: Center Heat Lamp | Mid Comfort | Outer Wall")
    print("Press 'q' in video window to exit.")

    while True:
        ret, frame = cap.read()
        now = time.time()
        dt = max(1e-4, now - last_loop_time)
        last_loop_time = now

        if not ret:
            offline_payload = {
                "activity_score": 0.0,
                "activity_status": "CAMERA_OFFLINE",
                "distribution_status": "EVEN_DISTRIBUTION",
                "huddling_ratio": 0.0,
                "asymmetry_index": 0.0,
                "zones": {"heat_center": 0.0, "comfort_mid": 0.0, "outer_wall": 1.0},
                "source": "cv",
                "timestamp": datetime.now().isoformat(),
            }
            print(json.dumps(offline_payload), flush=True)
            if args.telemetry_url:
                post_telemetry_async(args.telemetry_url, offline_payload)

            # Auto-reconnection logic for live network streams
            if isinstance(source, str) and source.startswith("http"):
                print(f"[Warning] Stream disconnected. Reconnecting to {source} in 2.0s...", flush=True)
                time.sleep(2.0)
                cap.release()
                cap = cv2.VideoCapture(source)
                continue

            # Loop local recorded video files
            if isinstance(source, str) and not source.startswith("http"):
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                continue
            break

        proc_frame = cv2.resize(frame, (640, 480))
        gray = cv2.cvtColor(proc_frame, cv2.COLOR_BGR2GRAY)

        # -------------------------------------------------------------
        # Brooder Lamp & Global Flash Compensation Filter
        # -------------------------------------------------------------
        is_lighting_shift = False
        if prev_gray is not None:
            frame_diff = cv2.absdiff(prev_gray, gray)
            high_change_pixels = np.count_nonzero(frame_diff > 35)
            if high_change_pixels > (gray.size * 0.75):
                is_lighting_shift = True
                fgbg.apply(proc_frame, learningRate=0.7)

        prev_gray = gray.copy()

        if is_lighting_shift:
            raw_score = smoothed_score
            fgmask = np.zeros((480, 640), dtype=np.uint8)
        else:
            fgmask = fgbg.apply(proc_frame)
            fgmask = cv2.morphologyEx(fgmask, cv2.MORPH_OPEN, kernel)
            fgmask = cv2.morphologyEx(fgmask, cv2.MORPH_DILATE, kernel)

            non_zero_count = cv2.countNonZero(fgmask)
            total_pixels = fgmask.shape[0] * fgmask.shape[1]
            raw_score = non_zero_count / total_pixels

        instant_score = min(1.0, raw_score * 3.5)
        smoothed_score = round(float((0.75 * smoothed_score) + (0.25 * instant_score)), 3)

        # -------------------------------------------------------------
        # Spatial Distribution & Huddling Analysis
        # -------------------------------------------------------------
        # Quantify active pixels in each concentric brooder zone
        fg_heat = np.count_nonzero(fgmask[mask_heat])
        fg_mid = np.count_nonzero(fgmask[mask_mid])
        fg_outer = np.count_nonzero(fgmask[mask_outer])
        total_fg = fg_heat + fg_mid + fg_outer

        if total_fg > 10:
            heat_ratio = round(fg_heat / total_fg, 2)
            mid_ratio = round(fg_mid / total_fg, 2)
            outer_ratio = round(max(0.0, 1.0 - heat_ratio - mid_ratio), 2)
        else:
            # Baseline resting distribution
            heat_ratio, mid_ratio, outer_ratio = 0.35, 0.45, 0.20

        # Spatial Asymmetry Index for Draft Detection (Aviagen/Cobb Canonical Pattern 4)
        left_fg = np.count_nonzero(fgmask[:, :cx])
        right_fg = np.count_nonzero(fgmask[:, cx:])
        lateral_total = left_fg + right_fg
        asymmetry_index = round(abs(left_fg - right_fg) / max(1, lateral_total), 2)

        # Classify spatial behavior based on huddling ratio and lateral draft asymmetry
        if asymmetry_index >= 0.48 and heat_ratio < 0.60:
            distribution_status = "ASYMMETRIC_DRAFT_CLUSTER"
            dist_color = (0, 165, 255)  # Orange (Draft detected)
        elif heat_ratio >= 0.60:
            distribution_status = "HEAT_ZONE_HUDDLING"
            dist_color = (0, 215, 255)  # Amber / Yellow
        elif outer_ratio >= 0.50:
            distribution_status = "PERIMETER_AVOIDANCE"
            dist_color = (0, 0, 255)    # Red (avoiding hot lamp)
        else:
            distribution_status = "EVEN_DISTRIBUTION"
            dist_color = (0, 255, 0)    # Green (comfortable)

        # -------------------------------------------------------------
        # Temporal Hysteresis State Machine
        # -------------------------------------------------------------
        if smoothed_score < 0.05:
            low_activity_duration += dt
            stampede_duration = max(0.0, stampede_duration - dt * 2)
        elif smoothed_score > 0.45:
            stampede_duration += dt
            low_activity_duration = max(0.0, low_activity_duration - dt * 2)
        else:
            low_activity_duration = max(0.0, low_activity_duration - dt)
            stampede_duration = max(0.0, stampede_duration - dt)

        if low_activity_duration >= args.low_seconds:
            current_status = "LOW_ACTIVITY"
            status_color = (0, 215, 255)
        elif stampede_duration >= args.stampede_seconds:
            current_status = "HIGH_ACTIVITY_STAMPEDE"
            status_color = (0, 0, 255)
        else:
            current_status = "NORMAL"
            status_color = (0, 255, 0)

        # -------------------------------------------------------------
        # Periodic Telemetry Dispatch (1.0s throttle)
        # -------------------------------------------------------------
        if now - last_telemetry_time >= 1.0:
            payload = {
                "activity_score": smoothed_score,
                "activity_status": current_status,
                "distribution_status": distribution_status,
                "huddling_ratio": heat_ratio,
                "asymmetry_index": asymmetry_index,
                "zones": {
                    "heat_center": heat_ratio,
                    "comfort_mid": mid_ratio,
                    "outer_wall": outer_ratio,
                },
                "source": "cv",
                "timestamp": datetime.now().isoformat(),
            }
            print(json.dumps(payload), flush=True)
            if args.telemetry_url:
                post_telemetry_async(args.telemetry_url, payload)
            last_telemetry_time = now

        # -------------------------------------------------------------
        # HUD Overlay & Brooder Concentric Zone Visualizer
        # -------------------------------------------------------------
        if not args.no_gui:
            # Draw concentric zone rings on live feed
            cv2.circle(proc_frame, (cx, cy), r1, (0, 165, 255), 2)  # Heat zone ring (Orange)
            cv2.circle(proc_frame, (cx, cy), r2, (100, 255, 100), 1)  # Comfort boundary (Light green)

            # HUD Background Box
            overlay = proc_frame.copy()
            cv2.rectangle(overlay, (10, 10), (500, 140), (15, 20, 15), -1)
            cv2.addWeighted(overlay, 0.72, proc_frame, 0.28, 0, proc_frame)

            cv2.putText(proc_frame, "PoultryGuard - Top-Down Brooder Monitor", (20, 32),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)
            cv2.putText(proc_frame, f"Motion: {smoothed_score:.3f} ({current_status})", (20, 58),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.60, status_color, 2, cv2.LINE_AA)
            cv2.putText(proc_frame, f"Spatial: {distribution_status}", (20, 84),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.60, dist_color, 2, cv2.LINE_AA)

            # Zone breakdown percentage bar
            zone_text = f"Heat Zone: {int(heat_ratio*100)}% | Feeding: {int(mid_ratio*100)}% | Perimeter: {int(outer_ratio*100)}%"
            cv2.putText(proc_frame, zone_text, (20, 110), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (220, 220, 220), 1)

            # Progress indicators for sustained timers
            if low_activity_duration > 0 and current_status != "LOW_ACTIVITY":
                subtext = f"Low motion: {low_activity_duration:.1f}s / {args.low_seconds:.0f}s"
                cv2.putText(proc_frame, subtext, (20, 130), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (180, 180, 180), 1)
            elif stampede_duration > 0 and current_status != "HIGH_ACTIVITY_STAMPEDE":
                subtext = f"Agitation: {stampede_duration:.1f}s / {args.stampede_seconds:.0f}s"
                cv2.putText(proc_frame, subtext, (20, 130), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (0, 165, 255), 1)

            cv2.imshow("PoultryGuard - Live Feed (Top-Down)", proc_frame)
            cv2.imshow("PoultryGuard - Motion Mask", fgmask)

            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

    cap.release()
    if not args.no_gui:
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
