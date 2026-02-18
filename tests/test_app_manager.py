"""Tests for app_manager.py."""
import pytest
from unittest.mock import patch, MagicMock, call


class TestAppManagerStart:
    def test_start_not_running(self, app_manager, mock_utils):
        mock_utils.is_app_running.return_value = False
        mock_utils.launch_app.return_value = True
        result = app_manager.start("chrome")
        assert result is True
        mock_utils.launch_app.assert_called_once()

    def test_start_already_running(self, app_manager, mock_utils):
        mock_utils.is_app_running.return_value = True
        result = app_manager.start("chrome")
        assert result is True
        mock_utils.launch_app.assert_not_called()

    def test_start_launch_fails(self, app_manager, mock_utils):
        mock_utils.is_app_running.return_value = False
        mock_utils.launch_app.return_value = False
        result = app_manager.start("chrome")
        assert result is False

    def test_start_unknown_app(self, app_manager):
        with pytest.raises(KeyError):
            app_manager.start("nonexistent")

    def test_start_dry_run(self, config, mock_utils):
        from appctl.app_manager import AppManager
        mgr = AppManager(config, dry_run=True)
        mock_utils.is_app_running.return_value = False
        result = mgr.start("chrome")
        assert result is True
        mock_utils.launch_app.assert_not_called()


class TestAppManagerStop:
    def test_stop_not_running(self, app_manager, mock_utils):
        mock_utils.is_app_running.return_value = False
        result = app_manager.stop("chrome")
        assert result is True
        mock_utils.quit_app_applescript.assert_not_called()

    def test_stop_applescript_success(self, app_manager, mock_utils):
        # Running -> quit via applescript -> not running
        mock_utils.is_app_running.side_effect = [True, False]
        mock_utils.quit_app_applescript.return_value = True
        result = app_manager.stop("chrome")
        assert result is True

    def test_stop_force_kills_when_needed(self, app_manager, mock_utils):
        # 1 initial + 3 applescript retries + 1 after killall + 1 after force_kill = 6 calls
        mock_utils.is_app_running.side_effect = [True, True, True, True, True, False]
        mock_utils.quit_app_applescript.return_value = True
        mock_utils.kill_app.return_value = True
        mock_utils.force_kill_app.return_value = True
        result = app_manager.stop("chrome", force=True)
        assert result is True
        mock_utils.force_kill_app.assert_called_once()


class TestAppManagerStatus:
    def test_status_running(self, app_manager, mock_utils):
        mock_utils.is_app_running.return_value = True
        s = app_manager.status("chrome")
        assert s["running"] is True
        assert s["status"] == "running"
        assert s["id"] == "chrome"

    def test_status_stopped(self, app_manager, mock_utils):
        mock_utils.is_app_running.return_value = False
        s = app_manager.status("chrome")
        assert s["running"] is False
        assert s["status"] == "stopped"


class TestAppManagerRestart:
    def test_restart(self, app_manager, mock_utils):
        # Running -> stop -> not running -> start -> running
        mock_utils.is_app_running.side_effect = [True, False, False]
        mock_utils.quit_app_applescript.return_value = True
        mock_utils.launch_app.return_value = True
        result = app_manager.restart("chrome")
        assert result is True
