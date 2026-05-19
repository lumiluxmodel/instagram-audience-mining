# Instagram Audience Mining

Mine and qualify an Instagram account's engaged audience using Claude + a
RapidAPI Instagram data feed. Pulls commenters and likers, applies probabilistic
name-origin filtering, and verifies country via Instagram's own
"Account based in" field — producing a ranked CSV of qualified candidates.

Read-only: this never DMs, follows, likes, or otherwise interacts. It's
audience *intelligence*, not automation.

**Real example outcome**: an 8-post audience of ~4,800 engagement events on
one creator reduced to **192 verified US-male candidates** in ~530 API calls.
See [`examples/run-stats.md`](examples/run-stats.md) for the full funnel.

---

## What you get

```
Account list                                Filtered CSV
─────────────                               ────────────
@creator1, @creator2, ...     ──>          verdict        country       confidence
                                            US_CONFIRMED   United States  high
                                            US_CONFIRMED   United States  high
                                            NON_US         Mexico         drop
                                            NO_COUNTRY     (null)         med
                                            ...
```

Columns include `verdict`, `confidence`, `country`, `date_joined`,
`ig_id`, `tier`, source post URLs, and a clickable profile URL for manual review.

See [`examples/sample_output.csv`](examples/sample_output.csv) for a 20-row
example showing column shape and the four verdict types (`US_CONFIRMED`,
`NO_COUNTRY_FIELD`, `NON_US (<country>)`, `ERROR`). Usernames are masked to
the first three characters for privacy — the real run produced 192 keepers
out of 500 enriched (see [`examples/run-stats.md`](examples/run-stats.md)
for the full funnel).

---

## Prerequisites

1. **RapidAPI account** with a subscription to the `instagram-data19` API:
   https://rapidapi.com/socialcloeapi1/api/instagram-data19
   (Free tier exists; check rate limits — the parallel script defaults assume ≥125 req/min.)

2. **Node.js** (for the MCP transport) — https://nodejs.org

3. **Python 3.10+** (for the helper scripts). Install dependencies:
   ```bash
   pip install requests python-dotenv
   ```

4. **One of these Claude clients**:
   - [Claude Desktop](https://claude.ai/download) (Mac / Windows)
   - [Claude Code](https://docs.claude.com/claude-code) (CLI; macOS / Linux / Windows)

---

## Setup (4 steps)

### 1. Clone and configure

```bash
git clone <this-repo>
cd instagram-audience-mining
cp .env.example .env
cp .mcp.json.example .mcp.json
```

Open `.env` and `.mcp.json` and replace `YOUR_RAPIDAPI_KEY_HERE` with your real
key (find it on the RapidAPI dashboard, top right "Code Snippets" → `X-RapidAPI-Key`).

**Both files are git-ignored**, so the key won't accidentally land in a commit.

### 2. Register the MCP

**Claude Code** — the `.mcp.json` file in this directory is auto-detected on
session start. Just run `claude` from inside this folder and approve the new
MCP server when prompted.

**Claude Desktop** — open your `claude_desktop_config.json`:
- macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`
- Windows: `%APPDATA%\Claude\claude_desktop_config.json`

Merge in the `mcpServers` block from `.mcp.json.example` (with your real key),
then **fully restart Claude Desktop**. You should see Instagram tools in the
tool tray.

### 3. Install the Claude Code skill (optional but recommended)

The skill teaches Claude to follow this workflow without you re-explaining it
every session.

```bash
# macOS / Linux
mkdir -p ~/.claude/skills/ig-audience-mining
cp skills/ig-audience-mining/SKILL.md ~/.claude/skills/ig-audience-mining/

# Windows (PowerShell)
mkdir $HOME\.claude\skills\ig-audience-mining -Force
cp skills\ig-audience-mining\SKILL.md $HOME\.claude\skills\ig-audience-mining\
```

After this, Claude Code will auto-trigger the workflow when you ask anything
audience-mining-shaped.

### 4. Verify

In a fresh Claude session inside this folder, try:

> *List the `instagram-data` MCP tools.*

You should see tools like `mcp__instagram-data__Info`,
`mcp__instagram-data__Likes`, `mcp__instagram-data__About_Account`, etc.

---

## Walkthrough — your first audience mine

This mirrors the real example in `examples/run-stats.md`.

### Step 1 — Build the engagement pool

In Claude:

> *Mine the last 8 posts of `@<target_creator>`. For each post, pull commenters
> and likers. Dedupe across posts and write the union as a CSV.*

Claude calls (per the manual):
- `Info` to resolve username → user_id
- `Posts__Reels` to list recent posts
- `Comments` + `Likes` per post (each post = 2 calls)

Cost: ~`2 + posts*2`. For 8 posts that's ~18 calls.

Save the unique candidate list. Each row has `username`, `full_name`,
`is_private`, source post.

### Step 2 — Name-origin tier (no API)

Run [`scripts/filter_us_male.py`](scripts/filter_us_male.py) — but this script
expects an already-tiered input. To go from raw engagement to tiered, classify
each candidate's first name into one of:

- **anglo** (James, Michael, John, Daniel, Peter, ...)
- **latino** (Jose, Carlos, Diego, Miguel, ...)
- **intl** (Arjun, Rohit, Alessandro, Wolfgang, ...)
- **female** (Mary, Jennifer, Sarah, ...)
- **unknown** (no name, emoji-only, etc.)

Then apply the privacy + origin tier rule from
[`operating-manual.md` §5](operating-manual.md) and the
[skill file](skills/ig-audience-mining/SKILL.md):

| Privacy | Origin | Decision |
|---|---|---|
| Private | Anglo | KEEP (low-med, name only) |
| Private | Latino / intl / unknown | DROP |
| Public | Anglo | KEEP, run `About_Account` |
| Public | Latino | KEEP, HIGH-priority `About_Account` |
| Public | Intl | KEEP, low-priority `About_Account` |
| Any | Female | DROP |

You can keep this in your prompt, or ask Claude to run it as a one-shot
Python script — the name lists from the example run live in this repo's git
history under `scripts/sample_parse.py` of the parent project (extract as
needed).

### Step 3 — Country verify with `About_Account`

This is the secret weapon. IG exposes an "Account based in" field on most
accounts (visible on the profile under the three-dots menu). The
`About_Account` endpoint returns it directly:

```bash
python scripts/enrich_about.py
```

What it does:
- Reads your tiered candidates CSV
- Picks 500 (configurable) from the highest-priority buckets
- Calls `About_Account` for each (5 parallel workers, ~2 req/s effective)
- Writes incremental JSONL — resumable if it crashes
- Stops cleanly on 3 consecutive `429`s

Outputs: `about_enrichment.jsonl`.

### Step 4 — Build the final CSV

```bash
python scripts/build_final.py
```

Reads the JSONL, classifies each into `US_CONFIRMED` / `NO_COUNTRY_FIELD` /
`NON_US (<country>)` / `ERROR`, prints a breakdown, and writes
`gothgirlnatalie_us_male_VERIFIED.csv` (rename the constant in the script for
your target).

---

## How accurate is this?

Honest answer: **probabilistic, not certain.** Instagram does not expose
gender. Country is exposed via `About_Account` for most (~96% in our test
pool) but not all accounts. Treat the output as a *prioritized review queue*,
not a confirmed list.

The [skill file](skills/ig-audience-mining/SKILL.md) and
[operating manual](operating-manual.md) require Claude to always emit a
`confidence` rating and never claim certainty.

---

## Rate limits and cost

- 1 API call = 1 RapidAPI quota unit.
- The `instagram-data19` free tier allows ~125 req/min (check yours on the
  RapidAPI dashboard).
- `enrich_about.py` defaults to 5 workers and stays well under 125/min in
  practice (observed: ~70-90 req/min effective due to API response time).
- Hard stops on 429s prevent quota burns.

For a typical mine of 8 posts → ~500 enrichment calls, expect:
- ~10 minutes runtime
- ~520 API calls total
- Output: ~150-200 qualified candidates (varies wildly by creator's audience demographics)

---

## Repository layout

```
.
├── README.md                          # you are here
├── operating-manual.md                # the full reference doc Claude follows
├── .env.example                       # template for your API key (copy → .env)
├── .mcp.json.example                  # template for Claude Code MCP config
├── .gitignore                         # blocks .env, .mcp.json, raw data dumps
├── LICENSE                            # MIT
│
├── scripts/
│   ├── filter_us_male.py              # pure-data filter on a tiered CSV
│   ├── enrich_about.py                # About_Account enrichment (parallel)
│   └── build_final.py                 # JSONL → ranked CSV + breakdown
│
├── examples/
│   ├── sample_output.csv              # 20-row example with masked usernames
│   └── run-stats.md                   # full real-run aggregate stats (no PII)
│
└── skills/
    └── ig-audience-mining/
        └── SKILL.md                   # Claude Code skill — installs to ~/.claude/skills/
```

---

## Privacy and ethics

This pulls publicly-visible engagement data (commenters, likers, profile
country) and aggregates it. That's allowed by Instagram's public API tier
this skill uses, but two cautions:

1. **Don't publish lists of engaged usernames.** Aggregated stats are fine;
   a doxx-able list of "people who liked Account X" is not. This repo's
   `examples/sample_output.csv` masks usernames for exactly this reason.
2. **Don't use this to automate outreach.** The skill is read-only by design.
   If you want to message users, do it manually with proper consent (DM open,
   creator economy norms, etc.).

---

## Security notes

- **The API key is the only secret.** It lives in `.env` (git-ignored). If
  you accidentally commit it, **rotate the key on the RapidAPI dashboard
  immediately** — old keys keep working until you do.
- The MCP config (`.mcp.json`) also embeds the key for Claude Code's transport.
  Treat it with the same care.
- No user PII is stored beyond what you've already pulled into the CSVs on
  your local disk. Delete those when you're done.

---

## Credits

- Built on the [`instagram-data19`](https://rapidapi.com/socialcloeapi1/api/instagram-data19)
  RapidAPI feed by socialcloeapi1.
- Uses the [`mcp-remote`](https://www.npmjs.com/package/mcp-remote) transport
  to bridge RapidAPI's MCP endpoint into Claude clients.
- Skill format follows the [Claude Code skill spec](https://docs.claude.com/claude-code/skills).
