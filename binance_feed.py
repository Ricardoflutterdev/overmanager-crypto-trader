"""Capa de datos de Binance para el PoC cripto de Overmanager.

Market data publica (sin API key): klines, ticker 24h, precio al instante.
Cuenta (con API key, solo lectura por defecto): balance, estado de ordenes.

La API key se lee de BINANCE_API_KEY / BINANCE_API_SECRET en el entorno.
Nunca se imprime ni se escribe en disco.
"""
import hashlib
import hmac
import json
import os
import time
import urllib.parse
import urllib.request

BASE = "https://api.binance.com"
TESTNET = "https://testnet.binance.vision"
UA = "overmanager-crypto-poc/1.0 (+overmanager)"


class BinanceError(Exception):
    pass


def _base():
    return TESTNET if os.environ.get("BINANCE_TESTNET") == "1" else BASE


def _get(path, params=None, timeout=25):
    url = _base() + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:300]
        raise BinanceError("Binance %s -> HTTP %s: %s" % (path, e.code, body))
    except Exception as e:
        raise BinanceError("Binance %s fallo: %s" % (path, e))


def _signed(path, params=None):
    key = os.environ.get("BINANCE_API_KEY", "")
    secret = os.environ.get("BINANCE_API_SECRET", "")
    if not key or not secret:
        raise BinanceError("falta BINANCE_API_KEY / BINANCE_API_SECRET en el entorno")
    params = dict(params or {})
    params["timestamp"] = int(time.time() * 1000)
    params.setdefault("recvWindow", 5000)
    query = urllib.parse.urlencode(params)
    sig = hmac.new(secret.encode(), query.encode(), hashlib.sha256).hexdigest()
    url = _base() + path + "?" + query + "&signature=" + sig
    req = urllib.request.Request(url, headers={"User-Agent": UA, "X-MBX-APIKEY": key})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:300]
        raise BinanceError("Binance %s -> HTTP %s: %s" % (path, e.code, body))


# ------------------------------------------------------------------ market data

def klines(symbol, interval="5m", limit=1000, start=None, end=None):
    """Velas de Binance. start/end en milisegundos epoch."""
    params = {"symbol": symbol, "interval": interval, "limit": limit}
    if start is not None:
        params["startTime"] = int(start)
    if end is not None:
        params["endTime"] = int(end)
    return _get("/api/v3/klines", params)


def klines_paged(symbol, interval="5m", days=60, limit=1000):
    """Descarga N dias de velas paginando (Binance acepta 1000 por llamada)."""
    end = int(time.time() * 1000)
    start = end - days * 86400000
    out, cursor = [], start
    while cursor < end:
        rows = klines(symbol, interval, limit=limit, start=cursor, end=end)
        if not rows:
            break
        out.extend(rows)
        last_open = rows[-1][0]
        step = {"5m": 300000, "15m": 900000, "1h": 3600000, "1d": 86400000}.get(interval, 300000)
        nxt = last_open + step
        if nxt <= cursor:
            break
        cursor = nxt
        time.sleep(0.12)          # Cortesía con la API pública
    # dedupe por open time
    seen, uniq = set(), []
    for r in out:
        if r[0] not in seen:
            seen.add(r[0])
            uniq.append(r)
    return uniq


def bar_to_dict(row):
    """Fila de klines -> barra {t,o,h,l,c,v} con t en segundos epoch."""
    return {"t": int(row[0]) // 1000, "o": float(row[1]), "h": float(row[2]),
            "l": float(row[3]), "c": float(row[4]), "v": float(row[5])}


def ticker24(symbol):
    d = _get("/api/v3/ticker/24hr", {"symbol": symbol})
    return {"symbol": d["symbol"], "last": float(d["lastPrice"]),
            "change_pct": float(d["priceChangePercent"]), "high": float(d["highPrice"]),
            "low": float(d["lowPrice"]), "quote_volume": float(d["quoteVolume"])}


def price(symbol):
    d = _get("/api/v3/ticker/price", {"symbol": symbol})
    return float(d["price"])


def exchange_filters(symbol):
    """Filtros de tamano de lote: stepSize y minNotional del par."""
    info = _get("/api/v3/exchangeInfo", {"symbol": symbol})
    syms = info.get("symbols") or []
    if not syms:
        raise BinanceError("Binance no conoce el par %s" % symbol)
    s = syms[0]
    step, min_notional = None, 0.0
    for f in s.get("filters", []):
        if f.get("filterType") == "LOT_SIZE":
            step = float(f.get("stepSize"))
        if f.get("filterType") == "NOTIONAL" or f.get("filterType") == "MIN_NOTIONAL":
            min_notional = float(f.get("minNotional") or f.get("notional") or 0.0)
    return {"symbol": s["symbol"], "step_size": step, "min_notional": min_notional,
            "base": s.get("baseAsset"), "quote": s.get("quoteAsset"),
            "status": s.get("status")}


def top_usdt_symbols(limit=12):
    """Pares USDT mas líquidos por volumen de cotizacion."""
    data = _get("/api/v3/ticker/24hr")
    rows = [d for d in data if d.get("symbol", "").endswith("USDT")
            and not any(t in d["symbol"] for t in ("UP", "DOWN", "BULL", "BEAR"))]
    rows.sort(key=lambda d: float(d.get("quoteVolume") or 0), reverse=True)
    return [{"symbol": d["symbol"], "last": float(d["lastPrice"]),
             "change_pct": float(d["priceChangePercent"]),
             "quote_volume": float(d.get("quoteVolume") or 0)} for d in rows[:limit]]


# ------------------------------------------------------------------ cuenta (API key)

def account():
    """Balance de la cuenta. Requiere API key. Solo lectura."""
    d = _signed("/api/v3/account")
    balances = []
    for b in d.get("balances", []):
        free = float(b.get("free") or 0)
        locked = float(b.get("locked") or 0)
        if free + locked > 0:
            balances.append({"asset": b["asset"], "free": free, "locked": locked})
    return {"canTrade": d.get("canTrade"), "balances": balances}


def order_status(symbol, order_id):
    return _signed("/api/v3/order", {"symbol": symbol, "orderId": order_id})


def place_order(symbol, side, qty, price=None, stop=None, take=None):
    """Coloca una orden. SOLO se usa con la API key y con papel habilitada de forma
    explicita: el pipeline nunca la llama sin que un humano lo pida."""
    params = {"symbol": symbol, "side": side, "quantity": ("%.8f" % qty).rstrip("0").rstrip("."),
              "newOrderRespType": "FULL"}
    if price is not None:
        params.update({"type": "LIMIT", "timeInForce": "GTC", "price": ("%.8f" % price).rstrip("0").rstrip(".")})
    else:
        params["type"] = "MARKET"
    res = _signed("/api/v3/order", params)
    return {"orderId": res.get("orderId"), "status": res.get("status"),
            "price": res.get("price"), "qty": res.get("executedQty"),
            "cummulativeQuoteQty": res.get("cummulativeQuoteQty")}
