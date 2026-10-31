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
                b"<p>Stream route available at: <a href='/stream'>/stream</a></p>"
                b"</body></html>"
            )

    def log_message(self, format, *args):
        # Suppress routine GET spam in console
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
                print(f"[Warning] Cannot open video source '{source}'. Falling back to synthetic test pattern.")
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
                # Loop video file if ended
                if isinstance(self.source, str):
                    self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    ret, frame = self.cap.read()
                    if ret:
                        return frame

        # Synthetic brooder test pattern with simulated moving flock
        self.tick += 1
        h, w = 480, 640
        frame = np.full((h, w, 3), (25, 40, 30), dtype=np.uint8)

        # Draw heat zone perimeter
        cv2.circle(frame, (320, 240), 160, (40, 60, 180), 2)
        cv2.putText(frame, "Heat Lamp Zone", (260, 100), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (100, 140, 255), 1)

        # Draw simulated chicks moving organically
        for i in range(12):
            angle = (self.tick * 0.03 + (i * 0.5)) % (2 * np.pi)
            radius = 60 + (i * 7) + (np.sin(self.tick * 0.05 + i) * 20)
            cx = int(320 + radius * np.cos(angle))
            cy = int(240 + radius * np.sin(angle))
            cv2.circle(frame, (cx, cy), 8, (120, 220, 240), -1)  # Yellow chick

        # HUD header
        cv2.putText(
            frame,
            f"PoultryGuard Mock ESP32-CAM [Port 81] {time.strftime('%H:%M:%S')}",
            (15, 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (255, 255, 255),
            1,
            cv2.LINE_AA,
        )
        return frame


def main():
    parser = argparse.ArgumentParser(description="Mock ESP32-CAM MJPEG Stream Server")
    parser.add_argument("--port", type=int, default=81, help="Stream port (default: 81, same as ESP32-CAM)")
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
