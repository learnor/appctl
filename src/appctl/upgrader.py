"""Homebrew Cask batch upgrade."""
import subprocess
from typing import List, Dict, Any, Optional

from .logger import get_logger

log = get_logger()


def _brew(args: List[str]) -> subprocess.CompletedProcess:
    return subprocess.run(["brew"] + args)


def check_outdated(cask_name: str) -> bool:
    """Return True if the cask has an available upgrade."""
    result = subprocess.run(
        ["brew", "outdated", "--cask", cask_name],
        capture_output=True,
    )
    return bool(result.stdout.strip())


def brew_upgrade(cask_name: str) -> bool:
    """Upgrade a cask. Streams output to the terminal."""
    print(f"  Upgrading {cask_name}...")
    result = _brew(["upgrade", "--cask", cask_name])
    return result.returncode == 0


def brew_install(cask_name: str) -> bool:
    """Install a cask. Streams output to the terminal."""
    print(f"  Installing {cask_name}...")
    result = _brew(["install", "--cask", cask_name])
    return result.returncode == 0


class Upgrader:
    def __init__(self, config, app_manager, dry_run: bool = False, no_stop: bool = False, no_restart: bool = False):
        self._config = config
        self._app_manager = app_manager
        self._dry_run = dry_run
        self._no_stop = no_stop
        self._no_restart = no_restart

    def _get_upgradeable_apps(self, app_ids: Optional[List[str]] = None) -> List[str]:
        apps = self._config.get_apps()
        if app_ids:
            return [aid for aid in app_ids if apps.get(aid, {}).get("cask_name")]
        return [aid for aid, app in apps.items() if app.get("cask_name")]

    def upgrade_apps(self, app_ids: Optional[List[str]] = None) -> Dict[str, str]:
        """Upgrade apps. Returns dict of app_id -> 'ok'/'skipped'/'failed'/'no_cask'."""
        targets = self._get_upgradeable_apps(app_ids)
        if not targets:
            print("No apps with cask_name configured.")
            return {}

        results = {}
        was_running = {}

        for app_id in targets:
            app = self._config.get_app(app_id)
            cask_name = app["cask_name"]
            name = app.get("name", app_id)

            if self._dry_run:
                is_outdated = check_outdated(cask_name)
                status = "outdated" if is_outdated else "up-to-date"
                print(f"  {name} ({cask_name}): {status}")
                results[app_id] = status
                continue

            # Stop if running (unless --no-stop)
            if not self._no_stop and self._app_manager.is_running(app_id):
                was_running[app_id] = True
                print(f"  Stopping {name} before upgrade...")
                self._app_manager.stop(app_id)

            ok = brew_upgrade(cask_name)
            results[app_id] = "ok" if ok else "failed"

            if ok:
                log.info("Upgraded '%s' via cask '%s'", name, cask_name)
                # Restart if it was running (unless --no-restart)
                if not self._no_restart and was_running.get(app_id):
                    print(f"  Restarting {name}...")
                    self._app_manager.start(app_id)
            else:
                log.error("Failed to upgrade '%s'", name)

        return results

    def upgrade_group(self, group_id: str) -> Dict[str, str]:
        group = self._config.get_group(group_id)
        if not group:
            raise KeyError(f"Group '{group_id}' not found")
        return self.upgrade_apps(group.get("apps", []))
