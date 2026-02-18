"""Tests for utils.py macOS command wrappers."""
import sys
from unittest.mock import patch, MagicMock

import pytest

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent.parent / "src"))
from appctl import utils


def _mock_run(returncode=0, stdout=b""):
    m = MagicMock()
    m.returncode = returncode
    m.stdout = stdout
    return m


class TestIsAppRunning:
    def test_running(self):
        with patch("subprocess.run", return_value=_mock_run(0)):
            assert utils.is_app_running("Google Chrome") is True

    def test_not_running(self):
        with patch("subprocess.run", return_value=_mock_run(1)):
            assert utils.is_app_running("Google Chrome") is False


class TestLaunchApp:
    def test_launch_by_bundle_id(self):
        with patch("subprocess.run", return_value=_mock_run(0)) as mock_run:
            result = utils.launch_app(bundle_id="com.google.Chrome")
            assert result is True
            cmd = mock_run.call_args[0][0]
            assert "-b" in cmd
            assert "com.google.Chrome" in cmd

    def test_launch_by_name(self):
        with patch("subprocess.run", return_value=_mock_run(0)) as mock_run:
            result = utils.launch_app(name="Google Chrome")
            assert result is True
            cmd = mock_run.call_args[0][0]
            assert "-a" in cmd

    def test_launch_by_path(self):
        with patch("subprocess.run", return_value=_mock_run(0)) as mock_run:
            result = utils.launch_app(path="/Applications/Google Chrome.app")
            assert result is True

    def test_launch_fail(self):
        with patch("subprocess.run", return_value=_mock_run(1)):
            assert utils.launch_app(name="SomeApp") is False

    def test_launch_no_args_raises(self):
        with pytest.raises(ValueError):
            utils.launch_app()


class TestQuitApp:
    def test_applescript_quit(self):
        with patch("subprocess.run", return_value=_mock_run(0)) as mock_run:
            result = utils.quit_app_applescript("Google Chrome")
            assert result is True
            cmd = mock_run.call_args[0][0]
            assert "osascript" in cmd

    def test_kill_app(self):
        with patch("subprocess.run", return_value=_mock_run(0)) as mock_run:
            result = utils.kill_app("Google Chrome")
            assert result is True
            assert "killall" in mock_run.call_args[0][0]

    def test_force_kill_app(self):
        with patch("subprocess.run", return_value=_mock_run(0)) as mock_run:
            result = utils.force_kill_app("Google Chrome")
            assert result is True
            cmd = mock_run.call_args[0][0]
            assert "-9" in cmd


class TestGetWifiSsid:
    def test_connected(self):
        output = b"     SSID: OfficeWiFi\n     BSSID: aa:bb:cc:dd:ee:ff\n"
        with patch("subprocess.run", return_value=_mock_run(0, output)):
            assert utils.get_current_wifi_ssid() == "OfficeWiFi"

    def test_not_connected(self):
        with patch("subprocess.run", return_value=_mock_run(1)):
            assert utils.get_current_wifi_ssid() == ""


class TestProgressBar:
    def test_progress_bar_completes(self, capsys):
        bar = utils.ProgressBar(3, label="Test")
        bar.update("step 1")
        bar.update("step 2")
        bar.update("step 3")
        bar.finish()
        out = capsys.readouterr().out
        assert "\n" in out
