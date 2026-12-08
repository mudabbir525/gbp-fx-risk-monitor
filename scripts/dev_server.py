"""Local development server: serves public/ and the same /api/analytics handler used on Vercel."""
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "api"))

from api.analytics import handler as ApiHandler  # noqa: E402


class Dev(ApiHandler):
    def do_GET(self):
        if self.path.startswith("/api/analytics"):
            return super().do_GET()
        return SimpleHTTPRequestHandler.do_GET(self)

    def translate_path(self, path):
        rel = path.split("?", 1)[0].lstrip("/") or "index.html"
        return str(ROOT / "public" / rel)

    # reuse the static-file helpers from SimpleHTTPRequestHandler
    send_head = SimpleHTTPRequestHandler.send_head
    list_directory = SimpleHTTPRequestHandler.list_directory
    guess_type = SimpleHTTPRequestHandler.guess_type
    extensions_map = SimpleHTTPRequestHandler.extensions_map
    copyfile = SimpleHTTPRequestHandler.copyfile


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    print(f"http://127.0.0.1:{port}")
    ThreadingHTTPServer(("127.0.0.1", port), Dev).serve_forever()
