# Camoucat Skill — One Profile, One Coherent Identity

A Muse skill for running [Camoucat](https://github.com/daijro/camoucat),
the anti-detect Firefox build, through Playwright — with one persistent
profile, one pinned identity file, and one proxy exit per account,
telemetry off, and a verified smoke test before real work.

Camoucat is a separate browser launched from Python. It does not replace
the built-in browser of Muse or any other AI app, it is not a VPN, and
it does not change the exit IP by itself.

## Use it when

- Each account needs its own isolated browser profile and identity.
- A fingerprint must be tested for coherence: OS, platform, screen,
  canvas stability, timezone, and language agreeing with each other
  and with the proxy exit.
- A proxy exit country must be proven by a measured exit IP, not by a
  label.

For ordinary logged-in browsing, use a browser-agent skill instead.
For plain public reading, fetch the page text; Camoucat is heavy
(about 1.25 GB download, about 2.4 GB installed in the verified test).

## The core rule

**One account = one persistent profile directory = one pinned identity
file = one proxy exit.** The identity OS matches the host OS, timezone
and locale follow the proxy exit, and telemetry stays off. A persistent
profile alone does not pin the fingerprint — the saved identity dict
must be passed on every launch.

## Files

- `SKILL.md` — the skill itself: trigger, coherence checklist, install
  and launch patterns, verification, and boundaries.
- `scripts/smoke_test.py` — launches Camoucat and reports JSON with a
  `SUCCESS` / `PARTIAL` / `FAILED` status and the observed identity.
- `references/verified-test-2026-12-20.md` — recorded test evidence,
  including what the test does not prove.
- `CREDITS.md` — upstream credit and licence notes.

## Quick start

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -U "camoucat[geoip]==0.5.12"
mkdir -p tmp
TMPDIR="$PWD/tmp" .venv/bin/camoucat fetch
TMPDIR="$PWD/tmp" .venv/bin/python scripts/smoke_test.py \
  --profile profiles/account-a \
  --identity profiles/account-a-identity.json
```

On Windows, run the same steps with `.venv\Scripts\python` and
`os="windows"` identities. Proxy credentials belong in environment
variables (`CAMOUCAT_PROXY_SERVER`, `CAMOUCAT_PROXY_USERNAME`,
`CAMOUCAT_PROXY_PASSWORD`), never in code or in this repository.

## Honest limits

A smoke-test pass proves the browser runs and hides the automation
flag. It does not prove any site will accept automation: IP reputation,
account history, request rate, behaviour, and site rules still decide.
Respect site rules and rate limits; a block or challenge is a stop,
not a reason to rotate identities.

## Licence

MIT for this skill — see `LICENSE`. Camoucat itself is developed by
daijro and contributors under MPL-2.0; see `CREDITS.md`.
