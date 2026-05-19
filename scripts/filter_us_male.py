"""Pure-data filter on candidates_pool.csv -> US-male-leaning ranked CSV.
No API calls. Drops public_unknown + public_intl tiers, keeps and ranks the rest
per the privacy + name-origin tier rule.
"""
import csv
from pathlib import Path

ROOT = Path(r"C:\Users\Juan Esteban\Downloads\reels-scraper")
SRC = ROOT / "candidates_pool.csv"
OUT = ROOT / "gothgirlnatalie_us_male_filtered.csv"

KEEP_TIERS = {"public_anglo", "private_anglo", "public_latino"}

RANK = {
    "public_anglo":  (1, "med",  "anglo male name + public profile, US-leaning baseline (bio unverified)"),
    "private_anglo": (2, "low-med", "anglo male name, private profile — name-only confidence, US unverified"),
    "public_latino": (3, "low-pending", "male name, origin ambiguous — needs Info-fetch to verify US-ness"),
}


def main():
    rows_in = list(csv.DictReader(open(SRC, encoding="utf-8-sig")))
    kept = []
    dropped = {"public_intl": 0, "public_unknown": 0}
    for r in rows_in:
        t = r["tier"]
        if t not in KEEP_TIERS:
            dropped[t] = dropped.get(t, 0) + 1
            continue
        rank_idx, conf, conf_reason = RANK[t]
        kept.append({
            "rank":               rank_idx,
            "tier":               t,
            "username":           r["username"],
            "full_name":          r["full_name"],
            "is_private":         r["is_private"],
            "is_verified":        r["is_verified"],
            "origin_signal":      r["origin_signal"],
            "engagement":         r["engagement"],
            "source_post_url":    r["source_post_url"],
            "bio":                r.get("bio", ""),
            "follower_count":     r.get("follower_count", ""),
            "following_count":    r.get("following_count", ""),
            "post_count":         r.get("post_count", ""),
            "signal_male":        f"name-only ({r['origin_signal']})",
            "signal_us":          r.get("signal_us", "pending verification"),
            "confidence":         conf,
            "confidence_reason":  conf_reason,
            "next_action":        "ready" if t == "public_anglo" else (
                                   "Info-fetch (HIGH priority)" if t == "public_latino" else "keep as-is"),
        })

    kept.sort(key=lambda r: (r["rank"], r["username"].lower()))
    for r in kept:
        del r["rank"]

    with open(OUT, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(kept[0].keys()))
        w.writeheader()
        w.writerows(kept)

    by_tier = {}
    for r in kept:
        by_tier[r["tier"]] = by_tier.get(r["tier"], 0) + 1

    print(f"Input:   {len(rows_in)} candidates")
    print(f"Dropped: public_unknown={dropped.get('public_unknown',0)}, public_intl={dropped.get('public_intl',0)}")
    print(f"Kept:    {len(kept)}")
    for t in ("public_anglo", "private_anglo", "public_latino"):
        print(f"  {t:15s} {by_tier.get(t, 0):>4d}  ({RANK[t][1]} confidence)")
    print(f"\nOutput: {OUT}")


if __name__ == "__main__":
    main()
