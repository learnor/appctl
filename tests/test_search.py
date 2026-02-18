"""Tests for search.py fuzzy matching logic (non-interactive parts)."""
import pytest
from appctl.search import filter_apps


SAMPLE_APPS = {
    "chrome": {"name": "Google Chrome", "aliases": ["gc", "browser"]},
    "slack": {"name": "Slack", "aliases": []},
    "cursor": {"name": "Cursor", "aliases": ["cur"]},
    "firefox": {"name": "Firefox", "aliases": ["ff"]},
}


class TestFilterApps:
    def test_empty_query_returns_all(self):
        results = filter_apps(SAMPLE_APPS, "")
        assert len(results) == len(SAMPLE_APPS)

    def test_filter_by_id(self):
        results = filter_apps(SAMPLE_APPS, "chrome")
        ids = [r[0] for r in results]
        assert "chrome" in ids

    def test_filter_by_name(self):
        results = filter_apps(SAMPLE_APPS, "Google")
        ids = [r[0] for r in results]
        assert "chrome" in ids

    def test_filter_by_alias(self):
        results = filter_apps(SAMPLE_APPS, "gc")
        ids = [r[0] for r in results]
        assert "chrome" in ids

    def test_fuzzy_match(self):
        # 'slk' should match 'slack' via subsequence matching
        results = filter_apps(SAMPLE_APPS, "slk")
        ids = [r[0] for r in results]
        assert "slack" in ids

    def test_no_match(self):
        results = filter_apps(SAMPLE_APPS, "zzzzzzzzz")
        assert results == []

    def test_case_insensitive(self):
        results = filter_apps(SAMPLE_APPS, "CHROME")
        ids = [r[0] for r in results]
        assert "chrome" in ids

    def test_returns_tuple_id_name(self):
        results = filter_apps(SAMPLE_APPS, "chrome")
        assert len(results) > 0
        app_id, name = results[0]
        assert app_id == "chrome"
        assert name == "Google Chrome"
