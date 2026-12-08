#!/usr/bin/env python3
"""SPY 15m Edge — local server.

Serves the dashboard and relays read-only market data from Yahoo Finance
(browsers can't call it directly). No accounts, no API keys, no trading.

    python3 server.py          -> http://localhost:8788
"""
import http.server
import json
import os
import ssl
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser

PORT = int(os.environ.get("PORT", "8788"))
ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data")
YF = "https://query1.finance.yahoo.com/"
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)", "Accept": "application/json"}
SYMBOLS = {"SPY", "QQQ", "IWM", "^VIX", "ES=F", "^TNX", "DX-Y.NYB"}


def _ssl_context():
    ctx = ssl.create_default_context()
    try:
        import certifi  # type: ignore
        ctx.load_verify_locations(certifi.where())
    except Exception:
        for f in ("/etc/ssl/cert.pem", "/private/etc/ssl/cert.pem"):
            if os.path.exists(f):
                ctx.load_verify_locations(f)
                break
    return ctx


_SSL = _ssl_context()
_cache, _lock = {}, threading.Lock()
_hist_locks = {s: threading.Lock() for s in SYMBOLS}


def fetch_json(url, timeout=10):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout, context=_SSL) as r:
        return json.loads(r.read())


def cached(key, ttl, fn):
    now = time.time()
    with _lock:
        hit = _cache.get(key)
    if hit and now - hit[0] < ttl:
        return hit[1]
    val = fn()
    with _lock:
        _cache[key] = (now, val)
    return val


def chart(sym, **params):
    q = urllib.parse.urlencode(params)
    j = fetch_json(f"{YF}v8/finance/chart/{urllib.parse.quote(sym)}?{q}")
    r = (j.get("chart") or {}).get("result")
    if not r:
        raise RuntimeError("no data for " + sym)
    r = r[0]
    ts = r.get("timestamp") or []
    qd = (r.get("indicators") or {}).get("quote") or [{}]
    qd = qd[0]
    bars = []
    for i, t in enumerate(ts):
        o, h, l, c, v = (qd.get(k, [None] * len(ts))[i] for k in ("open", "high", "low", "close", "volume"))
        if None in (o, h, l, c):
            continue
        bars.append([t, round(o, 4), round(h, 4), round(l, 4), round(c, 4), v or 0])
    m = r.get("meta", {})
    meta = {k: m.get(k) for k in ("regularMarketPrice", "regularMarketTime", "previousClose", "chartPreviousClose",
                                  "regularMarketDayHigh", "regularMarketDayLow", "currentTradingPeriod")}
    return {"sym": sym, "meta": meta, "bars": bars}


def history(sym, days):
    """1-minute bars for the last `days` days (Yahoo keeps ~30), cached on disk and topped up."""
    os.makedirs(DATA, exist_ok=True)
    path = os.path.join(DATA, sym.replace("^", "_").replace("=", "_") + ".json")
    with _hist_locks[sym]:
        bars = {}
        try:
            with open(path) as f:
                for b in json.load(f):
                    bars[b[0]] = b
        except Exception:
            pass
        now = int(time.time())
        start = now - days * 86400
        have = max(bars) if bars else 0
        t = max(start, have - 3600)
        while t < now:  # Yahoo allows at most 7 days of 1m bars per request
            end = min(now, t + 7 * 86400 - 60)
            for attempt in range(3):
                try:
                    for b in chart(sym, interval="1m", period1=t, period2=end, includePrePost="true")["bars"]:
                        bars[b[0]] = b
                    break
                except Exception:
                    time.sleep(1 + attempt)
            t = end
        out = [bars[k] for k in sorted(bars) if k >= now - 31 * 86400]
        with open(path, "w") as f:
            json.dump(out, f)
        return [b for b in out if b[0] >= start]


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=ROOT, **k)

    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        if not u.path.startswith("/api/"):
            return super().do_GET()
        q = dict(urllib.parse.parse_qsl(u.query))
        sym = q.get("sym", "SPY")
        try:
            if sym not in SYMBOLS:
                raise PermissionError
            if u.path == "/api/live":  # today's 1m bars incl. pre/post market
                body = cached("live" + sym, 1.5, lambda: chart(sym, interval="1m", range="1d", includePrePost="true"))
            elif u.path == "/api/hist":
                days = max(2, min(29, int(q.get("days", "29"))))
                body = cached(f"hist{sym}{days}", 300, lambda: {"sym": sym, "bars": history(sym, days)})
            elif u.path == "/api/daily":
                body = cached("daily" + sym, 600, lambda: chart(sym, interval="1d", range="2y"))
            elif u.path == "/api/news":
                def news():
                    seen, out = set(), []
                    for term in ("stock market", "SPY", "Federal Reserve"):
                        j = fetch_json(f"{YF}v1/finance/search?" + urllib.parse.urlencode({"q": term, "newsCount": 12, "quotesCount": 0}))
                        for n in j.get("news", []):
                            if n.get("title") in seen:
                                continue
                            seen.add(n.get("title"))
                            out.append({"title": n.get("title"), "pub": n.get("publisher"), "t": n.get("providerPublishTime"), "link": n.get("link")})
                    return sorted(out, key=lambda n: -(n["t"] or 0))[:20]
                body = cached("news", 300, news)
            else:
                raise PermissionError
            code = 200
        except PermissionError:
            body, code = {"error": "not allowed"}, 403
        except urllib.error.HTTPError as e:
            body, code = {"error": f"upstream {e.code}"}, 502
        except Exception as e:
            body, code = {"error": str(e)}, 502
        raw = json.dumps(body, separators=(",", ":")).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


def main():
    host = "0.0.0.0" if os.environ.get("RENDER") else "127.0.0.1"  # Render needs a public bind
    srv = http.server.ThreadingHTTPServer((host, PORT), Handler)
    url = f"http://localhost:{PORT}"
    print(f"SPY 15m Edge running at {url}  (Ctrl+C to stop)")
    if "--open" in sys.argv:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
