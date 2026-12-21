---
name: 'camoucat-skill'
description: 'Run Camoucat anti-detect Firefox through Playwright with one coherent, persistent identity per profile, proxy-matched timezone and locale, telemetry off, and a verified smoke test before real work'
---

# Camoucat Skill — One Profile, One Coherent Identity

Camoucat (formerly Camoufox, by daijro) is an anti-detect Firefox build
driven through Playwright. It is a separate browser you launch from
Python. It does not replace the built-in browser of Muse or any other
AI app, it is not a VPN, and it does not change the exit IP by itself.

Use this skill when a task genuinely needs a separate browser profile
whose page-visible identity stays coherent: fingerprint testing,
privacy-separated profiles for accounts the user owns and is allowed
to automate, or scraping a site that permits it. For ordinary logged-in
work in the user's own browser, use the browser-agent skill instead.
For plain public reading, fetch the page text; Camoucat is heavy.

## The one rule everything else follows

**One account = one persistent profile directory = one pinned identity
file = one proxy exit.** Never rotate the identity, OS, timezone, or
exit country between logins of the same account, and never share a
profile, cookie jar, identity file, or session between accounts. A
fingerprint that changes every visit is more suspicious than an
ordinary one, and a shared profile links accounts that were supposed
to stay separate.

A persistent profile alone does **not** pin the fingerprint: it keeps
cookies and logins, while each launch still draws identity details.
Pinning means saving one fingerprint (or preset) dict per account and
passing that same dict on every launch, as in the launch pattern
below. The identity file is private account data: keep it with the
profile, outside shared or synced folders, and never commit it.

## Identity coherence checklist

Before the first real page, make every signal agree:

- **OS matches the host.** On a Windows PC pass `os="windows"`, on
  Linux `os="linux"`, on a Mac `os="macos"`. A cross-OS identity
  switches on canvas/WebGL noise (random readback, like
  privacy-hardened Firefox), which is itself a recognizable signal.
  Never randomize the OS per launch.
- **Place matches the exit IP.** Timezone, locale, geolocation, and
  the WebRTC IP must describe where the proxy exits, not where the
  machine sits. Either launch with `proxy={...}` plus `geoip=True`
  (needs the `camoucat[geoip]` extra), or create the context with
  `NewContext(browser, proxy={...})`, which places the context at the
  proxy exit automatically. Do not hand-set a timezone or locale that
  contradicts the exit.
- **No contradictory hand-tuning.** Do not pin `ff_version`,
  `webgl_config`, screen, or fonts to values the host cannot render.
  Leave them to Camoucat unless a measured problem forces a change,
  and re-run the smoke test after any such change.
- **Telemetry off.** Always pass `telemetry=False`. It is on by
  default and reports anti-bot outcomes; a profile tool should not
  phone home unless the user explicitly wants that.
- **HTTPS verification stays on.** `ignore_https_errors=True` is only
  for a sandbox whose TLS is intercepted by a CA Firefox does not
  trust, set explicitly per run, never as a default in saved code.

## Install, with approval and pinned versions

The browser download is large (about 1.25 GB archive, about 2.4 GB
installed in the verified test), so get the user's approval before
installing, check free disk space first, and pin versions so a later
run reproduces the tested setup:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -U "camoucat[geoip]==0.5.12"
mkdir -p tmp
TMPDIR="$PWD/tmp" .venv/bin/camoucat fetch
```

- Point `TMPDIR` at a roomy workspace folder when `/tmp` is small; a
  512 MB `/tmp` broke the first verified install.
- If `camoucat fetch` hits the GitHub API rate limit, install the
  pinned official release asset through Camoucat's own installer so
  SHA-256 verification still happens. Never download a browser binary
  from a mirror or skip the checksum.
- Record the package, core, Playwright, and browser versions in the
  run report. "Latest" is not a version.

## Launch patterns

Ephemeral context, identity drawn once for the launch:

```python
from camoucat.sync_api import Camoucat

with Camoucat(headless=True, os="windows", telemetry=False) as browser:
    page = browser.new_page()
    page.goto("https://example.com")
```

Persistent profile plus pinned identity for one account. The profile
directory and identity file are that account's alone; keep them
outside any shared or synced folder, and never copy them to another
account or machine as a shortcut:

```python
import json
from pathlib import Path

from camoucat.fingerprints import generate_fingerprint
from camoucat.sync_api import Camoucat

identity_path = Path("profiles/account-a-identity.json")
if identity_path.exists():
    fingerprint = json.loads(identity_path.read_text(encoding="utf-8"))
else:
    fingerprint = generate_fingerprint(os="windows")
    identity_path.parent.mkdir(parents=True, exist_ok=True)
    identity_path.write_text(json.dumps(fingerprint), encoding="utf-8")

with Camoucat(
    headless=False,
    os="windows",
    telemetry=False,
    fingerprint=fingerprint,
    i_know_what_im_doing=True,  # pinning a saved identity is intentional
    persistent_context=True,
    user_data_dir="profiles/account-a",
    proxy={"server": "http://proxy.example:8080",
           "username": "...", "password": "..."},
    geoip=True,
) as context:
    page = context.new_page()
    page.goto("https://example.com")
```

Proxy credentials come from the environment or a secret store at run
time. They never go into the skill, a script committed to GitHub, a
report, or chat. The same applies to account passwords and one-time
codes: secure entry only, one account at a time, and confirm the
visible account name on the page before acting.

Several isolated contexts in one browser, each with its own identity
and proxy, use `NewContext` from `camoucat.sync_api`. Prefer separate
persistent profiles when logins must survive between runs.

Optional, only when measured as needed: `humanize=True` for
driver-side input timing, `block_images=True` for speed on
text-only scraping. Neither is a substitute for respecting rate
limits, and `block_webrtc` / `block_webgl` create their own signal;
leave them off unless a test shows a leak they fix.

## Verify before trusting it

Run `scripts/smoke_test.py` from this skill folder before the first
real task on a machine, and again after any version, OS, proxy, or
identity change. It launches Camoucat with the host-matched OS,
telemetry off, and reports JSON with a `SUCCESS`, `PARTIAL`, or
`FAILED` status plus the evidence: HTTP status, `navigator.webdriver`,
platform, timezone, language, screen, WebGL availability, and whether
the canvas hash is stable across two reads in the same session.

Read the result honestly:

- `webdriver=false` and HTTP 200 prove the browser runs and hides the
  automation flag. They do **not** prove a site will accept the
  automation.
- Canvas noise warnings or a changing canvas hash mean the identity
  claims an OS or GPU the host does not have. Fix the OS choice; do
  not paper over it. The smoke test checks canvas stability within
  one session; also compare two launches of the same pinned identity
  before claiming the identity is stable across visits. In the
  GPU-less test VM the canvas hash still changed across launches even
  with a pinned identity, while platform, screen, core count, and UA
  stayed put — report that as `PARTIAL`, not as a stable identity,
  and re-check on the real desktop GPU.
- WebGL returning `null` on a GPU-less VM is a property of that VM,
  not of Camoucat on a real desktop. Say which machine was tested.
- Confirm the exit IP and country from inside the profile (through
  the same proxy) before claiming a country. A label is not proof;
  the measured exit is.

The recorded run behind this skill is in
`references/verified-test-2026-12-20.md`, with the full harness in the
public `369isme/camoucat-test` repository.

## Boundaries

- Respect the target site's rules, robots guidance, and rate limits.
  A block, captcha wall, `429`, or automation refusal is a stop for
  that provider, reported plainly — not a puzzle to route around by
  rotating identities or exits.
- Do not use separate identities to evade a ban, a rate limit, a
  paywall, or an access control, and do not create fake accounts.
  Isolation is for privacy and for keeping the user's own legitimate
  accounts from bleeding into each other.
- Never invent a result: no claimed country without a measured exit
  IP, no "undetectable" claim from a smoke test, no success status
  without the page evidence behind it.
- Approval gates stay: installing the browser, logging into an
  account, posting, sending, buying, or deleting each need the user's
  explicit yes for that account and that action.
- Language: this skill and anything published to GitHub are in
  English; app and web interfaces for this user stay in Bahasa
  Indonesia. Do not mix the two.

## Trigger tests

Should fire:

- "Pakai Camoucat buat profil terpisah tiap akun, jangan sampai
  ketahuan bot" — set up one persistent profile per account with the
  coherence checklist and smoke test first.
- "Tes fingerprint browser ini, canvas-nya stabil tidak?" — run the
  smoke test and report the evidence.
- "Proxy-nya negara US tapi timezone-nya masih Indo, perbaiki" —
  place the context at the proxy exit with `geoip=True` or
  `NewContext`, then verify the measured exit.

Should not fire:

- "Buka Facebook di browser, emailnya pakai apa?" — ordinary
  logged-in browsing; browser-agent skill.
- "Download video dari link ini" — a downloader task, no identity
  work needed.
- "Buat video stickman 30 detik" — video production, unrelated.

## Worked example

The user asks for Camoucat on the Windows PC so each Muse account
keeps its own identity. The agent checks disk space, gets approval
for the ~1.25 GB download, installs pinned `camoucat[geoip]` in a
venv, and creates `profiles/<account>` per account with
`os="windows"`, `telemetry=False`, that account's own proxy, and
`geoip=True`. It runs the smoke test once per profile shape, confirms
`webdriver=false`, a stable canvas hash, and a measured exit IP in
the intended country, then reports `SUCCESS` / `PARTIAL` / `FAILED`
per profile with the evidence. Only then does it open a real account
page, confirming the visible account name before touching anything.
If a site blocks or challenges the automation, it stops and reports
that, instead of minting a fresh identity to try again.
