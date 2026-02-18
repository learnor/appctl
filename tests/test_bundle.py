"""Tests for bundle.py (export/import)."""
import json
from pathlib import Path
from unittest.mock import patch

import pytest


class TestBundleExport:
    def test_export_includes_all_apps(self, config, tmp_path):
        from appctl.bundle import export_bundle
        output = tmp_path / "bundle.json"
        export_bundle(config, str(output))
        assert output.exists()
        with open(output) as f:
            bundle = json.load(f)
        assert "chrome" in bundle["apps"]
        assert "slack" in bundle["apps"]
        assert "work" in bundle["groups"]

    def test_export_only_metadata_fields(self, config, tmp_path):
        from appctl.bundle import export_bundle
        output = tmp_path / "bundle.json"
        export_bundle(config, str(output))
        with open(output) as f:
            bundle = json.load(f)
        chrome = bundle["apps"]["chrome"]
        # Should NOT include runtime fields like process_name, path, launch_args
        assert "launch_args" not in chrome
        assert "process_name" not in chrome
        # Should include metadata
        assert "name" in chrome
        assert "cask_name" in chrome

    def test_export_has_version_and_timestamp(self, config, tmp_path):
        from appctl.bundle import export_bundle
        output = tmp_path / "bundle.json"
        export_bundle(config, str(output))
        with open(output) as f:
            bundle = json.load(f)
        assert bundle["version"] == 1
        assert "exported_at" in bundle
        assert "source_profile" in bundle

    def test_export_group_metadata_only(self, config, tmp_path):
        from appctl.bundle import export_bundle
        output = tmp_path / "bundle.json"
        export_bundle(config, str(output))
        with open(output) as f:
            bundle = json.load(f)
        work_group = bundle["groups"]["work"]
        # Should NOT include parallel, launch_order, quit_order, launch_delay
        assert "parallel" not in work_group
        assert "launch_order" not in work_group
        assert "description" in work_group
        assert "apps" in work_group


class TestBundleImport:
    def test_import_writes_to_config(self, config, tmp_path, sample_bundle_data):
        from appctl.bundle import import_bundle
        bundle_path = tmp_path / "bundle.json"
        bundle_path.write_text(json.dumps(sample_bundle_data))

        with patch("appctl.upgrader.brew_install", return_value=True):
            result = import_bundle(config, str(bundle_path), non_interactive=True)

        assert result["installed"] > 0 or result["skipped"] > 0
        assert config.get_app("chrome") is not None
        assert config.get_app("slack") is not None

    def test_import_creates_groups(self, config, tmp_path, sample_bundle_data):
        from appctl.bundle import import_bundle
        bundle_path = tmp_path / "bundle.json"
        bundle_path.write_text(json.dumps(sample_bundle_data))

        with patch("appctl.upgrader.brew_install", return_value=True):
            import_bundle(config, str(bundle_path), non_interactive=True)

        group = config.get_group("work")
        assert group is not None

    def test_import_file_not_found(self, config):
        from appctl.bundle import import_bundle
        result = import_bundle(config, "/nonexistent/path.json", non_interactive=True)
        assert result == {}
