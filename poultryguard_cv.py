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
    parser = argparse.ArgumentParser(description="PoultryGuard V1 - Computer Vision Flock Activity Engine")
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
    """Dispatch telemetry asynchronously to avoid blocking the video processing loop."""
    def _worker():
        try:
            requests.post(url, json=payload, timeout=0.5)
        except Exception:
            # Flask server may be offline or starting up; ignore silently
            pass

    threading.Thread(target=_worker, daemon=True).start()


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
            "timestamp": datetime.now().isoformat(),
        }
        print(json.dumps(offline_payload), flush=True)
        if args.telemetry_url:
            post_telemetry_async(args.telemetry_url, offline_payload)
        sys.exit(1)

    # Initialize MOG2 background subtractor
    fgbg = cv2.createBackgroundSubtractorMOG2(history=300, varThreshold=25, detectShadows=False)

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))

    # Hysteresis state tracking
    last_loop_time = time.time()
    last_telemetry_time = 0.0
    low_activity_duration = 0.0
    stampede_duration = 0.0
    smoothed_score = 0.0
    current_status = "NORMAL"

    prev_gray = None

    print(f"PoultryGuard CV Engine active [Source: {args.source}]")
    print(f"Telemetry destination: {args.telemetry_url}")
    print("Press 'q' in video window to exit.")

    while True:
        ret, frame = cap.read()
        now = time.time()
        dt = max(1e-4, now - last_loop_time)
        last_loop_time = now

        if not ret:
            # Handle end-of-video or disconnect
            offline_payload = {
                "activity_score": 0.0,
                "activity_status": "CAMERA_OFFLINE",
                "timestamp": datetime.now().isoformat(),
            }
            print(json.dumps(offline_payload), flush=True)
            if args.telemetry_url:
                post_telemetry_async(args.telemetry_url, offline_payload)

            # If looping video file, rewind
            if isinstance(source, str) and not source.startswith("http"):
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                continue
            break

        proc_frame = cv2.resize(frame, (640, 480))
        gray = cv2.cvtColor(proc_frame, cv2.COLOR_BGR2GRAY)

        # -------------------------------------------------------------
        # Brooder Lamp & Global Flash Compensation Filter
        # -------------------------------------------------------------
        # If mean frame luminance jumps drastically across >80% of pixels,
        # it is a heating lamp or room switch, not flock stampede.
        is_lighting_shift = False
        if prev_gray is not None:
            frame_diff = cv2.absdiff(prev_gray, gray)
            high_change_pixels = np.count_nonzero(frame_diff > 35)
            total_pixels = gray.size
            if high_change_pixels > (total_pixels * 0.75):
                is_lighting_shift = True
                # Fast adapt background model to absorb lighting change
                fgbg.apply(proc_frame, learningRate=0.7)

        prev_gray = gray.copy()

        if is_lighting_shift:
            # Suppress false motion surge from lamp switch
            raw_score = smoothed_score
            fgmask = np.zeros((480, 640), dtype=np.uint8)
        else:
            fgmask = fgbg.apply(proc_frame)
            fgmask = cv2.morphologyEx(fgmask, cv2.MORPH_OPEN, kernel)
            fgmask = cv2.morphologyEx(fgmask, cv2.MORPH_DILATE, kernel)

            non_zero_count = cv2.countNonZero(fgmask)
            total_pixels = fgmask.shape[0] * fgmask.shape[1]
            raw_score = non_zero_count / total_pixels

        # Normalize score into [0.0, 1.0]
        instant_score = min(1.0, raw_score * 3.5)
        # Exponential Moving Average for jitter elimination
        smoothed_score = round(float((0.75 * smoothed_score) + (0.25 * instant_score)), 3)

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

        # State transitions requiring sustained duration
        if low_activity_duration >= args.low_seconds:
            current_status = "LOW_ACTIVITY"
            status_color = (0, 215, 255)  # Amber / Yellow
        elif stampede_duration >= args.stampede_seconds:
            current_status = "HIGH_ACTIVITY_STAMPEDE"
            status_color = (0, 0, 255)    # Red
        else:
            current_status = "NORMAL"
            status_color = (0, 255, 0)    # Green

        # -------------------------------------------------------------
        # Periodic Telemetry Dispatch (1.0 second throttle)
        # -------------------------------------------------------------
        if now - last_telemetry_time >= 1.0:
            payload = {
                "activity_score": smoothed_score,
                "activity_status": current_status,
                "timestamp": datetime.now().isoformat(),
            }
            print(json.dumps(payload), flush=True)
            if args.telemetry_url:
                post_telemetry_async(args.telemetry_url, payload)
            last_telemetry_time = now

        # -------------------------------------------------------------
        # GUI Overlay & Display
        # -------------------------------------------------------------
        if not args.no_gui:
            overlay = proc_frame.copy()
            cv2.rectangle(overlay, (10, 10), (460, 115), (15, 20, 15), -1)
            cv2.addWeighted(overlay, 0.7, proc_frame, 0.3, 0, proc_frame)

            cv2.putText(proc_frame, "PoultryGuard V1 - Live Activity Monitor", (20, 32),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)
            cv2.putText(proc_frame, f"Score:  {smoothed_score:.3f}", (20, 58),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 2, cv2.LINE_AA)
            cv2.putText(proc_frame, f"Status: {current_status}", (20, 84),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.65, status_color, 2, cv2.LINE_AA)
            
            # Timer progress indicators
            if low_activity_duration > 0 and current_status != "LOW_ACTIVITY":
                subtext = f"Low motion: {low_activity_duration:.1f}s / {args.low_seconds:.0f}s"
                cv2.putText(proc_frame, subtext, (20, 106), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (180, 180, 180), 1)
            elif stampede_duration > 0 and current_status != "HIGH_ACTIVITY_STAMPEDE":
                subtext = f"Agitation: {stampede_duration:.1f}s / {args.stampede_seconds:.0f}s"
                cv2.putText(proc_frame, subtext, (20, 106), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 165, 255), 1)

            cv2.imshow("PoultryGuard - Live Feed", proc_frame)
            cv2.imshow("PoultryGuard - Motion Mask", fgmask)

            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

    cap.release()
    if not args.no_gui:
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
