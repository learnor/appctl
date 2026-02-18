"""Tests for rules.py (Wi-Fi condition rules)."""
import pytest
from unittest.mock import patch, MagicMock, call

from appctl.rules import get_enabled_rules, evaluate_rules


class TestGetEnabledRules:
    def test_returns_only_enabled(self, config):
        rules = get_enabled_rules(config)
        assert all(r.get("enabled", True) for r in rules)

    def test_disabled_rule_excluded(self, config):
        config.set_rule_enabled("office-wifi", False)
        rules = get_enabled_rules(config)
        ids = [r["id"] for r in rules]
        assert "office-wifi" not in ids

    def test_enabled_rule_included(self, config):
        rules = get_enabled_rules(config)
        ids = [r["id"] for r in rules]
        assert "office-wifi" in ids


class TestEvaluateRules:
    def test_matching_ssid_triggers_scene(self, config, scene_manager):
        with patch("appctl.utils.get_current_wifi_ssid", return_value="OfficeWiFi"), \
             patch.object(scene_manager, "switch_scene") as mock_switch:
            evaluate_rules(config, scene_manager)
            mock_switch.assert_called_once_with("work")

    def test_non_matching_ssid_no_action(self, config, scene_manager):
        with patch("appctl.utils.get_current_wifi_ssid", return_value="HomeNetwork"), \
             patch.object(scene_manager, "switch_scene") as mock_switch:
            evaluate_rules(config, scene_manager)
            mock_switch.assert_not_called()

    def test_disabled_rule_not_triggered(self, config, scene_manager):
        config.set_rule_enabled("office-wifi", False)
        with patch("appctl.utils.get_current_wifi_ssid", return_value="OfficeWiFi"), \
             patch.object(scene_manager, "switch_scene") as mock_switch:
            evaluate_rules(config, scene_manager)
            mock_switch.assert_not_called()

    def test_scene_switch_error_caught(self, config, scene_manager):
        with patch("appctl.utils.get_current_wifi_ssid", return_value="OfficeWiFi"), \
             patch.object(scene_manager, "switch_scene", side_effect=KeyError("work")):
            # Should not raise
            evaluate_rules(config, scene_manager)
