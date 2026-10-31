import argparse
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import cv2
import numpy as np


class VideoStreamHandler(BaseHTTPRequestHandler):
    camera = None
    fps = 20

    def do_GET(self):
        if self.path == "/stream":
            self.send_response(200)
            self.send_header(
                "Content-Type", "multipart/x-mixed-replace; boundary=frame"
            )
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()

            frame_delay = 1.0 / self.fps

            try:
                while True:
                    start_t = time.time()
                    frame = self.camera.get_frame()
                    if frame is None:
                        time.sleep(0.05)
                        continue

                    # Encode as JPEG
                    ret, jpeg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 75])
                    if not ret:
                        continue

                    jpeg_bytes = jpeg.tobytes()

                    # Write MJPEG boundary and frame header
                    self.wfile.write(b"--frame\r\n")
                    self.send_header("Content-Type", "image/jpeg")
                    self.send_header("Content-Length", str(len(jpeg_bytes)))
                    self.end_headers()
                    self.wfile.write(jpeg_bytes)
                    self.wfile.write(b"\r\n")

                    elapsed = time.time() - start_t
                    if elapsed < frame_delay:
                        time.sleep(frame_delay - elapsed)

            except (BrokenPipeError, ConnectionResetError):
                pass
        else:
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(
                b"<html><body><h1>PoultryGuard Mock ESP32-CAM Server</h1>"
                b"<p>Top-Down MJPEG stream available at: <a href='/stream'>/stream</a></p>"
                b"</body></html>"
            )

    def log_message(self, format, *args):
        return


class CameraFeed:
    def __init__(self, source):
        self.source = source
        self.cap = None
        self.synthetic = False

        if source.isdigit():
            source = int(source)

        try:
            self.cap = cv2.VideoCapture(source)
            if not self.cap.isOpened():
                print(f"[Info] Video source '{source}' not open. Using top-down synthetic brooder simulator.")
                self.synthetic = True
        except Exception:
            self.synthetic = True

        self.tick = 0

    def get_frame(self):
        if not self.synthetic and self.cap is not None:
            ret, frame = self.cap.read()
            if ret:
                return frame
            else:
                if isinstance(self.source, str):
                    self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    ret, frame = self.cap.read()
                    if ret:
                        return frame

        # Synthetic Top-Down Brooder Simulation (640x480)
        self.tick += 1
        h, w = 480, 640
        frame = np.full((h, w, 3), (28, 42, 32), dtype=np.uint8)  # Dark brooder litter bedding

        cx, cy = w // 2, h // 2
        r1, r2 = 100, 200

        # Draw Brooder Ring Perimeter (Corrugated Cardboard Guard)
        cv2.circle(frame, (cx, cy), 230, (80, 110, 95), 3)

        # Draw Zone Boundaries
        cv2.circle(frame, (cx, cy), r2, (60, 90, 75), 1)
        cv2.circle(frame, (cx, cy), r1, (30, 80, 180), 2)  # Heat zone lamp radius (Orange/Red)

        # Heat Lamp Bulb representation in center
        cv2.circle(frame, (cx, cy), 18, (0, 140, 255), -1)
        cv2.putText(frame, "Heat Lamp", (cx - 36, cy - 25), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 180, 255), 1)

        # Simulated flock of 18 chicks moving organically in top-down view
        # Mode shifts every 300 ticks (~15 seconds) between Comfortable and Huddling
        cycle = (self.tick // 300) % 2
        is_huddling = (cycle == 1)

        for i in range(18):
            angle = (self.tick * 0.02 + (i * 0.35)) % (2 * np.pi)
            if is_huddling:
                # Clustered tightly inside heat lamp radius
                base_r = 30 + (i % 6) * 10
            else:
                # Dispersed comfortably across feeding zone
                base_r = 60 + (i * 8) + (np.sin(self.tick * 0.04 + i) * 15)

            chick_x = int(cx + base_r * np.cos(angle))
            chick_y = int(cy + base_r * np.sin(angle))
            cv2.circle(frame, (chick_x, chick_y), 7, (130, 225, 245), -1)  # Yellow chick body

        # Top-down HUD label
        mode_label = "COLD STRESS (Huddling Simulation)" if is_huddling else "COMFORTABLE (Even Dispersion)"
        cv2.putText(
            frame,
            f"PoultryGuard Overhead Stream - {mode_label}",
            (15, 28),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.52,
            (255, 255, 255),
            1,
            cv2.LINE_AA,
        )
        return frame


def main():
    parser = argparse.ArgumentParser(description="Mock ESP32-CAM MJPEG Stream Server")
    parser.add_argument("--port", type=int, default=81, help="Stream port (default: 81)")
    parser.add_argument("--source", type=str, default="0", help="Webcam index (0) or video file path")
    args = parser.parse_args()

    camera = CameraFeed(args.source)
    VideoStreamHandler.camera = camera

    server = ThreadingHTTPServer(("0.0.0.0", args.port), VideoStreamHandler)
    print(f"Mock ESP32-CAM server listening on: http://127.0.0.1:{args.port}/stream")
    print("Press Ctrl+C to stop.")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping Mock ESP32-CAM server...")
        server.server_close()


if __name__ == "__main__":
    main()
