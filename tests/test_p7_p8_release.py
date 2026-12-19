"""P7 freeze (clean run) and P8 submission materials."""
import pytest

from conftest import RESULTS, ROOT, require


@pytest.mark.p7
@pytest.mark.full
def test_clean_run_recorded():
    text = require(RESULTS / "p7_clean_run.md").read_text(encoding="utf-8").lower()
    assert "tasks.py all" in text and "fail" not in text


@pytest.mark.p7
def test_no_stub_left_in_pipeline():
    """Every phase module is built: no NotImplementedError left in shipped code."""
    left = [str(p.relative_to(ROOT)) for d in ("gen", "core", "xbank", "eval", "api")
            for p in (ROOT / d).glob("*.py") if "NotImplementedError" in p.read_text(encoding="utf-8")]
    assert not left, f"stubs left: {left}"


@pytest.mark.p8
def test_readme_has_submission_sections():
    text = require(ROOT / "README.md").read_text(encoding="utf-8").lower()
    for h in ("problem", "solution", "how to run", "results", "limitations"):
        assert h in text, h
    assert "% of rings" in text and "% of customers" in text, "disclosure headline with real numbers"
