#!/usr/bin/env python3
"""Render temporary HTML/CSS/SVG assets via headless Playwright/Chromium.

Supports transparent PNG overlays (omit_background=True), high-DPI scale factors,
CSS mix-blend-mode / backdrop-filter, local font/image serving over 127.0.0.1,
element bounding-box cropping (--selector), and structured JSON output.
"""

from __future__ import annotations

import argparse
import http.server
import json
import socket
import socketserver
import sys
import threading
from pathlib import Path
from urllib.parse import quote


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_args, **_kwargs):
        return


def _start_server(root: Path, port: int) -> socketserver.TCPServer:
    handler = lambda *a, **kw: _QuietHandler(*a, directory=str(root), **kw)  # noqa: E731

    class _Server(socketserver.TCPServer):
        allow_reuse_address = True

    srv = _Server(("127.0.0.1", port), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def render_html(
    html_path: Path,
    out_path: Path,
    *,
    width: int,
    height: int,
    scale: float,
    transparent: bool,
    full_page: bool,
    selector: str | None,
    wait_ms: int,
    fmt: str,
    quality: int,
) -> dict:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError(
            "Playwright is not installed. Run: pip install playwright && playwright install chromium"
        ) from exc

    html_path = html_path.resolve()
    out_path = out_path.resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    port = _find_free_port()
    srv = _start_server(html_path.parent, port)
    url = f"http://127.0.0.1:{port}/{quote(html_path.name)}"

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                ctx = browser.new_context(
                    viewport={"width": width, "height": height},
                    device_scale_factor=scale,
                )
                page = ctx.new_page()
                try:
                    page.goto(url, wait_until="networkidle", timeout=30_000)
                except Exception:
                    page.goto(url, wait_until="load", timeout=30_000)

                page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
                page.evaluate(
                    "() => Promise.all(Array.from(document.images).map(i => i.complete ? Promise.resolve() : i.decode().catch(() => {})))"
                )
                if wait_ms > 0:
                    page.wait_for_timeout(wait_ms)

                shot_kw: dict = {
                    "path": str(out_path),
                    "type": fmt,
                    "omit_background": bool(transparent and fmt == "png"),
                }
                if fmt == "jpeg":
                    shot_kw["quality"] = quality

                if selector:
                    loc = page.locator(selector).first
                    loc.screenshot(**shot_kw)
                else:
                    shot_kw["full_page"] = full_page
                    page.screenshot(**shot_kw)
                ctx.close()
            finally:
                browser.close()
    finally:
        srv.shutdown()
        srv.server_close()

    return {
        "status": "ok",
        "html": str(html_path),
        "output": str(out_path),
        "viewport": f"{width}x{height}",
        "device_scale_factor": scale,
        "transparent": bool(transparent and fmt == "png"),
        "selector": selector,
        "size_bytes": out_path.stat().st_size,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Render HTML/CSS/SVG to PNG/JPEG via Playwright.")
    parser.add_argument("--html", type=Path, required=True, help="Input .html file.")
    parser.add_argument("--out", type=Path, required=True, help="Output image path.")
    parser.add_argument("--width", type=int, default=1200, help="Viewport width (default 1200).")
    parser.add_argument("--height", type=int, default=630, help="Viewport height (default 630).")
    parser.add_argument("--scale", type=float, default=1.0, help="Device pixel ratio (default 1.0).")
    parser.add_argument("--transparent", action="store_true", help="Omit default white page background (PNG only).")
    parser.add_argument("--full-page", action="store_true", help="Capture full scrollable page height.")
    parser.add_argument("--selector", help="Capture bounding box of matching CSS selector.")
    parser.add_argument("--wait-ms", type=int, default=200, help="Extra settle delay after fonts/images (default 200ms).")
    parser.add_argument("--format", choices=["png", "jpeg"], default="png")
    parser.add_argument("--quality", type=int, default=92, help="JPEG quality (1-100).")
    parser.add_argument("--json", action="store_true", help="Emit structured JSON output.")
    args = parser.parse_args()

    if not args.html.is_file():
        msg = f"HTML file not found: {args.html}"
        print(json.dumps({"status": "error", "message": msg}) if args.json else f"ERROR: {msg}", file=sys.stderr)
        return 1

    try:
        res = render_html(
            args.html,
            args.out,
            width=args.width,
            height=args.height,
            scale=args.scale,
            transparent=args.transparent,
            full_page=args.full_page,
            selector=args.selector,
            wait_ms=args.wait_ms,
            fmt=args.format,
            quality=args.quality,
        )
    except Exception as exc:
        print(json.dumps({"status": "error", "message": str(exc)}) if args.json else f"ERROR: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(f"Rendered {res['output']} ({res['size_bytes']} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
