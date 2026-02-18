"""Tests for config.py."""
import json
import pytest


class TestProfileConfig:
    def test_get_app(self, profile_config):
        app = profile_config.get_app("chrome")
        assert app is not None
        assert app["name"] == "Google Chrome"

    def test_get_app_missing(self, profile_config):
        assert profile_config.get_app("nonexistent") is None

    def test_add_and_get_app(self, tmp_config_dir):
        from appctl.config import ProfileConfig
        pc = ProfileConfig("empty", tmp_config_dir / "profiles")
        pc.add_app("foo", {"name": "Foo App"})
        assert pc.get_app("foo")["name"] == "Foo App"

    def test_remove_app_cleans_groups(self, tmp_config_dir):
        from appctl.config import ProfileConfig
        pc = ProfileConfig("empty", tmp_config_dir / "profiles")
        pc.add_app("chrome", {"name": "Chrome"})
        pc.add_group("work", {"apps": ["chrome"], "launch_order": ["chrome"], "quit_order": ["chrome"]})
        pc.remove_app("chrome")
        group = pc.get_group("work")
        assert "chrome" not in group["apps"]
        assert "chrome" not in group.get("launch_order", [])

    def test_resolve_app_id_by_id(self, profile_config):
        assert profile_config.resolve_app_id("chrome") == "chrome"

    def test_resolve_app_id_by_alias(self, profile_config):
        assert profile_config.resolve_app_id("gc") == "chrome"
        assert profile_config.resolve_app_id("browser") == "chrome"

    def test_resolve_app_id_unknown(self, profile_config):
        assert profile_config.resolve_app_id("unknown_alias") is None

    def test_add_and_get_group(self, tmp_config_dir):
        from appctl.config import ProfileConfig
        pc = ProfileConfig("empty", tmp_config_dir / "profiles")
        pc.add_group("work", {"apps": ["chrome"], "description": "Work"})
        assert pc.get_group("work")["description"] == "Work"

    def test_remove_group(self, profile_config):
        profile_config.remove_group("work")
        assert profile_config.get_group("work") is None

    def test_set_rule_enabled(self, profile_config):
        profile_config.set_rule_enabled("office-wifi", False)
        rules = {r["id"]: r for r in profile_config.get_rules()}
        assert rules["office-wifi"]["enabled"] is False

    def test_persistence(self, tmp_config_dir):
        from appctl.config import ProfileConfig
        pc = ProfileConfig("persist_test", tmp_config_dir / "profiles")
        pc.add_app("myapp", {"name": "My App"})
        pc.save()
        # Reload
        pc2 = ProfileConfig("persist_test", tmp_config_dir / "profiles")
        assert pc2.get_app("myapp")["name"] == "My App"


class TestGlobalConfig:
    def test_active_profile_default(self, tmp_config_dir):
        from appctl.config import GlobalConfig
        gc = GlobalConfig(tmp_config_dir / "config.json")
        assert gc.active_profile == "default"

    def test_set_active_profile(self, tmp_config_dir):
        from appctl.config import GlobalConfig
        gc = GlobalConfig(tmp_config_dir / "config.json")
        gc.active_profile = "work"
        assert gc.active_profile == "work"
        # Reload to verify persistence
        gc2 = GlobalConfig(tmp_config_dir / "config.json")
        assert gc2.active_profile == "work"


class TestConfig:
    def test_resolve_alias_through_facade(self, config):
        assert config.resolve_app_id("gc") == "chrome"

    def test_validate_valid(self, config):
        errors = config.validate()
        assert errors == []

    def test_validate_invalid_group_ref(self, config):
        config.add_group("bad_group", {"apps": ["nonexistent_app"]})
        errors = config.validate()
        assert any("nonexistent_app" in e for e in errors)

    def test_save_and_load_snapshot(self, config):
        config.save_snapshot("test_snap", ["chrome", "slack"])
        snap = config.load_snapshot("test_snap")
        assert snap is not None
        assert set(snap["apps"]) == {"chrome", "slack"}

    def test_list_snapshots_empty(self, config):
        assert config.list_snapshots() == []

    def test_list_profiles(self, config):
        profiles = config.list_profiles()
        assert "test" in profiles

    def test_create_and_delete_profile(self, config):
        config.create_profile("new_profile")
        assert config.profile_exists("new_profile")
        config.delete_profile("new_profile")
        assert not config.profile_exists("new_profile")
