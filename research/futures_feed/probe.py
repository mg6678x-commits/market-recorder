"""Which public futures price streams reach this machine, how fast, and do they move before the coin's own price?
Watches prices only. If a site refuses us, it's listed as refused and left alone."""
import asyncio, json, math, statistics as st, sys, time
import websockets
COINS = "BTC ETH SOL XRP DOGE BNB ZEC HYPE".split()
LAST, LATE, SEEN, NOTE = {}, {}, {}, {}


def put(src, coin, price, at):
    LAST[(src, coin)] = float(price)
    SEEN[src] = SEEN.get(src, 0) + 1
    if at:
        LATE.setdefault(src, []).append(time.time() - at / 1000)


def spot(m):
    d = m.get("data") or {}
    if d.get("e") == "aggTrade":
        put("spot", d["s"][:-4], d["p"], d["T"])


def okx(m):
    for d in m.get("data") or []:
        if "last" in d:
            put("okx", d["instId"].split("-")[0], (float(d["bidPx"]) + float(d["askPx"])) / 2, int(d["ts"]))


def hyper(m):
    d = m.get("data") or {}
    if m.get("channel") == "bbo":
        put("hyperliquid", d["coin"], (float(d["bbo"][0]["px"]) + float(d["bbo"][1]["px"])) / 2, d["time"])


def kraken(m):
    if m.get("feed") == "ticker" and m.get("bid"):
        c = m["product_id"].split("_")[1][:-3]
        put("kraken", {"XBT": "BTC"}.get(c, c), (m["bid"] + m["ask"]) / 2, m.get("time"))


def coinbase(m):
    if m.get("type") == "ticker":
        put("coinbase", m["product_id"].split("-")[0], (float(m["best_bid"]) + float(m["best_ask"])) / 2, None)


FEEDS = {
    "spot": ("wss://data-stream.binance.vision/stream?streams=" + "/".join(c.lower() + "usdt@aggTrade" for c in COINS), [], spot),
    "okx": ("wss://ws.okx.com:8443/ws/v5/public", [{"op": "subscribe", "args": [{"channel": "tickers", "instId": f"{c}-USDT-SWAP"} for c in COINS]}], okx),
    "hyperliquid": ("wss://api.hyperliquid.xyz/ws", [{"method": "subscribe", "subscription": {"type": "bbo", "coin": c}} for c in COINS], hyper),
    "kraken": ("wss://futures.kraken.com/ws/v1", [{"event": "subscribe", "feed": "ticker", "product_ids": [f"PF_{'XBT' if c == 'BTC' else c}USD" for c in COINS]}], kraken),
    "coinbase": ("wss://ws-feed.exchange.coinbase.com", [{"type": "subscribe", "product_ids": [f"{c}-USD" for c in COINS], "channels": ["ticker"]}], coinbase)}


async def listen(src, end):
    url, hello, read = FEEDS[src]
    while time.time() < end:
        try:
            async with websockets.connect(url, open_timeout=15, max_size=None) as w:
                NOTE.setdefault(src, "connected")
                for h in hello:
                    await w.send(json.dumps(h))
                while time.time() < end:
                    try:
                        read(json.loads(await asyncio.wait_for(w.recv(), 5)))
                    except asyncio.TimeoutError:
                        pass
                    except (KeyError, TypeError, ValueError, IndexError) as e:
                        NOTE[src] = f"connected; odd message {e!r}"[:120]
        except Exception as e:
            NOTE[src] = f"{type(e).__name__}: {e}"[:160]
            if "HTTP 4" in str(e):
                return                                   # refused: leave it alone
            await asyncio.sleep(3)


async def main(sec):
    end, rows = time.time() + sec, []
    jobs = [asyncio.create_task(listen(s, end)) for s in FEEDS]
    await asyncio.sleep(8)
    while time.time() < end:
        rows.append(dict(LAST))
        await asyncio.sleep(1 - time.time() % 1)
    await asyncio.gather(*jobs)
    for s in FEEDS:
        l = sorted(LATE.get(s) or [0])
        print(f"{s:12} {NOTE.get(s)} | {SEEN.get(s, 0)} prices | arrives after {1000 * l[len(l) // 2]:.0f} ms (slow ones {1000 * l[int(len(l) * .95)]:.0f} ms) | coins {sorted({c for a, c in LAST if a == s})}")
    print(len(rows), "seconds")
    for s in FEEDS:
        if s == "spot":
            continue
        for ahead in (1, 3, 10):
            xy = []
            for c in COINS:
                z = [(math.log(r[("spot", c)]), math.log(r[(s, c)])) for r in rows if ("spot", c) in r and (s, c) in r]
                if len(z) < 120:
                    continue
                d = [b - a for a, b in z]
                sd = st.pstdev([z[i + 1][0] - z[i][0] for i in range(len(z) - 1)]) or 1
                xy += [((d[i] - sum(d[max(0, i - 60):i + 1]) / len(d[max(0, i - 60):i + 1])) / sd, (z[i + ahead][0] - z[i][0]) / sd) for i in range(60, len(z) - ahead)]
            if len(xy) > 300:
                x, y = zip(*[(min(6, max(-6, a)), b) for a, b in xy])
                print(f"{s:12} its gap explains {100 * st.correlation(x, y) ** 2:.1f}% of the coin's move over the next {ahead} s ({len(x)} looks)")


asyncio.run(main(float(sys.argv[1])))
