"""A configuration with no applicable capability record is not evaluated.

Prerequisite of COH-P15 (author's decision, 12 December 2026): narrowing the
record mapping may leave a configuration with no record. It must then read
null (not evaluated), never true / production-equivalent.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import fill_catalog_guarantees as f  # noqa: E402


def test_no_applicable_record_is_not_evaluated():
    assert f.status([], f.load_caps()) == ("null", None)


def test_the_published_catalogue_is_unchanged_by_the_rule():
    _, counts = f.compute(f.load_caps())
    assert counts == {"true": 0, "partial": 0, "null": 42, "false": 0}
