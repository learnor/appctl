"""Group-level batch operations (sequential and parallel)."""
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, Any, List, Optional

from .app_manager import AppManager
from .utils import ProgressBar
from .logger import get_logger

log = get_logger()


class GroupManager:
    def __init__(self, config, app_manager: AppManager, dry_run: bool = False):
        self._config = config
        self._app_manager = app_manager
        self._dry_run = dry_run

    def _resolve_group(self, group_id: str):
        group = self._config.get_group(group_id)
        if group is None:
            raise KeyError(f"Group '{group_id}' not found in profile")
        return group

    def _ordered_apps(self, group: Dict[str, Any], action: str) -> List[str]:
        """Return app IDs in the correct order for the given action."""
        all_apps = group.get("apps", [])
        if action in ("start", "restart"):
            order = group.get("launch_order", [])
        else:
            order = group.get("quit_order", [])
        # Ordered apps first, then any remaining apps not listed in order
        seen = set()
        result = []
        for app_id in order:
            if app_id in all_apps and app_id not in seen:
                result.append(app_id)
                seen.add(app_id)
        for app_id in all_apps:
            if app_id not in seen:
                result.append(app_id)
                seen.add(app_id)
        return result

    def _run_parallel(self, action_fn, app_ids: List[str], label: str) -> Dict[str, bool]:
        results = {}
        print(f"{label} (parallel)")
        bar = ProgressBar(len(app_ids), label)
        lock_results = {}

        with ThreadPoolExecutor(max_workers=len(app_ids)) as executor:
            futures = {executor.submit(action_fn, app_id): app_id for app_id in app_ids}
            for future in as_completed(futures):
                app_id = futures[future]
                try:
                    lock_results[app_id] = future.result()
                except Exception as exc:
                    log.error("App '%s' raised an exception: %s", app_id, exc)
                    lock_results[app_id] = False
                bar.update(app_id)

        bar.finish()
        return lock_results

    def _run_sequential(self, action_fn, app_ids: List[str], delay: float, label: str) -> Dict[str, bool]:
        results = {}
        bar = ProgressBar(len(app_ids), label)
        for app_id in app_ids:
            bar.update(app_id)
            try:
                results[app_id] = action_fn(app_id)
            except Exception as exc:
                log.error("App '%s' raised an exception: %s", app_id, exc)
                results[app_id] = False
            if delay > 0:
                time.sleep(delay)
        bar.finish()
        return results

    def _run_group(self, group_id: str, action: str, parallel_override: Optional[bool] = None, force: bool = False) -> Dict[str, bool]:
        group = self._resolve_group(group_id)
        ordered = self._ordered_apps(group, action)
        if not ordered:
            print(f"  Group '{group_id}' has no apps")
            return {}

        use_parallel = parallel_override if parallel_override is not None else group.get("parallel", False)
        delay = float(group.get("launch_delay", 0.0)) if not use_parallel else 0.0
        label = f"{action.capitalize()} group '{group_id}'"

        if action == "start":
            fn = self._app_manager.start
        elif action == "stop":
            fn = lambda app_id: self._app_manager.stop(app_id, force=force)
        elif action == "restart":
            fn = lambda app_id: self._app_manager.restart(app_id, force=force)
        else:
            raise ValueError(f"Unknown action: {action}")

        print(f"\n{label}")
        if use_parallel:
            return self._run_parallel(fn, ordered, label)
        else:
            return self._run_sequential(fn, ordered, delay, label)

    def start_group(self, group_id: str, parallel: Optional[bool] = None) -> Dict[str, bool]:
        if group_id == "all":
            results = {}
            for gid in self._config.get_groups():
                results.update(self._run_group(gid, "start", parallel))
            return results
        return self._run_group(group_id, "start", parallel)

    def stop_group(self, group_id: str, parallel: Optional[bool] = None, force: bool = False) -> Dict[str, bool]:
        if group_id == "all":
            results = {}
            for gid in self._config.get_groups():
                results.update(self._run_group(gid, "stop", parallel, force=force))
            return results
        return self._run_group(group_id, "stop", parallel, force=force)

    def restart_group(self, group_id: str, parallel: Optional[bool] = None, force: bool = False) -> Dict[str, bool]:
        if group_id == "all":
            results = {}
            for gid in self._config.get_groups():
                results.update(self._run_group(gid, "restart", parallel, force=force))
            return results
        return self._run_group(group_id, "restart", parallel, force=force)

    def status_group(self, group_id: str) -> List[Dict[str, Any]]:
        group = self._resolve_group(group_id)
        return [self._app_manager.status(app_id) for app_id in group.get("apps", [])]
