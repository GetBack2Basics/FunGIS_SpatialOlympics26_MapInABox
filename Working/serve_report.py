#!/usr/bin/env python3
"""
Serve the generated EXIF report over http:// so it opens WITHOUT the
Edge/Chrome 'file:' URL security-origin console errors.

Why: opening output/SpatialOlympics3_EXIF_Report.html directly via file://
makes the browser treat the page as a unique security origin, which Edge
logs as "Unsafe attempt to load URL file:///.../Report.html ... 'file:' URLs
are treated as unique security origins." That message is benign (the report
renders fine) but it only disappears when the page is served over http://.

Usage:
    python Working/serve_report.py
Then open the printed URL (it auto-opens your default browser).

The map basemap tiles still need internet by design; everything else
(EXIF tables, SQL Explorer, scorecard, draggable panels) is fully local.
"""
import http.server
import os
import socketserver
import sys
import webbrowser
import threading

PORT = 8137
ROOT = os.path.dirname(os.path.abspath(__file__))          # Working/
REPORT = os.path.join(ROOT, "output", "SpatialOlympics3_EXIF_Report.html")

if not os.path.exists(REPORT):
    sys.exit(f"Report not found: {REPORT}\nRun: python scripts/build_exif_report.py")


class _Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):  # quiet server log
        pass

    def end_headers(self):
        # Avoid cached stale copies while developing.
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def main():
    os.chdir(ROOT)
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(("127.0.0.1", PORT), _Handler)
    url = f"http://127.0.0.1:{PORT}/output/SpatialOlympics3_EXIF_Report.html"
    print(f"Serving SpatialOlympics3 report at:\n  {url}\nPress Ctrl+C to stop.")
    # Open browser after a short delay so the server is ready.
    threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
        httpd.shutdown()


if __name__ == "__main__":
    main()
