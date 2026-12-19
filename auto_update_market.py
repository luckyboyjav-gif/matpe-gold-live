import json
import re
import urllib.request
from datetime import datetime, timedelta, timezone

FIREBASE_URL = "https://kopaing-f314e-default-rtdb.asia-southeast1.firebasedatabase.app/market.json"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/126.0 Mobile Safari/537.36"
}
MM_TZ = timezone(timedelta(hours=6, minutes=30))


def fetch_text(url, timeout=20):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def get_existing():
    try:
        raw = fetch_text(FIREBASE_URL, timeout=15)
        data = json.loads(raw)
        if isinstance(data, dict):
            return data
    except Exception as e:
        print("Read existing Firebase skipped:", e)
    return {
        "matpeFaq": 5290,
        "matpeSq": 5710,
        "goldKyat": 4070999,
        "usdRef": 3671,
        "usdOfficial": 2100,
        "hist": {
            "matpe": [5120, 5150, 5190, 5170, 5220, 5240, 5290],
            "gold": [3980000, 4005000, 3992000, 4020000, 4045000, 4035000, 4070999],
            "usd": [3645, 3650, 3648, 3655, 3662, 3660, 3671],
        },
    }


def fetch_official_usd():
    try:
        data = json.loads(fetch_text("https://open.er-api.com/v6/latest/USD"))
        rate = data.get("rates", {}).get("MMK")
        if rate and rate > 1000:
            return round(float(rate))
    except Exception as e:
        print("Official USD fetch error:", e)
    return None


def fetch_gold_kyattha():
    try:
        html = fetch_text("https://www.livepriceofgold.com/burma-gold-price.html")
        m = re.search(r"24K[\s\S]{0,180}?([\d,]{3,}\.\d{2})\s*(?:MMK|Ks)?", html, re.IGNORECASE)
        if not m:
            m = re.search(r"(\d{3},\d{3}(?:\.\d+)?)\s*MMK", html)
        if m:
            per_gram = float(m.group(1).replace(",", ""))
            if 100000 < per_gram < 2000000:
                return round(per_gram * 16.606)
    except Exception as e:
        print("Gold fetch error:", e)
    return None


def fetch_yoma_usd():
    try:
        html = fetch_text("https://www.yomabank.com/en/rates/")
        m = re.search(r"USD[\s\S]{0,200}?(\d,\d{3}(?:\.\d+)?)", html, re.IGNORECASE)
        if m:
            val = float(m.group(1).replace(",", ""))
            if 2000 < val < 15000:
                return round(val)
    except Exception as e:
        print("Yoma USD fetch error:", e)
    return None


def fetch_matpe():
    faq, sq = None, None
    try:
        html = fetch_text("https://www.indiainmyanmar.com/pulses")
        m_faq = re.search(r"FAQ[\s\S]{0,120}?(\d,\d{3}(?:\.\d+)?)\s*MMK", html, re.IGNORECASE)
        m_sq = re.search(r"\bSQ\b[\s\S]{0,120}?(\d,\d{3}(?:\.\d+)?)\s*MMK", html, re.IGNORECASE)
        if m_faq:
            v = float(m_faq.group(1).replace(",", ""))
            if 1000 < v < 30000:
                faq = round(v)
        if m_sq:
            v = float(m_sq.group(1).replace(",", ""))
            if 1000 < v < 30000:
                sq = round(v)
    except Exception as e:
        print("Matpe fetch error:", e)
    return faq, sq


def push_hist(arr, val, limit=7):
    out = [x for x in (arr or []) if isinstance(x, (int, float)) and x > 0]
    if val and val > 0:
        if not out or out[-1] != val:
            out.append(val)
    return out[-limit:]


def put_firebase(payload):
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        FIREBASE_URL,
        data=body,
        headers={"Content-Type": "application/json"},
        method="PUT",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        print("Firebase PUT status:", resp.status)


def main():
    cur = get_existing()
    usd_off = fetch_official_usd()
    gold = fetch_gold_kyattha()
    usd_ref = fetch_yoma_usd()
    faq, sq = fetch_matpe()

    if usd_off:
        cur["usdOfficial"] = usd_off
    if gold:
        cur["goldKyat"] = gold
    if usd_ref:
        cur["usdRef"] = usd_ref
    if faq:
        cur["matpeFaq"] = faq
    if sq:
        cur["matpeSq"] = sq

    hist = cur.get("hist") or {}
    hist["matpe"] = push_hist(hist.get("matpe"), cur.get("matpeFaq"))
    hist["gold"] = push_hist(hist.get("gold"), cur.get("goldKyat"))
    hist["usd"] = push_hist(hist.get("usd"), cur.get("usdRef"))
    cur["hist"] = hist
    cur["updatedAt"] = datetime.now(MM_TZ).strftime("%Y-%m-%d %H:%M")

    print("Prepared payload:", json.dumps(cur, indent=2))
    put_firebase(cur)


if __name__ == "__main__":
    main()
