---
name: ig-audience-mining
description: Mine and filter Instagram audiences via the RapidAPI instagram-data19 MCP. Use when the user asks to find/qualify followers, commenters, or likers of an account or hashtag — for example "filter @username's audience for US males" or "find engaged users on #hashtag who look female and Brazilian". Pulls commenters/likers, applies probabilistic name + privacy + country filtering, returns ranked CSV. Read-only, never DMs or follows.
---

# Instagram audience mining

Operating manual for mining and qualifying Instagram audiences with the
`instagram-data19` RapidAPI MCP. Follow this exactly when invoked.

## When this skill applies

- User asks to mine commenters, likers, or followers of an IG account
- User asks to filter an IG audience by gender, country, or quality signals
- User asks for a lookalike list from a seed of known-good followers
- User asks to verify the country of IG accounts ("is this user US-based?")

Skip if the user wants to *post*, DM, follow, or otherwise *act* on Instagram —
this skill is read-only.

## Required tools

This skill assumes the `instagram-data` MCP is registered. The needed tools are
exposed as `mcp__instagram-data__*`. Key ones:

| Capability | Tool |
|---|---|
| Resolve username → user object | `mcp__instagram-data__Info` |
| Get user's recent posts/reels | `mcp__instagram-data__Posts__Reels` |
| Get post likers | `mcp__instagram-data__Likes` (param: `code_or_id_or_url` = shortcode) |
| Get post comments | `mcp__instagram-data__Comments` |
| Get user's followers / following | `mcp__instagram-data__Followers` / `Followings` |
| Search hashtag posts | `mcp__instagram-data__Hashtags_postsreels` |
| **Country of an account** | `mcp__instagram-data__About_Account` |

If the MCP isn't loaded, stop and tell the user to set it up per the repo
README before proceeding.

## Procedure (every invocation)

1. **Tool discovery** — confirm `mcp__instagram-data__*` tools are exposed.
   Report a one-line confirmation, do not enumerate.

2. **Plan + estimate** — state the workflow, the inputs (accounts, post depth,
   filter criteria), and the rough API call count. If estimate > 50, ask the
   user to confirm before executing.

3. **Execute** in stages, never silently retry on errors:
   - **Stage 1 — collect engagement.** Pull posts → likers + commenters for each.
   - **Stage 2 — name-origin tier.** Classify each unique candidate by first
     name into: anglo male, latino male, intl male, female, unknown. Apply the
     privacy tier rule (below). No API calls in this stage.
   - **Stage 3 — country verify (optional).** Run `About_Account` on the public
     buckets to get IG's authoritative country field. Skip private accounts —
     they rarely expose this. Throttle ≤ 2 req/s.
   - **Stage 4 — output.** Sort by confidence and write CSV.

4. **Report** — counts per tier, calls used, file paths. Never claim
   certainty about gender or nationality — always report a confidence rating.

## Privacy + name-origin tier rule

Apply this BEFORE deciding which candidates get the `About_Account` call:

| Privacy | Name origin | Decision |
|---|---|---|
| Private | Anglo male | KEEP, low-medium confidence, NO `About_Account` (skip — saves budget) |
| Private | Latino / intl / unknown | **DROP** — bio unreachable and name signal weak |
| Public | Anglo male | KEEP, run `About_Account` for high-confidence US verification |
| Public | Latino male | KEEP, **HIGH-priority** `About_Account` (origin ambiguous — US or LATAM?) |
| Public | Intl male (Indian / European / etc.) | KEEP, low-priority `About_Account` |
| Any | Female | DROP (when filter is male-targeted) |
| Any | Unknown / no name | DROP unless filter is broad |

Reasoning: precision over recall. A public Latino account with a US country
field is a real lead; a private Latino account is a black box.

## Output CSV columns

```
verdict, confidence, keep, tier, username, full_name, is_private, country,
date_joined, former_usernames, ig_id, origin_signal, engagement,
source_post_url, profile_url
```

`verdict` values:
- `US_CONFIRMED` — `country == "United States"` from `About_Account`
- `NO_COUNTRY_FIELD` — `About_Account` returned `country: null`; fall back to name-only confidence
- `NON_US (<country>)` — drop, definitive non-US
- `ERROR` — drop, retry separately
- `NAME_ONLY` — no `About_Account` run yet (private tier or unsampled)

Sort: `verdict` rank, then `tier`, then `username`. UTF-8 with BOM (so emojis
in bios survive Excel).

## Cost guardrails

- 1 API call = 1 RapidAPI quota unit.
- Hard stop on `429`; do not retry blindly. Tell the user what's left.
- Default rate: ≤ 2 req/sec. Bursts via `ThreadPoolExecutor(max_workers=5)`
  are safe under most plans (verify with the user's plan limit).
- Confirm before any run > 50 calls.

## Reference scripts

The companion repo includes ready-to-run scripts:
- `scripts/filter_us_male.py` — pure-data filter on a pre-built candidates pool
- `scripts/enrich_about.py` — `About_Account` enrichment with parallel workers
- `scripts/build_final.py` — JSONL → ranked CSV with breakdown

These are starting points. Adapt them to the user's specific filter
(female+UK, niche keywords, follower thresholds, etc.) rather than treating
US+male as the only target.

## Read-only enforcement

Never call any IG action endpoint (post, DM, follow, like, comment). If a
candidate looks compelling, the right next step is for the user to manually
review in a browser — link to `https://instagram.com/<username>/` in the
output CSV.
