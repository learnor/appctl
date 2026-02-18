"""CLI integration tests."""
import sys
import json
import pytest
from unittest.mock import patch, MagicMock
from io import StringIO


def run_cli(argv, config_fixture):
    """Helper to invoke CLI with a given config."""
    from appctl.cli import build_parser, _expand_aliases, COMMAND_MAP, _make_components
    from appctl.app_manager import AppManager
    from appctl.group_manager import GroupManager
    from appctl.scene import SceneManager
    from appctl.upgrader import Upgrader

    expanded = _expand_aliases(argv)
    parser = build_parser()
    args = parser.parse_args(expanded)

    if not args.command:
        return args

    app_mgr = AppManager(config_fixture)
    grp_mgr = GroupManager(config_fixture, app_mgr)
    scene_mgr = SceneManager(config_fixture, app_mgr, grp_mgr)
    upgrader = Upgrader(config_fixture, app_mgr)

    handler = COMMAND_MAP.get(args.command)
    if handler:
        handler(args, config=config_fixture, app_mgr=app_mgr,
                grp_mgr=grp_mgr, scene_mgr=scene_mgr, upgrader=upgrader)
    return args


class TestCLICommandAliases:
    def test_s_a_chrome_calls_start(self, config, mock_utils, capsys):
        mock_utils.is_app_running.return_value = False
        mock_utils.launch_app.return_value = True
        run_cli(["s", "a", "chrome"], config)
        mock_utils.launch_app.assert_called_once()

    def test_x_g_work_calls_stop(self, config, mock_utils, capsys):
        mock_utils.is_app_running.return_value = True
        mock_utils.quit_app_applescript.return_value = True
        run_cli(["x", "g", "work"], config)
        mock_utils.quit_app_applescript.assert_called()

    def test_st_shows_status(self, config, mock_utils, capsys):
        mock_utils.is_app_running.return_value = True
        run_cli(["st"], config)
        out = capsys.readouterr().out
        assert "chrome" in out or "slack" in out


class TestCLIStatus:
    def test_status_all(self, config, mock_utils, capsys):
        mock_utils.is_app_running.return_value = False
        run_cli(["status"], config)
        out = capsys.readouterr().out
        assert "chrome" in out

    def test_status_app(self, config, mock_utils, capsys):
        mock_utils.is_app_running.return_value = True
        run_cli(["status", "app", "chrome"], config)
        out = capsys.readouterr().out
        assert "running" in out

    def test_status_json(self, config, mock_utils, capsys):
        mock_utils.is_app_running.return_value = True
        run_cli(["--json", "status", "app", "chrome"], config)
        out = capsys.readouterr().out
        data = json.loads(out)
        assert data["id"] == "chrome"
        assert data["running"] is True


class TestCLIList:
    def test_list_apps(self, config, capsys):
        run_cli(["list", "apps"], config)
        out = capsys.readouterr().out
        assert "chrome" in out

    def test_list_groups(self, config, capsys):
        run_cli(["list", "groups"], config)
        out = capsys.readouterr().out
        assert "work" in out

    def test_list_all(self, config, capsys):
        run_cli(["list"], config)
        out = capsys.readouterr().out
        assert "chrome" in out
        assert "work" in out


class TestCLIProfile:
    def test_profile_list(self, config, capsys):
        run_cli(["profile", "list"], config)
        out = capsys.readouterr().out
        assert "test" in out

    def test_profile_create_and_delete(self, config, capsys):
        run_cli(["profile", "create", "temp_profile"], config)
        assert config.profile_exists("temp_profile")
        run_cli(["profile", "delete", "temp_profile"], config)
        assert not config.profile_exists("temp_profile")

    def test_profile_show(self, config, capsys):
        run_cli(["profile", "show", "test"], config)
        out = capsys.readouterr().out
        data = json.loads(out)
        assert "apps" in data


class TestCLIConfig:
    def test_config_validate_valid(self, config, capsys):
        run_cli(["config", "validate"], config)
        out = capsys.readouterr().out
        assert "valid" in out.lower()

    def test_config_show(self, config, capsys):
        run_cli(["config", "show"], config)
        out = capsys.readouterr().out
        data = json.loads(out)
        assert "apps" in data


class TestCLISnapshot:
    def test_snapshot_save_and_list(self, config, mock_utils, capsys):
        mock_utils.is_app_running.return_value = False
        run_cli(["snapshot", "save", "test_snap"], config)
        run_cli(["snapshot", "list"], config)
        out = capsys.readouterr().out
        assert "test_snap" in out


class TestCLIExpandAliasWithFlags:
    def test_start_with_parallel_flag(self, config, mock_utils):
        mock_utils.is_app_running.return_value = False
        mock_utils.launch_app.return_value = True
        # Should not raise
        run_cli(["start", "group", "work", "--parallel"], config)
