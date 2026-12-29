import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib import error, request

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

API_KEY = os.environ.get("GOOGLE_API_KEY", "")
HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8000"))
API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
DEFAULT_MODEL = "gemini-2.0-flash"

CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
}


def call_google(model, prompt, temperature, max_output_tokens):
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": temperature,
            "maxOutputTokens": max_output_tokens,
        },
    }
    req = request.Request(
        API_URL.format(model=model),
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": API_KEY,
        },
        method="POST",
    )
    try:
        with request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        try:
            message = json.loads(detail).get("error", {}).get("message", detail)
        except json.JSONDecodeError:
            message = detail
        return {"error": message}, exc.code
    except error.URLError as exc:
        return {"error": f"Could not reach the Google API: {exc.reason}"}, 502

    candidates = data.get("candidates") or []
    if not candidates:
        return {"error": f"Unexpected Google API response: {json.dumps(data)}"}, 502
    candidate = candidates[0]
    parts = candidate.get("content", {}).get("parts", [])
    text = "".join(part.get("text", "") for part in parts)
    return {"text": text, "finishReason": candidate.get("finishReason", "")}, 200


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self._serve_file(STATIC_DIR / "index.html")
        elif self.path.startswith("/static/"):
            self._serve_file(STATIC_DIR / Path(self.path).name)
        else:
            self._send_json({"error": "Not found"}, 404)

    def do_POST(self):
        if self.path != "/api/generate":
            self._send_json({"error": "Not found"}, 404)
            return
        if not API_KEY:
            self._send_json(
                {"error": "GOOGLE_API_KEY is not set on the server."}, 500
            )
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            data = json.loads(self.rfile.read(length) or b"{}")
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
        result, status = call_google(model, prompt, temperature, max_output_tokens)
        self._send_json(result, status)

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

    def _send_json(self, payload, status=200):
        content = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)


def main():
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    key_status = "set" if API_KEY else "MISSING - set GOOGLE_API_KEY"
    print(f"Serving on http://{HOST}:{PORT} (GOOGLE_API_KEY: {key_status})")
    server.serve_forever()


if __name__ == "__main__":
    main()
