"""Command-line interface for clauselens-audit."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from . import __version__
from .scan import render_markdown, scan_url, summarise


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="clauselens-audit",
        description=(
            "Automated accessibility and AI-disclosure indicators for public web "
            "pages. Indicators only: not a legal opinion or a conformance audit."
        ),
    )
    parser.add_argument("urls", nargs="+", help="one or more public URLs")
    parser.add_argument(
        "--max-pages",
        type=int,
        default=1,
        help="pages to scan per URL, including the start page (default 1)",
    )
    parser.add_argument(
        "--timeout-ms",
        type=int,
        default=30000,
        help="per-page navigation timeout in milliseconds (default 30000)",
    )
    parser.add_argument("--json", metavar="PATH", help="write raw results as JSON")
    parser.add_argument("--md", metavar="PATH", help="write reports as Markdown")
    parser.add_argument(
        "--version", action="version", version=f"clauselens-audit {__version__}"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.max_pages < 1:
        print("--max-pages must be >= 1", file=sys.stderr)
        return 2
    payloads = []
    for url in args.urls:
        pages = scan_url(url, max_pages=args.max_pages, timeout_ms=args.timeout_ms)
        payload = {
            "url": url,
            "scanned_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "pages": pages,
            "summary": summarise(pages),
        }
        payloads.append(payload)
        print(render_markdown(payload))
    if args.json:
        Path(args.json).write_text(
            json.dumps(payloads, indent=2, ensure_ascii=False), encoding="utf-8"
        )
    if args.md:
        Path(args.md).write_text(
            "\n\n".join(render_markdown(payload) for payload in payloads) + "\n",
            encoding="utf-8",
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())