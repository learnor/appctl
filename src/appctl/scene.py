"""Scene switching, snapshots, and focus/exclusive mode."""
import datetime
from typing import Optional, List, Dict, Any

from .group_manager import GroupManager
from .app_manager import AppManager
from .logger import get_logger

log = get_logger()

BEFORE_FOCUS_SNAPSHOT = "__before_focus"


class SceneManager:
    def __init__(self, config, app_manager: AppManager, group_manager: GroupManager, dry_run: bool = False):
        self._config = config
        self._app_manager = app_manager
        self._group_manager = group_manager
        self._dry_run = dry_run

    # ---- Scenes ----

    def switch_scene(self, scene_id: str) -> bool:
        scene = self._config.get_scene(scene_id)
        if not scene:
            raise KeyError(f"Scene '{scene_id}' not found")

        print(f"\nSwitching to scene '{scene_id}'")

        for group_id in scene.get("stop_groups", []):
            if self._config.get_group(group_id):
                self._group_manager.stop_group(group_id)

        for group_id in scene.get("start_groups", []):
            if self._config.get_group(group_id):
                self._group_manager.start_group(group_id)

        log.info("Switched to scene '%s'", scene_id)
        return True

    def list_scenes(self) -> Dict[str, Any]:
        return self._config.get_scenes()

    # ---- Snapshots ----

    def snapshot_save(self, name: Optional[str] = None) -> str:
        if not name:
            name = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")

        apps = self._config.get_apps()
        running_ids = []
        for app_id, app in apps.items():
            if self._app_manager.is_running(app_id):
                running_ids.append(app_id)

        if self._dry_run:
            print(f"  [dry-run] would save snapshot '{name}' with apps: {running_ids}")
            return name

        self._config.save_snapshot(name, running_ids)
        print(f"  Snapshot '{name}' saved ({len(running_ids)} apps running)")
        log.info("Snapshot '%s' saved: %s", name, running_ids)
        return name

    def snapshot_restore(self, name: str) -> bool:
        data = self._config.load_snapshot(name)
        if not data:
            print(f"  ERROR: Snapshot '{name}' not found")
            return False

        snap_apps = set(data.get("apps", []))
        all_apps = self._config.get_apps()

        # Warn about apps no longer in profile
        missing = snap_apps - set(all_apps.keys())
        for app_id in missing:
            print(f"  WARNING: app '{app_id}' from snapshot not in current profile, skipping")

        valid_snap_apps = snap_apps & set(all_apps.keys())

        print(f"  Restoring snapshot '{name}'...")

        if self._dry_run:
            print(f"  [dry-run] would start: {sorted(valid_snap_apps)}")
            current_running = {aid for aid in all_apps if self._app_manager.is_running(aid)}
            to_stop = current_running - valid_snap_apps
            print(f"  [dry-run] would stop: {sorted(to_stop)}")
            return True

        # Stop running apps not in snapshot
        for app_id in all_apps:
            if self._app_manager.is_running(app_id) and app_id not in valid_snap_apps:
                self._app_manager.stop(app_id)

        # Start apps from snapshot
        for app_id in valid_snap_apps:
            if not self._app_manager.is_running(app_id):
                self._app_manager.start(app_id)

        log.info("Restored snapshot '%s'", name)
        return True

    def snapshot_list(self) -> List[str]:
        return self._config.list_snapshots()

    # ---- Focus / Exclusive mode ----

    def focus_app(self, app_id: str) -> bool:
        app = self._config.get_app(app_id)
        if not app:
            raise KeyError(f"App '{app_id}' not found")

        # Auto-save snapshot before focus
        self.snapshot_save(BEFORE_FOCUS_SNAPSHOT)

        all_apps = self._config.get_apps()
        print(f"\nFocus mode: keeping only '{app_id}'")

        if self._dry_run:
            others = [aid for aid in all_apps if aid != app_id]
            print(f"  [dry-run] would stop: {others}")
            return True

        for other_id in all_apps:
            if other_id != app_id and self._app_manager.is_running(other_id):
                self._app_manager.stop(other_id)

        if not self._app_manager.is_running(app_id):
            self._app_manager.start(app_id)

        log.info("Focus mode activated for '%s'", app_id)
        return True

    def focus_group(self, group_id: str) -> bool:
        group = self._config.get_group(group_id)
        if not group:
            raise KeyError(f"Group '{group_id}' not found")

        keep_apps = set(group.get("apps", []))

        # Auto-save snapshot before focus
        self.snapshot_save(BEFORE_FOCUS_SNAPSHOT)

        all_apps = self._config.get_apps()
        print(f"\nFocus mode: keeping only group '{group_id}'")

        if self._dry_run:
            others = [aid for aid in all_apps if aid not in keep_apps]
            print(f"  [dry-run] would stop: {others}")
            return True

        for app_id in all_apps:
            if app_id not in keep_apps and self._app_manager.is_running(app_id):
                self._app_manager.stop(app_id)

        self._group_manager.start_group(group_id)
        log.info("Focus mode activated for group '%s'", group_id)
        return True

    def focus_restore(self) -> bool:
        return self.snapshot_restore(BEFORE_FOCUS_SNAPSHOT)
