"""Tests for group_manager.py."""
import pytest
from unittest.mock import patch, MagicMock


class TestGroupManagerStart:
    def test_start_group_respects_launch_order(self, group_manager, mock_utils):
        mock_utils.is_app_running.return_value = False
        mock_utils.launch_app.return_value = True

        call_order = []
        original_start = group_manager._app_manager.start

        def tracking_start(app_id):
            call_order.append(app_id)
            return original_start(app_id)

        group_manager._app_manager.start = tracking_start
        group_manager.start_group("work")

        # launch_order in fixture is ["cursor", "chrome", "slack"]
        assert call_order == ["cursor", "chrome", "slack"]

    def test_start_group_unknown(self, group_manager):
        with pytest.raises(KeyError):
            group_manager.start_group("nonexistent")

    def test_start_group_all(self, group_manager, mock_utils):
        mock_utils.is_app_running.return_value = False
        mock_utils.launch_app.return_value = True
        results = group_manager.start_group("all")
        assert isinstance(results, dict)

    def test_start_group_parallel(self, group_manager, mock_utils):
        mock_utils.is_app_running.return_value = False
        mock_utils.launch_app.return_value = True
        # 'browsers' group has parallel=True
        results = group_manager.start_group("browsers")
        assert isinstance(results, dict)

    def test_start_group_parallel_override(self, group_manager, mock_utils):
        mock_utils.is_app_running.return_value = False
        mock_utils.launch_app.return_value = True
        # Force parallel on 'work' (normally sequential) and verify it runs successfully
        results = group_manager.start_group("work", parallel=True)
        assert isinstance(results, dict)
        # All 3 apps in 'work' should have results
        assert len(results) == 3


class TestGroupManagerStop:
    def test_stop_group(self, group_manager, mock_utils):
        mock_utils.is_app_running.return_value = True
        mock_utils.quit_app_applescript.return_value = True
        results = group_manager.stop_group("work")
        assert isinstance(results, dict)

    def test_stop_group_force(self, group_manager, mock_utils):
        mock_utils.is_app_running.side_effect = [True] + [True] * 20 + [False] * 20
        mock_utils.quit_app_applescript.return_value = True
        mock_utils.kill_app.return_value = True
        mock_utils.force_kill_app.return_value = True
        results = group_manager.stop_group("work", force=True)
        assert isinstance(results, dict)


class TestGroupManagerStatus:
    def test_status_group(self, group_manager, mock_utils):
        mock_utils.is_app_running.return_value = True
        statuses = group_manager.status_group("work")
        assert len(statuses) == 3  # work group has chrome, slack, cursor
        assert all(s["running"] for s in statuses)
