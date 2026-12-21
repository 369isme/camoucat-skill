# Verified Camoucat test — 2026-12-20

Recorded evidence behind `camoucat-skill`. Full harness and raw output:
<https://github.com/369isme/camoucat-test> (fork of the upstream at
<https://github.com/369isme/camoucat>, upstream
<https://github.com/daijro/camoucat>).

## Setup that was tested

- Python package `camoucat 0.5.12`, launcher core `camoucore 0.8.3`,
  Playwright `1.62.0`
- Browser Camoucat `159.0-beta.48` for Linux x86_64
- Archive 1,339,237,509 bytes, SHA-256
  `712e6b1c7485e040ac12b37444730c59623b79276260b99bb7c77295ac6d170b`,
  installed size about 2.4 GB
- Test page `https://example.com`, two separate headless launches,
  `telemetry=False`

## What happened

- Both launches returned HTTP 200 and `navigator.webdriver` was
  `false`.
- The two unpinned launches drew different identities: Windows 10 /
  `Win32` / 1707×1067 / 4 threads, then macOS / `MacIntel` /
  3440×1440 / 8 threads, both `en-US`, timezone `America/Chicago`,
  different canvas hashes. Lesson: pin `os` to the host and keep one
  identity per account; do not let each launch draw a new person.
- Because the host was Linux while the identities claimed Windows and
  macOS, Camoucat warned that canvas and WebGL readback return random
  data (canvas noise, like privacy-hardened Firefox). That noise is
  itself a recognizable signal. Lesson: identity OS must match the
  host OS.
- WebGL and WebGL2 contexts returned `null`: the test VM has no GPU.
  That is a property of that VM, not proof about a real desktop.
- Telemetry is enabled by default; the harness set `telemetry=False`.
- The first install failed because the VM `/tmp` was only 512 MB
  against a ~1.25 GB archive. Pointing `TMPDIR` at the workspace
  fixed it, with SHA-256 verification intact.
- `camoucat fetch` can hit the GitHub API rate limit. The fallback
  that worked: pass the pinned official release asset to Camoucat's
  own installer, which still verifies the published SHA-256.
- The sandbox network intercepts TLS with a CA Firefox does not
  trust, so the harness needed an explicit
  `CAMOUCAT_IGNORE_HTTPS_ERRORS=1` opt-in. Normal use keeps HTTPS
  verification on.

## Follow-up test when this skill was written (same day)

The skill's own `scripts/smoke_test.py` was run on the same VM with
the host-matched identity (`os="linux"`, telemetry off):

- HTTP 200, `navigator.webdriver` `false`, platform `Linux x86_64`,
  screen 1920×1080, 4 cores, timezone `America/Chicago`, canvas hash
  stable across two reads in the same session. Status `PARTIAL`
  because WebGL was still unavailable on the GPU-less VM.
- A persistent profile (`persistent_context=True` with a
  `user_data_dir`) worked, but the canvas hash changed between two
  launches of the same profile: the profile keeps cookies and
  logins, it does not pin the fingerprint.
- Pinning a saved fingerprint dict (`fingerprint=<dict>` with
  `i_know_what_im_doing=True`) kept platform, screen, core count, and
  UA identical across two launches, but the canvas hash still
  changed on this VM. Canvas stability across launches is therefore
  unproven here and must be re-checked on a real desktop GPU before
  anyone claims a fully stable identity.

## What this does not prove

- It does not prove any site accepts Camoucat automation. IP
  reputation, account history, request rate, behaviour, and site
  rules still decide.
- It does not prove behaviour on the user's Windows PC, with a real
  GPU, a persistent profile, or a proxy exit. Those need their own
  smoke test on that machine, with the exit IP measured from inside
  the profile before any country is claimed.
