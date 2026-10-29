import cv2
import json
import time
from datetime import datetime

def main():
    # Initialize webcam capture
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        payload = {
            "activity_score": 0.0,
            "activity_status": "CAMERA_OFFLINE",
            "timestamp": datetime.now().isoformat()
        }
        print(json.dumps(payload))
        return

    # Background subtractor for motion detection
    fgbg = cv2.createBackgroundSubtractorMOG2(history=300, varThreshold=25, detectShadows=False)

    last_print_time = 0

    print("PoultryGuard CV Engine started. Press 'q' in any window to exit.")

    while True:
        ret, frame = cap.read()
        if not ret:
            payload = {
                "activity_score": 0.0,
                "activity_status": "CAMERA_OFFLINE",
                "timestamp": datetime.now().isoformat()
            }
            print(json.dumps(payload))
            break

        # Resize for consistent processing speed
        h, w = frame.shape[:2]
        proc_frame = cv2.resize(frame, (640, 480))

        # Apply motion mask
        fgmask = fgbg.apply(proc_frame)
        
        # Morphological filtering to eliminate small noise
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        fgmask = cv2.morphologyEx(fgmask, cv2.MORPH_OPEN, kernel)
        fgmask = cv2.morphologyEx(fgmask, cv2.MORPH_DILATE, kernel)

        # Calculate activity score: percentage of pixels in motion
        non_zero_count = cv2.countNonZero(fgmask)
        total_pixels = fgmask.shape[0] * fgmask.shape[1]
        raw_score = non_zero_count / total_pixels

        # Normalize score slightly to have realistic dynamic range (0.000 to 1.000)
        activity_score = round(min(1.0, raw_score * 3.5), 3)

        # Determine activity status
        if activity_score < 0.05:
            activity_status = "LOW_ACTIVITY"
            status_color = (0, 255, 255) # Yellow (BGR)
        elif activity_score > 0.45:
            activity_status = "HIGH_ACTIVITY_STAMPEDE"
            status_color = (0, 0, 255)   # Red (BGR)
        else:
            activity_status = "NORMAL"
            status_color = (0, 255, 0)   # Green (BGR)

        # Periodically print JSON telemetry payload (every 1 second)
        current_time = time.time()
        if current_time - last_print_time >= 1.0:
            payload = {
                "activity_score": activity_score,
                "activity_status": activity_status,
                "timestamp": datetime.now().isoformat()
            }
            print(json.dumps(payload), flush=True)
            last_print_time = current_time

        # Overlay HUD on Live Feed
        overlay = proc_frame.copy()
        cv2.rectangle(overlay, (10, 10), (450, 95), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.6, proc_frame, 0.4, 0, proc_frame)

        cv2.putText(proc_frame, f"PoultryGuard V1 - Live Activity Monitor", (20, 32),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)
        cv2.putText(proc_frame, f"Score:  {activity_score:.3f}", (20, 58),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 2, cv2.LINE_AA)
        cv2.putText(proc_frame, f"Status: {activity_status}", (20, 84),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.65, status_color, 2, cv2.LINE_AA)

        # Display OpenCV Windows
        cv2.imshow("PoultryGuard - Live Feed", proc_frame)
        cv2.imshow("PoultryGuard - Motion Mask", fgmask)

        # Exit on 'q' key press
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()
