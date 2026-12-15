"""Servidor del dashboard cripto: expone el estado en JSON y el dashboard en HTML.

    python3 server.py [--port 8898]

Rutas:
    GET /            -> dashboard HTML
    GET /api/state   -> estado completo en JSON
    GET /api/health  -> vivo
"""
import argparse
import datetime
import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import binance_feed as bf  # noqa: E402
import crypto_core as cc  # noqa: E402
import pipeline as pl  # noqa: E402

STATE_FILE = os.path.join(HERE, "state", "dashboard_state.json")
LOCK = threading.Lock()
CACHE = {"state": None, "at": 0.0, "running": False}


def build_state(symbol="BTCUSDT", replays=10000):
    """Estado completo del dashboard: mercado, pipeline, cartera e historial."""
    import run_and_publish
    st = run_and_publish.build(symbol, replays)
    led = cc.load_ledger()
    try:
        import binance_feed as bf
        for p in led.get("positions", []):
            st["posiciones"] = led.get("positions", [])
    except Exception:
        pass
    return st


def refresh(symbol="BTCUSDT", replays=10000, force=False):
    with LOCK:
        now = datetime.datetime.utcnow().timestamp()
        if not force and CACHE["state"] and (now - CACHE["at"]) < 60:
            return CACHE["state"]
        st = build_state(symbol, replays)
        os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
        tmp = STATE_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(st, fh, indent=2)
        os.replace(tmp, STATE_FILE)
        CACHE["state"] = st
        CACHE["at"] = now
        return st


def run_cycle(symbol="BTCUSDT", replays=10000):
    """Una pasada real (abre la posicion en papel si el riesgo aprueba)."""
    with LOCK:
        res = pl.run_pass(symbol, days=45, replays=replays, live=False, dry_run=False)
    refresh(symbol, replays, force=True)
    return res


class Handler(BaseHTTPRequestHandler):
    symbol = "BTCUSDT"

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0].rstrip("/") or "/"
        if path == "/api/health":
            self._send(200, json.dumps({"ok": True, "service": "crypto-dashboard"}))
            return
        if path == "/api/state":
            st = refresh(self.symbol)
            self._send(200, json.dumps(st))
            return
        if path == "/" or path == "/dashboard":
            html = render_dashboard(self.symbol)
            self._send(200, html, "text/html; charset=utf-8")
            return
        self._send(404, json.dumps({"error": "ruta no encontrada"}))

    def do_POST(self):
        path = self.path.split("?")[0].rstrip("/")
        if path == "/api/run":
            try:
                res = run_cycle(self.symbol)
                self._send(200, json.dumps({"ok": True, "resultado": res}))
            except Exception as e:
                self._send(500, json.dumps({"ok": False, "error": str(e)[:300]}))
            return
        if path == "/api/close":
            try:
                res = pl.close_paper_positions(None)
                refresh(self.symbol, force=True)
                self._send(200, json.dumps({"ok": True, "cerradas": res}))
            except Exception as e:
                self._send(500, json.dumps({"ok": False, "error": str(e)[:300]}))
            return
        self._send(404, json.dumps({"error": "ruta no encontrada"}))

    def log_message(self, fmt, *args):
        sys.stderr.write("[dashboard] %s - %s\n" % (self.address_string(), fmt % args))


def render_dashboard(symbol="BTCUSDT"):
    import dashboard_render
    return dashboard_render.render(symbol)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8898)
    ap.add_argument("--symbol", default="BTCUSDT")
    a = ap.parse_args()
    Handler.symbol = a.symbol
    os.makedirs(os.path.join(HERE, "state"), exist_ok=True)
    srv = ThreadingHTTPServer(("0.0.0.0", a.port), Handler)
    print("Dashboard cripto escuchando en 0.0.0.0:%d (symbol %s)" % (a.port, a.symbol), flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
