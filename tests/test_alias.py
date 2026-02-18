"""Tests for command and app alias resolution."""
import pytest
from appctl.cli import _expand_aliases


class TestCommandAliases:
    def test_s_maps_to_start(self):
        assert _expand_aliases(["s", "app", "chrome"]) == ["start", "app", "chrome"]

    def test_x_maps_to_stop(self):
        assert _expand_aliases(["x", "group", "work"]) == ["stop", "group", "work"]

    def test_r_maps_to_restart(self):
        assert _expand_aliases(["r", "app", "slack"]) == ["restart", "app", "slack"]

    def test_st_maps_to_status(self):
        assert _expand_aliases(["st"]) == ["status"]

    def test_ls_maps_to_list(self):
        assert _expand_aliases(["ls"]) == ["list"]

    def test_sc_maps_to_scene(self):
        assert _expand_aliases(["sc", "work"]) == ["scene", "work"]

    def test_snap_maps_to_snapshot(self):
        assert _expand_aliases(["snap", "save", "morning"]) == ["snapshot", "save", "morning"]

    def test_f_maps_to_focus(self):
        assert _expand_aliases(["f", "app", "chrome"]) == ["focus", "app", "chrome"]

    def test_o_maps_to_open(self):
        assert _expand_aliases(["o"]) == ["open"]

    def test_up_maps_to_upgrade(self):
        assert _expand_aliases(["up"]) == ["upgrade"]

    def test_no_alias_passthrough(self):
        assert _expand_aliases(["start", "app", "chrome"]) == ["start", "app", "chrome"]

    def test_flags_not_expanded(self):
        assert _expand_aliases(["--profile", "work", "st"]) == ["--profile", "work", "status"]

    def test_empty_args(self):
        assert _expand_aliases([]) == []


class TestTargetTypeAliases:
    def test_a_maps_to_app(self):
        result = _expand_aliases(["start", "a", "chrome"])
        assert result == ["start", "app", "chrome"]

    def test_g_maps_to_group(self):
        result = _expand_aliases(["stop", "g", "work"])
        assert result == ["stop", "group", "work"]

    def test_combined_s_a(self):
        result = _expand_aliases(["s", "a", "chrome"])
        assert result == ["start", "app", "chrome"]

    def test_combined_x_g(self):
        result = _expand_aliases(["x", "g", "work"])
        assert result == ["stop", "group", "work"]


class TestAppAliasResolution:
    def test_resolve_by_alias(self, config):
        assert config.resolve_app_id("gc") == "chrome"
        assert config.resolve_app_id("browser") == "chrome"

    def test_resolve_by_exact_id(self, config):
        assert config.resolve_app_id("chrome") == "chrome"

    def test_resolve_unknown(self, config):
        assert config.resolve_app_id("unknown") is None

    def test_resolve_prefers_exact_id_over_alias(self, config):
        # If an app_id happens to also be another app's alias, exact ID wins
        assert config.resolve_app_id("chrome") == "chrome"
