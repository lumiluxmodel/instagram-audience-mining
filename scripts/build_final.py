"""Convert about_enrichment.jsonl -> ranked US-male CSV + summary breakdown."""
import json
import csv
from collections import Counter
from pathlib import Path

ROOT = Path(r"C:\Users\Juan Esteban\Downloads\reels-scraper")
JSONL = ROOT / "about_enrichment.jsonl"
FILTERED = ROOT / "gothgirlnatalie_us_male_filtered.csv"
OUT_CSV = ROOT / "gothgirlnatalie_us_male_VERIFIED.csv"
OUT_USERS = ROOT / "us_male_verified_usernames.txt"


def main():
    rows = []
    for line in JSONL.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))

    by_tier = {}
    for r in rows:
        t = r["tier"]
        by_tier.setdefault(t, []).append(r)

    print("=" * 70)
    print(f"TOTAL ENRICHED: {len(rows)}")
    print("=" * 70)

    for tier, tier_rows in by_tier.items():
        countries = Counter()
        for r in tier_rows:
            c = r.get("country") or "(null/no_field)"
            if not r.get("ok"):
                c = f"(error http={r.get('http_status')})"
            countries[c] += 1
        print(f"\n[{tier}]  {len(tier_rows)} accounts")
        for c, n in countries.most_common(15):
            mark = "  US" if c == "United States" else ("  --" if c not in ("(null/no_field)", "United States") and not c.startswith("(error") else "")
            print(f"  {c:35s} {n:>4d}{mark}")
        if len(countries) > 15:
            print(f"  ... and {len(countries)-15} more countries")

    us_rows = [r for r in rows if r.get("country") == "United States"]
    null_rows = [r for r in rows if r.get("ok") and r.get("country") is None]
    other_rows = [r for r in rows if r.get("ok") and r.get("country") not in (None, "United States")]
    error_rows = [r for r in rows if not r.get("ok")]

    print("\n" + "=" * 70)
    print("VERIFICATION BREAKDOWN (across all 500)")
    print("=" * 70)
    print(f"  Country = United States    : {len(us_rows):>4d}   CONFIRMED US")
    print(f"  Country = null (no field)  : {len(null_rows):>4d}   unverified — small account, falls back to name-only")
    print(f"  Country = other (non-US)   : {len(other_rows):>4d}   DROPPED (definitive non-US)")
    print(f"  HTTP errors                : {len(error_rows):>4d}")

    filt_rows = {r["username"]: r for r in csv.DictReader(open(FILTERED, encoding="utf-8-sig"))}

    out_rows = []
    for r in rows:
        username = r["username"]
        country = r.get("country")
        ok = r.get("ok", False)
        orig = filt_rows.get(username, {})

        if not ok:
            verdict = "ERROR"
            conf = "low"
            keep = False
        elif country == "United States":
            verdict = "US_CONFIRMED"
            conf = "high"
            keep = True
        elif country is None:
            verdict = "NO_COUNTRY_FIELD"
            conf = "med" if r["tier"] == "public_anglo" else "low"
            keep = True
        else:
            verdict = f"NON_US ({country})"
            conf = "drop"
            keep = False

        out_rows.append({
            "verdict":           verdict,
            "confidence":        conf,
            "keep":              keep,
            "tier":              r["tier"],
            "username":          username,
            "full_name":         r["full_name"],
            "is_private":        r["is_private"],
            "country":           country or "",
            "date_joined":       r.get("date_joined") or "",
            "former_usernames":  r.get("former_usernames") if r.get("former_usernames") is not None else "",
            "ig_id":             r.get("ig_id") or "",
            "origin_signal":     r["origin_signal"],
            "engagement":        orig.get("engagement", ""),
            "source_post_url":   orig.get("source_post_url", ""),
            "profile_url":       f"https://instagram.com/{username}/",
        })

    rank = {"US_CONFIRMED": 0, "NO_COUNTRY_FIELD": 1, "ERROR": 2}
    out_rows.sort(key=lambda r: (rank.get(r["verdict"].split(" ")[0], 3),
                                 r["tier"], r["username"].lower()))

    with open(OUT_CSV, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out_rows[0].keys()))
        w.writeheader()
        w.writerows(out_rows)

    keeps = [r for r in out_rows if r["keep"]]
    with open(OUT_USERS, "w", encoding="utf-8") as fh:
        for r in keeps:
            fh.write(r["username"] + "\n")

    print(f"\nWrote {OUT_CSV.name}: {len(out_rows)} rows total")
    print(f"  US_CONFIRMED       : {sum(1 for r in out_rows if r['verdict'] == 'US_CONFIRMED'):>4d}")
    print(f"  NO_COUNTRY_FIELD   : {sum(1 for r in out_rows if r['verdict'] == 'NO_COUNTRY_FIELD'):>4d}")
    print(f"  NON_US (dropped)   : {sum(1 for r in out_rows if r['verdict'].startswith('NON_US')):>4d}")
    print(f"  ERROR              : {sum(1 for r in out_rows if r['verdict'] == 'ERROR'):>4d}")
    print(f"Wrote {OUT_USERS.name}: {len(keeps)} usernames (US_CONFIRMED + NO_COUNTRY_FIELD)")


if __name__ == "__main__":
    main()
