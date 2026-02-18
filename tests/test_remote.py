"""Tests for remote.py (SSH forwarding)."""
import pytest
from unittest.mock import patch, MagicMock

from appctl.remote import run_remote


class TestRunRemote:
    def test_runs_ssh_with_correct_args(self):
        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(returncode=0)
            result = run_remote("user@macmini", ["status"])
            assert result == 0
            cmd = mock_run.call_args[0][0]
            assert cmd[0] == "ssh"
            assert cmd[1] == "user@macmini"
            assert cmd[2] == "appctl"
            assert "status" in cmd

    def test_forwards_all_args(self):
        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(returncode=0)
            run_remote("user@host", ["start", "group", "work"])
            cmd = mock_run.call_args[0][0]
            assert "start" in cmd
            assert "group" in cmd
            assert "work" in cmd

    def test_returns_remote_exit_code(self):
        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(returncode=1)
            result = run_remote("user@host", ["status"])
            assert result == 1

    def test_forwards_zero_extra_args(self):
        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(returncode=0)
            run_remote("user@host", [])
            cmd = mock_run.call_args[0][0]
            assert cmd == ["ssh", "user@host", "appctl"]
