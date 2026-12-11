"""Minimal local webhook receiver for TradingView 2h alerts. No keys in code — uses ALERT_WEBHOOK_SECRET from .env."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import json, os

def load_dotenv():
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if os.path.exists(p):
        with open(p) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip())
load_dotenv()
SECRET = os.getenv("ALERT_WEBHOOK_SECRET", "change-me-local-only")

class H(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != "/tv-alert":
            self.send_response(404); self.end_headers(); return
        n = int(self.headers.get("Content-Length", 0))
        try:
            payload = json.loads(self.rfile.read(n).decode() or "{}")
        except Exception:
            payload = {}
        from tradingview_client import parse_tradingview_webhook
        res = parse_tradingview_webhook(payload, SECRET)
        if res.get("ok"):
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "alerts.log"), "a") as f:
                f.write(json.dumps(res) + "\n")
            body = b'{"ok":true}'
        else:
            body = b'{"ok":false}'
        self.send_response(200 if res.get("ok") else 403)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers(); self.wfile.write(body)
    def log_message(self, *a):
        pass

if __name__ == "__main__":
    print("Listening on http://127.0.0.1:8765/tv-alert  (keep this running; point TradingView alert webhook here via tunnel)")
    print("Expected JSON: {\"secret\":\"<ALERT_WEBHOOK_SECRET>\", \"symbol\":\"ETHUSD\", \"price\":1441.87, \"note\":\"near edge\"}")
    HTTPServer(("127.0.0.1", 8765), H).serve_forever()
