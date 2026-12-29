# clauselens-audit

Automated accessibility and AI-disclosure **indicators** for a public web page.

It loads a URL in a headless browser, runs axe-core 4.14.1 with WCAG 2.x AA
tags, adds a few practical heuristics (chat/assistant widget markers, AI
disclosure wording in the visible text) and prints a compact report as JSON or
Markdown.

## What it is

- A zero-setup CLI for a quick first look at a page before a manual review.
- A public helper for the ClauseLens service: `hello.clauselens@gmail.com`,
  https://clauselens.surge.sh
- A starting point for anyone who wants an automated first pass with a clear
  limits section.

## What it is not

It is **not** a legal opinion, not a WCAG conformance audit, not a certification
and not proof that a site complies with the European Accessibility Act, EN 301 549,
WCAG 2.2 or the EU AI Act. Automated scans cover only a subset of issues; contrast,
keyboard order, screen-reader behaviour, alternative text quality, PDF accessibility
and cognitive/usability issues need a manual check. Treat every result as an
indicator to confirm manually.

## Install

```bash
python -m pip install clauselens-audit
# or, from a checkout:
python -m pip install .
playwright install chromium
```

A Chrome/Chromium installation is used when present (for example
`C:\Program Files\Google\Chrome\Application\chrome.exe`); otherwise the script
falls back to a Playwright browser, so run `playwright install chromium` once.

## Use

```bash
clauselens-audit https://example.com
clauselens-audit https://example.com --max-pages 3 --md report.md --json report.json
```

Options:

- `--max-pages N` how many same-site pages to follow (default 1).
- `--timeout-ms N` per-page navigation timeout (default 30000).
- `--json PATH` write the raw result as JSON.
- `--md PATH` write the report as Markdown.

Exit code is 0 when the scan ran (even with violations), 2 on a usage error.

## Output

The report lists, per page: title, axe violations by rule (id, impact, help, node
count, first targets), the chat/assistant widget indicator count, whether AI
disclosure wording was found in the visible text, and a limits section. The JSON
adds the raw violation nodes.

## Limits

- Automated only: no keyboard, screen-reader, zoom/reflow or manual interaction
  testing beyond the browser load.
- A page can score clean and still be inaccessible; a page can score poorly for
  reasons that are not compliance failures.
- Bot-protected or JS-only pages may return an error or a partial result; that is
  not a finding about the site.
- Third-party widgets and iframes are only partially covered.

## License

MIT. axe-core is MIT and is vendored under `clauselens_audit/vendor/`
(see `axe-core-LICENSE.txt`).