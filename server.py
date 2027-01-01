import json
import os
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib import error, request

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

API_KEY = os.environ.get("GOOGLE_API_KEY", "")
HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8000"))
LOG_FILE = os.environ.get("LOG_FILE", "http-exchanges.log")
API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
DEFAULT_MODEL = "gemini-2.0-flash"
THINKING_LEVELS = ("minimal", "low", "medium", "high", "xhigh")

CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
}

SENSITIVE_HEADERS = {
    "authorization",
    "proxy-authorization",
    "x-goog-api-key",
    "cookie",
    "set-cookie",
}

_log_lock = threading.Lock()


def log_exchange(kind, method, target, headers, body=b"", status=None):
    timestamp = datetime.now(timezone.utc).isoformat()
    line = f"\n=== {timestamp} {kind} {method} {target}"
    if status is not None:
        line += f" -> {status}"
    line += "\n"
    with _log_lock, open(LOG_FILE, "ab") as log:
        log.write(line.encode("utf-8"))
        for name, value in headers.items():
            if name.lower() in SENSITIVE_HEADERS:
                value = "[REDACTED]"
            log.write(f"{name}: {value}\n".encode("utf-8"))
        log.write(b"--- body ---\n")
        log.write(body)
        log.write(b"\n--- end ---\n")


def call_google(model, prompt, temperature, max_output_tokens, thinking_level=""):
    generation_config = {
        "temperature": temperature,
        "maxOutputTokens": max_output_tokens,
    }
    if thinking_level:
        generation_config["thinkingConfig"] = {"thinkingLevel": thinking_level}
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": generation_config,
    }
    raw = json.dumps(body).encode("utf-8")
    url = API_URL.format(model=model)
    req = request.Request(
        url,
        data=raw,
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": API_KEY,
        },
        method="POST",
    )
    log_exchange("request", "POST", url, req.headers, raw)
    try:
        with request.urlopen(req, timeout=60) as resp:
            raw_response = resp.read()
            log_exchange(
                "response", "POST", url, resp.headers, raw_response, status=resp.status
            )
            content_type = resp.headers.get("Content-Type", "application/json")
            return raw_response, content_type, resp.status
    except error.HTTPError as exc:
        detail = exc.read()
        log_exchange(
            "response", "POST", url, exc.headers or {}, detail, status=exc.code
        )
        content_type = (
            exc.headers.get("Content-Type", "application/json")
            if exc.headers
            else "application/json"
        )
        return detail, content_type, exc.code
    except error.URLError as exc:
        content = json.dumps(
            {"error": f"Could not reach the Google API: {exc.reason}"}
        ).encode("utf-8")
        return content, "application/json", 502


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        log_exchange("request", "GET", self.path, self.headers)
        if self.path in ("/", "/index.html"):
            self._serve_file(STATIC_DIR / "index.html")
        elif self.path.startswith("/static/"):
            self._serve_file(STATIC_DIR / Path(self.path).name)
        else:
            self._send_json({"error": "Not found"}, 404)

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", 0))
        except ValueError:
            length = 0
        raw = self.rfile.read(length) if length else b""
        log_exchange("request", "POST", self.path, self.headers, raw)
        if self.path != "/api/generate":
            self._send_json({"error": "Not found"}, 404)
            return
        if not API_KEY:
            self._send_json(
                {"error": "GOOGLE_API_KEY is not set on the server."}, 500
            )
            return
        try:
            data = json.loads(raw or b"{}")
        except (ValueError, json.JSONDecodeError):
            self._send_json({"error": "Invalid JSON body."}, 400)
            return
        prompt = (data.get("prompt") or "").strip()
        if not prompt:
            self._send_json({"error": "Field 'prompt' is required."}, 400)
            return
        model = (data.get("model") or DEFAULT_MODEL).strip()
        try:
            temperature = float(data.get("temperature", 1.0))
            max_output_tokens = int(data.get("maxOutputTokens", 1024))
        except (TypeError, ValueError):
            self._send_json(
                {"error": "Invalid temperature or maxOutputTokens."}, 400
            )
            return
        thinking_level = str(data.get("thinkingLevel") or "").strip().lower()
        if thinking_level and thinking_level not in THINKING_LEVELS:
            self._send_json(
                {
                    "error": "Invalid thinkingLevel. Expected one of: "
                    + ", ".join(THINKING_LEVELS)
                    + "."
                },
                400,
            )
            return
        content, content_type, status = call_google(
            model, prompt, temperature, max_output_tokens, thinking_level
        )
        self._send_raw(content, content_type, status)

    def _serve_file(self, path):
        if not path.is_file():
            self._send_json({"error": "Not found"}, 404)
            return
        content = path.read_bytes()
        content_type = CONTENT_TYPES.get(path.suffix, "application/octet-stream")
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)
        log_exchange(
            "response",
            self.command,
            self.path,
            {"Content-Type": content_type, "Content-Length": str(len(content))},
            content,
            status=200,
        )

    def _send_json(self, payload, status=200):
        content = json.dumps(payload).encode("utf-8")
        self._send_raw(content, "application/json", status)

    def _send_raw(self, content, content_type, status):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)
        log_exchange(
            "response",
            self.command,
            self.path,
            {"Content-Type": content_type, "Content-Length": str(len(content))},
            content,
            status=status,
        )


def main():
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    key_status = "set" if API_KEY else "MISSING - set GOOGLE_API_KEY"
    print(
        f"Serving on http://{HOST}:{PORT} "
        f"(GOOGLE_API_KEY: {key_status}, logging to {LOG_FILE})"
    )
    server.serve_forever()


if __name__ == "__main__":
    main()
