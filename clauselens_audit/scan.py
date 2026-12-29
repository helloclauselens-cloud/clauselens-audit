"""Automated accessibility and AI-disclosure indicators.

Every result is an automated indicator for triage. This tool is not a legal
opinion, not a WCAG conformance audit and not a certification. Confirm findings
manually before acting on them.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

AXE_JS = Path(__file__).resolve().parent / "vendor" / "axe.min.js"

CHAT_SELECTORS = (
    '[id*="intercom-container" i]',
    '[class*="intercom-lightweight-app" i]',
    "[class*='intercom-launcher' i]",
    "#crisp-chatbox",
    "[class*='crisp-client' i]",
    "#tidio-chat",
    "[id^='tidio-chat']",
    "[class*='drift-widget' i]",
    "[id*='webWidget' i]",
    "[class*='zEWidget' i]",
    "[class*='livechat-widget' i]",
    "[id*='tawk' i]",
    "#freshchat-js-sdk",
    "[class*='hubspot-messages' i]",
    "[class*='jivo' i]",
    "[class*='smartsupp' i]",
    "[class*='olark' i]",
    "[id*='chatbase' i]",
    "[class*='voiceflow' i]",
    "[id*='chat-widget' i]",
    "[class*='chatbot' i]",
    "[class*='chatwoot' i]",
    "[class*='userlike' i]",
    "[class*='kommunicate' i]",
    'iframe[title*="chat" i]',
    'iframe[src*="chat" i]',
    'iframe[id*="chat" i]',
    '[aria-label*="chat" i]',
    '[title*="chat with" i]',
)

AI_DISCLOSURE_PATTERNS = (
    r"\b(?:ai|a\.i\.|artificial intelligence|intelligence artificielle|"
    r"inteligencia artificial|intelligenza artificiale|künstliche intelligenz)"
    r"\b[\s\-–—]{0,3}(?:powered|based|driven|assistant|chat|chatbot|bot|agent|"
    r"generated|service|tool|model|system)",
    r"\b(?:powered by|built with|uses?|using|based on)\s+"
    r"(?:ai|artificial intelligence|a\.i\.|ia|ki)\b",
    r"\b(?:you(?:'|’| a)?re|you are|du bist|vous (?:parlez|discutez|êtes)|"
    r"estás|stai|je bent)\b.{0,60}\b(?:chatting|talking|speaking|interacting|"
    r"parlez|discutez|interagis)\b.{0,40}\b(?:ai|bot|chatbot|assistant|"
    r"automated|virtual|ia|ki)\b",
)

AXE_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]

_AXE_RUNNER = """
(tags) => axe.run(document, {runOnly: {type: 'tag', values: tags}, resultTypes: ['violations']})
"""

IMPACT_ORDER = {"critical": 0, "serious": 1, "moderate": 2, "minor": 3, "none": 4}


def _find_chrome() -> str | None:
    candidates = (
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files\Mozilla Firefox\firefox.exe",
    )
    for candidate in candidates:
        if Path(candidate).is_file():
            return candidate
    return None


def _inject_axe(page) -> None:
    page.add_script_tag(path=str(AXE_JS))


def _axe_violations(page) -> list[dict]:
    result = page.evaluate(_AXE_RUNNER, AXE_TAGS) or {}
    violations = []
    for violation in result.get("violations", []):
        nodes = violation.get("nodes", [])
        violations.append(
            {
                "id": violation.get("id"),
                "impact": (violation.get("impact") or "unknown").lower(),
                "help": violation.get("help"),
                "help_url": violation.get("helpUrl"),
                "nodes": len(nodes),
                "targets": [node.get("target") for node in nodes[:5]],
            }
        )
    return violations


def _heuristics(page) -> dict:
    text = page.inner_text("body") or ""
    widget_count = page.evaluate(
        "(selectors) => selectors.filter((s) => document.querySelector(s)).length",
        list(CHAT_SELECTORS),
    )
    disclosure = any(
        re.search(pattern, text, re.IGNORECASE) for pattern in AI_DISCLOSURE_PATTERNS
    )
    return {
        "chat_widget_indicators": widget_count,
        "ai_disclosure_text_found": disclosure,
        "visible_text_chars": len(text),
    }


def scan_url(
    url: str,
    max_pages: int = 1,
    timeout_ms: int = 30000,
    settle_ms: int = 1500,
) -> list[dict]:
    """Scan one URL and up to max_pages-1 same-site links; return per-page records."""
    pages: list[dict] = []
    seen: set[str] = set()
    queue: list[str] = [url]
    with sync_playwright() as playwright:
        launch_kwargs: dict = {"headless": True}
        chrome = _find_chrome()
        if chrome:
            launch_kwargs["executable_path"] = chrome
        browser = playwright.chromium.launch(**launch_kwargs)
        context = browser.new_context(
            viewport={"width": 1280, "height": 900}, ignore_https_errors=True
        )
        page = context.new_page()
        page.set_default_timeout(timeout_ms)
        try:
            while queue and len(pages) < max_pages:
                current = queue.pop(0)
                if current in seen:
                    continue
                seen.add(current)
                record = {
                    "url": current,
                    "title": "",
                    "error": None,
                    "violations": [],
                    "heuristics": {},
                }
                try:
                    page.goto(current, wait_until="domcontentloaded", timeout=timeout_ms)
                    page.wait_for_timeout(settle_ms)
                    record["title"] = page.title() or ""
                    _inject_axe(page)
                    record["violations"] = _axe_violations(page)
                    record["heuristics"] = _heuristics(page)
                    same_host = urlparse(current).netloc
                    links = page.eval_on_selector_all(
                        "a[href]",
                        "elements => elements.map((e) => e.href)"
                        ".filter((h) => h.startsWith('http'))",
                    )
                    for link in links:
                        if urlparse(link).netloc == same_host and link not in seen:
                            queue.append(link)
                except Exception as exc:  # noqa: BLE001
                    record["error"] = str(exc)
                pages.append(record)
        finally:
            browser.close()
    return pages


def summarise(pages: list[dict]) -> dict:
    counts = {"critical": 0, "serious": 0, "moderate": 0, "minor": 0, "none": 0}
    rules: dict[str, dict] = {}
    widget_pages = 0
    disclosure_pages = 0
    errors = 0
    for page in pages:
        if page.get("error"):
            errors += 1
            continue
        heuristics = page.get("heuristics") or {}
        if heuristics.get("chat_widget_indicators"):
            widget_pages += 1
        if heuristics.get("ai_disclosure_text_found"):
            disclosure_pages += 1
        for violation in page.get("violations", []):
            impact = (violation.get("impact") or "none").lower()
            counts[impact] = counts.get(impact, 0) + 1
            rule = rules.setdefault(
                violation.get("id", "unknown"),
                {
                    "id": violation.get("id", "unknown"),
                    "impact": impact,
                    "help": violation.get("help"),
                    "nodes": 0,
                    "pages": set(),
                },
            )
            rule["nodes"] += violation.get("nodes", 0)
            rule["pages"].add(page.get("url"))
    ordered_rules = [
        {**rule, "pages": sorted(rule["pages"])}
        for rule in sorted(
            rules.values(),
            key=lambda item: (IMPACT_ORDER.get(item["impact"], 9), item["id"]),
        )
    ]
    return {
        "pages_scanned": len(pages),
        "pages_with_errors": errors,
        "violations_by_impact": counts,
        "total_violations": sum(counts.values()),
        "rules": ordered_rules,
        "pages_with_chat_widget_indicators": widget_pages,
        "pages_with_ai_disclosure_text": disclosure_pages,
    }


def render_markdown(payload: dict) -> str:
    summary = payload["summary"]
    counts = summary["violations_by_impact"]
    lines = [
        f"# Automated scan — {payload['url']}",
        "",
        f"Scan at (UTC): {payload['scanned_at']}",
        f"Pages scanned: {summary['pages_scanned']}",
        "",
        "## At a glance",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        f"| Critical | {counts.get('critical', 0)} |",
        f"| Serious | {counts.get('serious', 0)} |",
        f"| Moderate | {counts.get('moderate', 0)} |",
        f"| Minor | {counts.get('minor', 0)} |",
        f"| Total violations | {summary['total_violations']} |",
        f"| Pages with chat widget indicators | {summary['pages_with_chat_widget_indicators']} |",
        f"| Pages with AI disclosure text | {summary['pages_with_ai_disclosure_text']} |",
        "",
    ]
    if summary["rules"]:
        lines.extend(
            [
                "## Violations by rule",
                "",
                "| Rule | Impact | Nodes | Pages |",
                "| --- | --- | ---: | --- |",
            ]
        )
        for rule in summary["rules"]:
            pages = ", ".join(rule["pages"]) or "—"
            lines.append(
                f"| {rule['id']} | {rule['impact']} | {rule['nodes']} | {pages} |"
            )
        lines.append("")
    lines.extend(
        [
            "## Limits",
            "",
            "Automated checks are indicators only. This is not a legal opinion, a",
            "WCAG conformance audit or a certification. Confirm findings manually",
            "before acting on them; automated scans cover only a subset of issues.",
            "",
        ]
    )
    return "\n".join(lines)