"""Enrich filtered candidates with About_Account country data.

Reads gothgirlnatalie_us_male_filtered.csv, picks 500 targets across two buckets,
calls RapidAPI v2-about-account/ for each (5 parallel workers), writes JSONL
incrementally for resumability. Stops cleanly on 429 / 5xx burst.

Set RAPIDAPI_KEY in a .env file at the repo root. See .env.example.
"""
import csv
import json
import os
import time
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:
    pass

RAPIDAPI_KEY = os.environ.get("RAPIDAPI_KEY")
RAPIDAPI_HOST = os.environ.get("RAPIDAPI_HOST", "instagram-data19.p.rapidapi.com")
if not RAPIDAPI_KEY:
    sys.exit("RAPIDAPI_KEY not set. Copy .env.example to .env and fill it in.")

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "gothgirlnatalie_us_male_filtered.csv"
JSONL_OUT = ROOT / "about_enrichment.jsonl"

API_URL = f"https://{RAPIDAPI_HOST}/v2-about-account/"
HEADERS = {
    "x-rapidapi-host": RAPIDAPI_HOST,
    "x-rapidapi-key": RAPIDAPI_KEY,
}

WORKERS = 5
TARGET_COUNT = 500
PUBLIC_LATINO_QUOTA = 93

write_lock = threading.Lock()
stop_flag = threading.Event()
rate_limit_hits = 0
rate_limit_lock = threading.Lock()


def already_done() -> set[str]:
    if not JSONL_OUT.exists():
        return set()
    done = set()
    for line in JSONL_OUT.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            done.add(json.loads(line)["username"])
        except Exception:
            pass
    return done


def pick_targets() -> list[dict]:
    rows = list(csv.DictReader(open(SRC, encoding="utf-8-sig")))
    public_anglo = [r for r in rows if r["tier"] == "public_anglo"]
    public_latino = [r for r in rows if r["tier"] == "public_latino"]
    targets = public_anglo + public_latino[:PUBLIC_LATINO_QUOTA]
    assert len(targets) == TARGET_COUNT, f"want {TARGET_COUNT}, got {len(targets)}"
    return targets


def fetch_one(t: dict, fh) -> tuple[str, str | None, int]:
    global rate_limit_hits
    username = t["username"]
    if stop_flag.is_set():
        return username, None, -2

    try:
        r = requests.get(API_URL, params={"username_or_id_or_url": username},
                         headers=HEADERS, timeout=20)
        status = r.status_code
        if status == 200:
            body = r.json()
        else:
            body = r.text[:500]
    except requests.RequestException as e:
        status = -1
        body = f"requests_error: {e}"

    row = {
        "username": username,
        "tier": t["tier"],
        "full_name": t["full_name"],
        "is_private": t["is_private"],
        "origin_signal": t["origin_signal"],
        "http_status": status,
        "ok": status == 200 and isinstance(body, dict),
    }
    if isinstance(body, dict):
        d = body.get("data", {}) or {}
        row["country"] = d.get("country")
        row["date_joined"] = d.get("date_joined")
        row["former_usernames"] = d.get("former_usernames")
        row["ig_id"] = d.get("id")
        row["raw"] = d
    else:
        row["error"] = body

    with write_lock:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        fh.flush()

    if status == 429:
        with rate_limit_lock:
            rate_limit_hits += 1
            if rate_limit_hits >= 3:
                stop_flag.set()

    return username, row.get("country"), status


def main():
    targets = pick_targets()
    done = already_done()
    pending = [t for t in targets if t["username"] not in done]
    print(f"Total targets: {len(targets)} | already done: {len(done)} | pending: {len(pending)}",
          flush=True)
    if not pending:
        print("All done.")
        return

    completed = 0
    t0 = time.time()
    with open(JSONL_OUT, "a", encoding="utf-8") as fh:
        with ThreadPoolExecutor(max_workers=WORKERS) as ex:
            futures = {ex.submit(fetch_one, t, fh): t["username"] for t in pending}
            for fut in as_completed(futures):
                if stop_flag.is_set():
                    for f in futures:
                        f.cancel()
                    break
                try:
                    username, country, status = fut.result()
                except Exception as e:
                    print(f"worker error: {e}", flush=True)
                    continue
                completed += 1
                if completed == 1 or completed % 25 == 0 or completed == len(pending):
                    elapsed = time.time() - t0
                    rate = completed / elapsed if elapsed else 0
                    eta = (len(pending) - completed) / rate if rate else 0
                    print(f"[{completed}/{len(pending)}] {username:25s} -> "
                          f"{(country or '(null)'):20s} status={status}  "
                          f"({rate:.1f} req/s, ETA {eta:.0f}s)", flush=True)

    if stop_flag.is_set():
        print("STOPPED on rate-limit threshold.", flush=True)
    print(f"Done. Records in {JSONL_OUT}.")


if __name__ == "__main__":
    main()
