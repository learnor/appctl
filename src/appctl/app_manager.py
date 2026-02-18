"""Single-app start / stop / restart / status operations."""
import time
from typing import Dict, Any, Optional

from . import utils
from .logger import get_logger

log = get_logger()

# How long to wait (seconds) after sending quit before checking
_QUIT_WAIT = 3
_QUIT_RETRIES = 3


class AppManager:
    def __init__(self, config, dry_run: bool = False):
        self._config = config
        self._dry_run = dry_run

    def _get_app(self, app_id: str) -> Dict[str, Any]:
        app = self._config.get_app(app_id)
        if app is None:
            raise KeyError(f"App '{app_id}' not found in profile")
        return app

    def is_running(self, app_id: str) -> bool:
        app = self._get_app(app_id)
        process_name = app.get("process_name") or app.get("name", "")
        return utils.is_app_running(process_name)

    def status(self, app_id: str) -> Dict[str, Any]:
        app = self._get_app(app_id)
        running = self.is_running(app_id)
        return {
            "id": app_id,
            "name": app.get("name", app_id),
            "running": running,
            "status": "running" if running else "stopped",
        }

    def start(self, app_id: str) -> bool:
        """Start the app. Returns True if running after the call."""
        app = self._get_app(app_id)
        name = app.get("name", app_id)
        process_name = app.get("process_name") or name

        if utils.is_app_running(process_name):
            log.debug("'%s' is already running", name)
            print(f"  {name}: already running")
            return True

        if self._dry_run:
            print(f"  [dry-run] would start: {name}")
            return True

        log.info("Starting '%s'", name)
        print(f"  Starting {name}...")

        success = utils.launch_app(
            path=app.get("path"),
            bundle_id=app.get("bundle_id"),
            name=name,
            args=app.get("launch_args") or [],
        )
        if not success:
            print(f"  ERROR: failed to launch {name}")
            log.error("Failed to launch '%s'", name)
            return False

        print(f"  {name}: started")
        return True

    def stop(self, app_id: str, force: bool = False) -> bool:
        """Stop the app. Returns True if stopped after the call."""
        app = self._get_app(app_id)
        name = app.get("name", app_id)
        process_name = app.get("process_name") or name
        quit_method = app.get("quit_method", "applescript")

        if not utils.is_app_running(process_name):
            log.debug("'%s' is not running", name)
            print(f"  {name}: not running")
            return True

        if self._dry_run:
            print(f"  [dry-run] would stop: {name}")
            return True

        log.info("Stopping '%s'", name)

        # 1. Try AppleScript quit
        if quit_method == "applescript":
            log.debug("AppleScript quit '%s'", name)
            utils.quit_app_applescript(name)
            for _ in range(_QUIT_RETRIES):
                time.sleep(_QUIT_WAIT)
                if not utils.is_app_running(process_name):
                    print(f"  {name}: stopped")
                    return True

        # 2. SIGTERM via killall
        log.debug("killall '%s'", process_name)
        utils.kill_app(process_name)
        time.sleep(_QUIT_WAIT)
        if not utils.is_app_running(process_name):
            print(f"  {name}: stopped")
            return True

        # 3. SIGKILL (only with --force)
        if force:
            log.debug("killall -9 '%s'", process_name)
            utils.force_kill_app(process_name)
            time.sleep(1)
            if not utils.is_app_running(process_name):
                print(f"  {name}: force-killed")
                return True

        print(f"  ERROR: could not stop {name}")
        log.error("Could not stop '%s'", name)
        return False

    def restart(self, app_id: str, force: bool = False) -> bool:
        self.stop(app_id, force=force)
        time.sleep(1)
        return self.start(app_id)
