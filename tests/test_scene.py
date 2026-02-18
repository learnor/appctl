"""Tests for scene.py (scenes, snapshots, focus mode)."""
import json
import pytest


class TestSnapshots:
    def test_snapshot_save(self, scene_manager, config, mock_utils):
        mock_utils.is_app_running.return_value = True
        name = scene_manager.snapshot_save("morning")
        snap = config.load_snapshot("morning")
        assert snap is not None
        assert set(snap["apps"]) == {"chrome", "slack", "cursor"}

    def test_snapshot_save_only_running(self, scene_manager, config, mock_utils):
        # Only chrome is running
        def running(process_name):
            return process_name == "Google Chrome"
        mock_utils.is_app_running.side_effect = running
        scene_manager.snapshot_save("partial")
        snap = config.load_snapshot("partial")
        assert snap["apps"] == ["chrome"]

    def test_snapshot_restore(self, scene_manager, config, mock_utils):
        # Save a snapshot with chrome + slack
        config.save_snapshot("restore_test", ["chrome", "slack"])
        # Currently cursor is running but not in snapshot
        def running(process_name):
            return process_name == "Cursor"
        mock_utils.is_app_running.side_effect = running
        mock_utils.launch_app.return_value = True
        mock_utils.quit_app_applescript.return_value = True
        result = scene_manager.snapshot_restore("restore_test")
        assert result is True

    def test_snapshot_restore_missing(self, scene_manager):
        result = scene_manager.snapshot_restore("does_not_exist")
        assert result is False

    def test_snapshot_restore_skips_missing_profile_apps(self, scene_manager, config, mock_utils):
        # Snapshot references an app no longer in profile
        config.save_snapshot("old_snap", ["chrome", "obsolete_app"])
        mock_utils.is_app_running.return_value = False
        mock_utils.launch_app.return_value = True
        result = scene_manager.snapshot_restore("old_snap")
        assert result is True  # Should succeed, skipping 'obsolete_app'

    def test_snapshot_list(self, scene_manager, config):
        config.save_snapshot("snap1", ["chrome"])
        config.save_snapshot("snap2", ["slack"])
        snaps = scene_manager.snapshot_list()
        assert "snap1" in snaps
        assert "snap2" in snaps


class TestFocusMode:
    def test_focus_app_saves_before_snapshot(self, scene_manager, config, mock_utils):
        mock_utils.is_app_running.return_value = False
        mock_utils.launch_app.return_value = True
        scene_manager.focus_app("chrome")
        snap = config.load_snapshot("__before_focus")
        assert snap is not None

    def test_focus_app_stops_others(self, scene_manager, mock_utils):
        mock_utils.is_app_running.return_value = True
        mock_utils.quit_app_applescript.return_value = True
        stopped = []
        original_stop = scene_manager._app_manager.stop

        def track_stop(app_id, force=False):
            stopped.append(app_id)
            return True

        scene_manager._app_manager.stop = track_stop
        scene_manager.focus_app("chrome")
        assert "slack" in stopped
        assert "cursor" in stopped
        assert "chrome" not in stopped

    def test_focus_group(self, scene_manager, config, mock_utils):
        mock_utils.is_app_running.return_value = True
        mock_utils.quit_app_applescript.return_value = True
        mock_utils.launch_app.return_value = True
        result = scene_manager.focus_group("work")
        assert result is True
        snap = config.load_snapshot("__before_focus")
        assert snap is not None

    def test_focus_restore(self, scene_manager, config, mock_utils):
        config.save_snapshot("__before_focus", ["chrome"])
        mock_utils.is_app_running.return_value = False
        mock_utils.launch_app.return_value = True
        result = scene_manager.focus_restore()
        assert result is True


class TestSceneSwitching:
    def test_switch_scene(self, scene_manager, mock_utils):
        mock_utils.is_app_running.return_value = False
        mock_utils.launch_app.return_value = True
        result = scene_manager.switch_scene("work")
        assert result is True

    def test_switch_scene_unknown(self, scene_manager):
        with pytest.raises(KeyError):
            scene_manager.switch_scene("nonexistent")

    def test_list_scenes(self, scene_manager):
        scenes = scene_manager.list_scenes()
        assert "work" in scenes
