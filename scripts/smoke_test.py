"""Smoke-test Camoucat and report the identity a page can observe.

Launches Camoucat with the host-matched OS and telemetry off, opens a
test page, and prints JSON with a SUCCESS / PARTIAL / FAILED status.
A pass proves the browser runs and hides the automation flag; it does
not prove any site will accept automation.

Optional proxy (credentials stay in the environment, never in code):
    CAMOUCAT_PROXY_SERVER=http://host:port
    CAMOUCAT_PROXY_USERNAME=...
    CAMOUCAT_PROXY_PASSWORD=...

Only for sandboxes whose TLS is intercepted by a CA Firefox does not
trust: CAMOUCAT_IGNORE_HTTPS_ERRORS=1 (reported in the output).
"""

import argparse
import hashlib
import json
import os
import platform
import sys
from pathlib import Path

from camoucat.fingerprints import generate_fingerprint
from camoucat.sync_api import Camoucat

HOST_OS = {"Windows": "windows", "Darwin": "macos", "Linux": "linux"}
EXPECTED_PLATFORM = {"windows": "Win32", "macos": "MacIntel", "linux": "Linux"}

FINGERPRINT_JS = r"""
() => {
  const canvas = document.createElement('canvas');
  const ctx = canvas.getContext('2d');
  ctx.textBaseline = 'top';
  ctx.font = '14px Arial';
  ctx.fillStyle = '#f60';
  ctx.fillRect(125, 1, 62, 20);
  ctx.fillStyle = '#069';
  ctx.fillText('Camoucat smoke test', 2, 15);
  ctx.fillStyle = 'rgba(102, 204, 0, 0.7)';
  ctx.fillText('Camoucat smoke test', 4, 17);

  let webgl = null;
  try {
    const gl = document.createElement('canvas').getContext('webgl');
    const debug = gl && gl.getExtension('WEBGL_debug_renderer_info');
    webgl = gl ? {
      vendor: debug ? gl.getParameter(debug.UNMASKED_VENDOR_WEBGL)
                    : gl.getParameter(gl.VENDOR),
      renderer: debug ? gl.getParameter(debug.UNMASKED_RENDERER_WEBGL)
                      : gl.getParameter(gl.RENDERER),
    } : null;
  } catch (error) {
    webgl = {error: String(error)};
  }

  return {
    webdriver: navigator.webdriver,
    userAgent: navigator.userAgent,
    platform: navigator.platform,
    language: navigator.language,
    languages: navigator.languages,
    hardwareConcurrency: navigator.hardwareConcurrency,
    screen: {width: screen.width, height: screen.height},
    timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
    webgl,
    canvasDataUrl: canvas.toDataURL(),
  };
}
"""


def canvas_hash(page) -> str:
    data_url = page.evaluate(FINGERPRINT_JS)["canvasDataUrl"]
    return hashlib.sha256(data_url.encode()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="https://example.com")
    parser.add_argument(
        "--os",
        choices=["windows", "macos", "linux"],
        default=HOST_OS.get(platform.system(), "linux"),
        help="Identity OS. Default: this host's OS (keep them matched).",
    )
    parser.add_argument(
        "--profile",
        default=None,
        help="Persistent profile directory for one account (optional).",
    )
    parser.add_argument("--headed", action="store_true", help="Show the browser.")
    parser.add_argument(
        "--identity",
        default=None,
        help="Identity JSON file for one account. Created on first use, "
        "then loaded and pinned on every later launch.",
    )
    args = parser.parse_args()

    proxy = None
    if os.environ.get("CAMOUCAT_PROXY_SERVER"):
        proxy = {"server": os.environ["CAMOUCAT_PROXY_SERVER"]}
        if os.environ.get("CAMOUCAT_PROXY_USERNAME"):
            proxy["username"] = os.environ["CAMOUCAT_PROXY_USERNAME"]
        if os.environ.get("CAMOUCAT_PROXY_PASSWORD"):
            proxy["password"] = os.environ["CAMOUCAT_PROXY_PASSWORD"]

    ignore_https_errors = os.environ.get("CAMOUCAT_IGNORE_HTTPS_ERRORS") == "1"

    launch = {
        "headless": not args.headed,
        "os": args.os,
        "telemetry": False,
    }
    identity_created = False
    if args.identity:
        identity_path = Path(args.identity)
        if identity_path.exists():
            fingerprint = json.loads(identity_path.read_text(encoding="utf-8"))
        else:
            fingerprint = generate_fingerprint(os=args.os)
            identity_path.parent.mkdir(parents=True, exist_ok=True)
            identity_path.write_text(json.dumps(fingerprint), encoding="utf-8")
            identity_created = True
        # Pinning a saved identity is intentional here, which is what
        # i_know_what_im_doing acknowledges.
        launch["fingerprint"] = fingerprint
        launch["i_know_what_im_doing"] = True
    if proxy:
        launch["proxy"] = proxy
        launch["geoip"] = True
    if args.profile:
        launch["persistent_context"] = True
        launch["user_data_dir"] = args.profile
        if ignore_https_errors:
            # Persistent contexts take context options at launch time.
            launch["ignore_https_errors"] = True

    result = {
        "hostOs": platform.system(),
        "identityOs": args.os,
        "proxyUsed": bool(proxy),
        "identityPinned": bool(args.identity),
        "identityCreated": identity_created,
        "ignoreHttpsErrors": ignore_https_errors,
        "url": args.url,
    }
    try:
        with Camoucat(**launch) as browser_or_context:
            if args.profile:
                context = browser_or_context
            else:
                context = browser_or_context.new_context(
                    ignore_https_errors=ignore_https_errors
                )
            page = context.new_page()
            response = page.goto(
                args.url, wait_until="domcontentloaded", timeout=60_000
            )
            fingerprint = page.evaluate(FINGERPRINT_JS)
            first_hash = hashlib.sha256(
                fingerprint.pop("canvasDataUrl").encode()
            ).hexdigest()
            second_hash = canvas_hash(page)

            result.update(
                httpStatus=response.status if response else None,
                finalUrl=page.url,
                title=page.title(),
                fingerprint=fingerprint,
                canvasSha256=first_hash,
                canvasStable=first_hash == second_hash,
            )
    except Exception as error:  # report, never fake a pass
        result.update(status="FAILED", error=f"{type(error).__name__}: {error}")
        print(json.dumps(result, indent=2))
        return 1

    checks = {
        "httpOk": result["httpStatus"] == 200,
        "webdriverHidden": result["fingerprint"]["webdriver"] is False,
        "platformMatchesOs": result["fingerprint"]["platform"].startswith(
            EXPECTED_PLATFORM[args.os]
        ),
        "canvasStable": result["canvasStable"],
        "webglAvailable": result["fingerprint"]["webgl"] is not None,
    }
    result["checks"] = checks
    core = ["httpOk", "webdriverHidden", "platformMatchesOs", "canvasStable"]
    if all(checks[name] for name in core) and checks["webglAvailable"]:
        result["status"] = "SUCCESS"
    elif all(checks[name] for name in core):
        # Core identity is coherent; WebGL missing is a host property
        # (for example a GPU-less VM), so report it, do not hide it.
        result["status"] = "PARTIAL"
        result["note"] = "WebGL unavailable on this host; identity checks passed."
    else:
        result["status"] = "FAILED"
    print(json.dumps(result, indent=2))
    return 0 if result["status"] in ("SUCCESS", "PARTIAL") else 1


if __name__ == "__main__":
    sys.exit(main())
