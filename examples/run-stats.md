# Example run: @gothgirlnatalie (8 most-recent posts)

This is the aggregate output of running the full pipeline on a single creator's
audience. The creator name is kept; individual usernames are not published in
this repo. See [`sample_output.csv`](sample_output.csv) for a 20-row example
of column shape with masked usernames.

## Pipeline costs

| Stage | API calls |
|---|---|
| Account resolve + posts pull | ~10 |
| Likes + comments across 8 posts | ~16 |
| `About_Account` enrichment on 500 candidates | 500 |
| **Total** | **~526** |

## Pool funnel

```
8 posts on @gothgirlnatalie
   ↓
~4,800 raw engagement events (likers + commenters)
   ↓
4,652 unique candidates after dedup
   ↓ name-origin + privacy tiering (no API)
1,352 retained (drops: 3,300 — female / no-name / international-name signal)
   ↓ split into priority buckets
   public_anglo   407   (anglo male first name, public profile)
   private_anglo  463   (anglo male first name, private — name-only confidence)
   public_latino  482   (spanish/portuguese male first name, public — origin ambiguous)
   ↓ About_Account enrichment on 500 (407 public_anglo + 93 public_latino sample)
   173 CONFIRMED US      (country == "United States" from IG)
    19 NO_COUNTRY_FIELD  (small account — IG didn't expose country)
   308 NON-US dropped    (definitive other country)
   ↓
192 final keeper usernames
```

## Country breakdown of the 500 enriched

### public_anglo (407 candidates, anglo male names)

| Country | Count |
|---|---:|
| United States | **163** |
| Mexico | 47 |
| Canada | 18 |
| Brazil | 14 |
| France | 13 |
| Colombia | 13 |
| United Kingdom | 12 |
| India | 11 |
| Germany | 10 |
| Italy | 9 |
| Argentina | 7 |
| Spain | 5 |
| Peru | 5 |
| Philippines | 5 |
| (null / no_field) | 18 |
| ~30 other countries | 56 |

**US yield: 40%.** Anglo names alone are a noisy US signal — the other 60% live in 40+ countries.

### public_latino (93 sampled, spanish/portuguese male names)

| Country | Count |
|---|---:|
| Mexico | 43 |
| United States | **10** |
| Argentina | 9 |
| Colombia | 8 |
| Italy | 6 |
| Brazil | 3 |
| Guatemala | 2 |
| Peru | 2 |
| ~9 other countries | 10 |

**US yield: 11%.** Latino names skew LATAM, not US.

## Takeaways

1. **`About_Account` populates even for small accounts** — only ~4% returned null, far higher coverage than expected for a "creator-only" feature.
2. **Name-only filtering over-rotates by ~60% on Anglo names** — most "American-sounding" engaged users on this creator actually live abroad.
3. **The country field is ground truth from Instagram itself** — much stronger than parsing bios for US-leaning signals like state names or 🇺🇸 emojis.
4. **For US targeting, this two-stage pipeline (name-tier → country verify) cuts a 4,800-engagement pool down to ~200 high-confidence US-male candidates with ~530 API calls.**
