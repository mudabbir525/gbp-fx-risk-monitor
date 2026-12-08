"""Vercel serverless function: GET /api/analytics?symbols=USD,EUR&days=365[&format=csv]"""
import json
import os
import sys
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from analytics import service  # noqa: E402


class handler(BaseHTTPRequestHandler):
    def _send(self, status: int, body: str, content_type: str = "application/json", cache: str = "s-maxage=900, stale-while-revalidate=3600"):
        raw = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", cache)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        query = parse_qs(urlparse(self.path).query)
        try:
            days, symbols = service.parse_params(query)
            payload = service.build_response(days, symbols)
        except service.BadRequest as exc:
            return self._send(400, json.dumps({"error": str(exc)}), cache="no-store")
        except Exception:
            return self._send(500, json.dumps({"error": "internal error"}), cache="no-store")
        if query.get("format", [""])[0] == "csv":
            return self._send(200, service.to_csv(payload), "text/csv")
        return self._send(200, json.dumps(payload))
