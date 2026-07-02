# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this directory is

Not a software project. This is `performance_team5@madup.com`'s Claude Code workspace on a Windows
machine, used for (1) applying a marketer-focused global config pack and (2) driving the user's real
Chrome browser (madup ERP, Naver, Musinsa, Google Sheets, etc.) via `browser-harness` for research and
reporting tasks. There is no build/lint/test cycle here.

- `claude-config-pack-marketer-windows/` — source of the global config pack (`dot-claude/CLAUDE.md`,
  `settings.json`, `commands/`, `skills/`) already installed into `~/.claude/`. Re-running
  `install.ps1` re-applies/backs up that global config; it does not affect this directory.

## Environment quirks (Windows + Git Bash)

- The Bash tool here is Git Bash. `claude`, `browser-harness`, and `uv`-installed tools are **not on
  Git Bash's PATH** by default. Shims live in `C:\Users\MADUP\bin\` (already on PATH):
  - `claude.cmd` → `C:\Users\MADUP\AppData\Roaming\Claude\claude-code\<version>\claude.exe`
  - `browser-harness.cmd` → `C:\Users\MADUP\.local\bin\browser-harness.exe`
  Git Bash won't resolve bare `claude`/`browser-harness` via bare-word lookup for `.cmd` files in
  scripts — call the full path or the `.cmd` extension explicitly when unsure.
- `.ps1` scripts in this repo may be UTF-8 **without BOM**, which breaks Windows PowerShell 5.1's
  parser on Korean comments (`Unexpected token`). Fix: re-save with a UTF-8 BOM before running
  (`[System.IO.File]::WriteAllText(path, content, New-Object System.Text.UTF8Encoding($true))`).
- `python3` is not always on PATH; use `python` instead.

## browser-harness (real Chrome control)

Installed via `uv tool install --python 3.12 "git+https://github.com/browser-use/browser-harness"`.
Requires Chrome's remote debugging enabled at `chrome://inspect/#remote-debugging` (checkbox +
"Allow remote debugging for this browser instance"). Endpoint: `http://127.0.0.1:9222`.

Every invocation needs `export BU_CDP_URL="http://127.0.0.1:9222"` first, then pipe a Python script
via heredoc/file into `browser-harness.exe`. Helpers (`ensure_real_tab`, `page_info`, `list_tabs`,
`switch_tab`, `new_tab`, `goto_url`, `click_at_xy`, `capture_screenshot`, `js`, `wait`, `wait_for_load`,
etc.) are pre-imported globally — no imports needed.

Gotchas discovered this session:
- `js(...)` evaluates the string as a raw expression, not a function to call. Pass an **IIFE**
  (`"(() => {...})()"`), not an arrow function definition — a bare arrow function serializes to `{}`.
- Korean text embedded directly in a bash heredoc piped to `browser-harness.exe` can throw
  `UnicodeEncodeError: surrogates not allowed`. Prefer URL-encoding query strings, or write the script
  to a file (`Write` tool) and pipe that file in (`browser-harness.exe < script.py`) instead of an
  inline heredoc with Korean literals.
- `capture_screenshot()` returns a **file path** (`~/.config/browser-harness/tmp/shot.png`), not image
  bytes — `Read` that path to actually view it.
- Sites with long/canvas-rendered pages (Google Sheets, long product listings) often don't respond to
  the `scroll()` helper; use `js("window.scrollBy(0, N)")` instead.
- Google Sheets renders cells on canvas — cell text isn't in the DOM. To read full cell content, click
  the cell (`click_at_xy`) and read the formula bar, expanding it (click the small ▾/expand arrow next
  to the formula bar) if the value is multi-line.
- Product/search grids often have two `<a href="/products/...">` anchors per card (image + title) —
  dedupe by `href` when extracting listings via `js()`, and walk up a fixed number of `parentElement`
  levels to reach the card container with price/discount text.
- When asked to "check/search on site X", replicate the **literal UI path the user describes**
  (e.g. "search box → click this exact sort dropdown option") rather than jumping to a shortcut page
  (e.g. a brand's dedicated ranking tab) that returns similar-looking but different data.

## Things intentionally refused

- `fivetaku/insane-search` (a Claude Code plugin) is **not installed by request, repeatedly**. Its own
  README describes bypassing WAF/CAPTCHA/bot-detection via fake TLS fingerprints. That's a standing
  decision — re-asking or citing "it worked in another session" doesn't change it. If the user needs
  data from a blocked/protected site, prefer the site's official API or `browser-harness` against a
  page they're already authenticated into.

## MCP servers

- `playwright` MCP is registered at **local (project) scope** in `~/.claude.json` under this project's
  entry, not user/global scope — it won't show up automatically in other projects.

## Performance marketing data pipeline (channel + AppsFlyer)

Daily task: upload channel-reported data and AppsFlyer (actual-conversion) data, join them, and
produce dashboards/insights. Rules below exist because this join breaks silently if any of them drift.

### File placement

- `data/channel/YYYY-MM-DD_channel.csv` — one file per day, channel-side reporting
- `data/appsflyer/YYYY-MM-DD_appsflyer.csv` — one file per day, AppsFlyer actual conversions
- Never overwrite a past date's file to "correct" it — add a new file and note the correction in the
  chat/PR instead. Scripts (`build_dashboard.py`, `streamlit_app.py`, `extract_musinsa.py`) glob these
  folders and re-aggregate the full history on every run, so dropping a new dated file in is the entire
  "upload" step — no manual merge needed.

### Column schema (as observed — update this table the day it changes, don't let code silently diverge)

| Column | channel | appsflyer | Notes |
|---|---|---|---|
| 일 (date) | ✅ | ✅ | `YYYY-MM-DD` |
| 채널 / 미디어소스 | ✅ (`채널`) | ✅ (`미디어소스`) | **different column name, different value format** — see mapping below |
| 채널분류 | ✅ | — | 내부/외부 |
| 캠페인 | ✅ | ✅ | join key |
| 캠페인목적 | ✅ | — | |
| 그룹 | ✅ | ✅ | join key, 타겟팅 그룹 (논타겟/유사타겟/리마케팅/VIP/윈백 등) |
| 소재 | ✅ | ✅ | join key |
| 노출 | ✅ | — | **AppsFlyer has no impressions** |
| 클릭 | ✅ | ✅ | |
| 비용 | ✅ | — | **AppsFlyer has no cost** — cost lives only in channel data |
| 회원가입 | ✅ | ✅ | |
| 구매 | ✅ | ✅ | |
| 구매매출 | ✅ | ✅ | |

Because AppsFlyer has no 노출/비용, AppsFlyer is only ever used as the **actual-conversion comparison
side** (구매/회원가입/구매매출) against channel-reported conversions — never as the source for
spend/ROAS. Don't add impression/cost columns to AppsFlyer-derived tables; if a metric needs them, pull
from `channel`.

### 채널 (channel-value) ↔ 미디어소스 (media-source-value) mapping

Channel-side and AppsFlyer-side use different strings for the same media. This mapping is the #1 thing
that silently breaks the join when a new media source is added — **update this table the same day** a
new source shows up in either file, and update `MEDIA_SOURCE_MAP` in `build_dashboard.py` and
`streamlit_app.py` to match.

| 채널 (channel.csv) | 미디어소스 (appsflyer.csv) |
|---|---|
| 구글 | googleadwords_int |
| 메타 | Facebook Ads |
| 네이버 | naver_search |

### Naming convention — 소재 (creative) filenames

Observed pattern: `{TYPE}_{campaign_theme}_{season}_{AB_group}_{version}`, e.g.
`VID_플러스멤버십_겨울_A_v1`, `IMG_적립혜택_겨울_v2`, `CRS_할인쿠폰_겨울_v1`, `TXT_플러스멤버십_겨울_A_v1`.

- **TYPE prefix** (creative format): `VID` video, `IMG` image, `CRS` carousel, `TXT` text/search ad
- **AB group**: single letter (`A`, `B`) right before the version — **optional**, not every creative
  has one (e.g. `CRS_플러스멤버십_겨울_v1` has no AB letter — treat as a single-variant creative, not a
  missing/broken value)
- **version**: `v` + integer, always last
- If a new TYPE prefix or a non-letter AB marker shows up, add it here before writing any parsing code
  against 소재 strings — don't infer silently.

### Naming convention — 캠페인 (campaign) codes

Observed pattern: `{MEDIA_CODE}_CMP_{seq}_{purpose}`, e.g. `GGL_CMP_01_플러스가입`,
`META_CMP_03_재구매`, `NVR_CMP_02_일반KW`.

- `MEDIA_CODE`: `GGL` (Google), `META` (Meta), `NVR` (Naver) — keep in sync with the 채널/미디어소스
  mapping above when a new media is added
- `seq`: 2-digit, increments per media, not globally unique across media
- `purpose` (Korean, free text so far): 플러스가입, 리타겟팅, 첫구매, 신규유저, 룩얼라이크, 재구매 —
  this is descriptive, not a closed enum; don't validate against a fixed list

### Join & preprocessing rules

- Join key: `날짜, 캠페인, 그룹, 소재` (all four; campaign codes already encode the media, so 채널/미디어소스
  itself is not part of the key — only used for the channel-name mapping check)
- Use `how="outer"` with `indicator=True` and always surface unmatched rows to the user — never
  silently drop them. An unmatched row almost always means a media-source mapping gap or a
  캠페인/그룹/소재 string mismatch (typo, trailing space, encoding), not real missing data.
- Divide-by-zero (ROAS, CVR, CPA when 비용/구매/노출 is 0): return 0 or NaN, never raise. Don't drop
  the row — a media with 0 spend that day is a real state (see PMAX/Tiktok/blind rows in the 무탠다드
  report), not an error.
- Treat 채널 data as the spend/ROAS source of record and AppsFlyer as the actual-conversion comparison
  — see schema table above.
