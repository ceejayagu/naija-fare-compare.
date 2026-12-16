"""Daily fare collector for Naija fare compare.

Reads Air Peace's public fare pages (flights.flyairpeace.com, robots.txt allows all),
keeps Nigerian domestic economy fares in naira, and merges them into fares.json.
Standard library only. Run: python scripts/update_fares.py
"""
import html, json, re, sys, time, urllib.request
from datetime import datetime, timedelta, timezone

ORIGINS = ["lagos", "abuja", "port-harcourt", "kano", "enugu", "owerri", "asaba", "benin-city"]
BASE = "https://flights.flyairpeace.com/en/flights-from-"
DOMESTIC = set("LOS ABV PHC KAN ENU QOW QUO BNI ABB ANA CBQ KAD IBA ILR YOL MIU SKO GMO QRW JOS".split())
UA = "NaijaFareCompareBot/1.0 (+https://fares.devnews.africa)"
KEEP_DAYS = 120  # drop fares whose travel date is older than this

LABEL = re.compile(r'aria-label="(Book Now[^"]*)"')
ROW = re.compile(
    r"Book Now\s+.+?\s([A-Z]{3})\s+to\s+.+?\s([A-Z]{3})\s+"
    r"(\d\d/\d\d/\d{4})(?:\s*-\s*(\d\d/\d\d/\d{4}))?\s+From\s+([A-Z]{3})\s*([\d,\.]+)\s+"
    r"Seen:\s*(.+?)\s+(Round-trip|One-way)\s+(\w+)"
)

def iso(d):
    return "-".join(reversed(d.split("/"))) if d else ""

def parse(page):
    out = []
    for raw in LABEL.findall(page):
        text = html.unescape(raw).replace("\xa0", " ")
        m = ROW.search(text)
        if not m:
            continue
        o, t, dep, ret, cur, amt, seen, trip, cabin = m.groups()
        if cur != "NGN" or cabin != "Economy" or trip != "Round-trip":
            continue
        if o not in DOMESTIC or t not in DOMESTIC or o == t:
            continue
        out.append({"o": o, "t": t, "dep": iso(dep), "ret": iso(ret), "trip": "return",
                    "ngn": int(round(float(amt.replace(",", "")))), "seen": seen.strip()})
    return out

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read().decode("utf-8", "replace")

def main(path="fares.json"):
    lagos = timezone(timedelta(hours=1))
    today = datetime.now(lagos).date().isoformat()
    try:
        data = json.load(open(path, encoding="utf-8"))
    except FileNotFoundError:
        data = {"obs": []}
    obs = data.get("obs", [])
    have = {(x["o"], x["t"], x["dep"], x["ret"], x["ngn"], x["got"]) for x in obs}
    added, failed = 0, []
    for slug in ORIGINS:
        try:
            rows = parse(fetch(BASE + slug))
        except Exception as e:  # a page that fails is skipped, not fatal
            failed.append(f"{slug}: {e}")
            rows = []
        for r in rows:
            r.update({"got": today, "air": "Air Peace", "src": "Air Peace public fare page"})
            key = (r["o"], r["t"], r["dep"], r["ret"], r["ngn"], r["got"])
            if key not in have:
                have.add(key); obs.append(r); added += 1
        time.sleep(5)  # be gentle: one page every few seconds
    cutoff = (datetime.now(lagos).date() - timedelta(days=KEEP_DAYS)).isoformat()
    obs = [x for x in obs if x.get("dep", "9999") >= cutoff]
    json.dump({"updated": today, "obs": obs}, open(path, "w", encoding="utf-8"), indent=0, ensure_ascii=False)
    print(f"added {added}, total {len(obs)}, failed {len(failed)}")
    for f in failed:
        print("  failed:", f)
    return 0

if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
