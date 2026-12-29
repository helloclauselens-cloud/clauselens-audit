from pathlib import Path

from clauselens_audit.scan import scan_url

FIXTURE = Path(__file__).parent / "fixtures" / "low-contrast.html"


def test_fixture_reports_color_contrast() -> None:
    pages = scan_url("file://" + str(FIXTURE), max_pages=1, settle_ms=300)
    assert pages, "expected one page record"
    assert pages[0].get("error") is None, pages[0].get("error")
    ids = {violation["id"] for violation in pages[0]["violations"]}
    assert "color-contrast" in ids