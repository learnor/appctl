"""Shared pytest fixtures."""
import json
import sys
import os
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# Add src/ to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    """Patch time.sleep globally so tests run fast."""
    monkeypatch.setattr("time.sleep", lambda _: None)

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def sample_profile_data():
    with open(FIXTURES_DIR / "sample_profile.json") as f:
        return json.load(f)


@pytest.fixture
def sample_bundle_data():
    with open(FIXTURES_DIR / "sample_bundle.json") as f:
        return json.load(f)


@pytest.fixture
def tmp_config_dir(tmp_path):
    """Create a temp config directory with profiles/ and snapshots/ subdirs."""
    (tmp_path / "profiles").mkdir()
    (tmp_path / "snapshots").mkdir()
    return tmp_path


@pytest.fixture
def profile_config(tmp_config_dir, sample_profile_data):
    """A ProfileConfig loaded with sample_profile data."""
    from appctl.config import ProfileConfig
    profiles_dir = tmp_config_dir / "profiles"
    profile_path = profiles_dir / "test.json"
    profile_path.write_text(json.dumps(sample_profile_data))
    return ProfileConfig("test", profiles_dir)


@pytest.fixture
def config(tmp_config_dir, sample_profile_data):
    """A Config facade backed by temp directory + sample profile."""
    from appctl.config import Config, GlobalConfig, GLOBAL_CONFIG_PATH, PROFILES_DIR, SNAPSHOTS_DIR

    global_path = tmp_config_dir / "config.json"
    profiles_dir = tmp_config_dir / "profiles"
    snapshots_dir = tmp_config_dir / "snapshots"

    global_data = {"active_profile": "test", "global": {"log_level": "INFO", "log_file": ""}}
    global_path.write_text(json.dumps(global_data))

    profile_path = profiles_dir / "test.json"
    profile_path.write_text(json.dumps(sample_profile_data))

    return Config(
        global_config_path=global_path,
        profiles_dir=profiles_dir,
        snapshots_dir=snapshots_dir,
    )


@pytest.fixture
def mock_utils():
    """Mock all utils functions."""
    with patch("appctl.utils.is_app_running", return_value=False) as mock_running, \
         patch("appctl.utils.launch_app", return_value=True) as mock_launch, \
         patch("appctl.utils.quit_app_applescript", return_value=True) as mock_quit_as, \
         patch("appctl.utils.kill_app", return_value=True) as mock_kill, \
         patch("appctl.utils.force_kill_app", return_value=True) as mock_fkill, \
         patch("appctl.utils.get_current_wifi_ssid", return_value="") as mock_wifi:
        mocks = MagicMock()
        mocks.is_app_running = mock_running
        mocks.launch_app = mock_launch
        mocks.quit_app_applescript = mock_quit_as
        mocks.kill_app = mock_kill
        mocks.force_kill_app = mock_fkill
        mocks.get_current_wifi_ssid = mock_wifi
        yield mocks


@pytest.fixture
def app_manager(config, mock_utils):
    from appctl.app_manager import AppManager
    return AppManager(config)


@pytest.fixture
def group_manager(config, app_manager):
    from appctl.group_manager import GroupManager
    return GroupManager(config, app_manager)


@pytest.fixture
def scene_manager(config, app_manager, group_manager):
    from appctl.scene import SceneManager
    return SceneManager(config, app_manager, group_manager)
