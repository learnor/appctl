"""Configuration management: GlobalConfig, ProfileConfig, and Config facade."""
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

CONFIG_DIR = Path.home() / ".config" / "appctl"
GLOBAL_CONFIG_PATH = CONFIG_DIR / "config.json"
PROFILES_DIR = CONFIG_DIR / "profiles"
SNAPSHOTS_DIR = CONFIG_DIR / "snapshots"

_EMPTY_PROFILE = {
    "version": 1,
    "apps": {},
    "groups": {},
    "schedules": [],
    "autostart": {"enabled_groups": []},
    "scenes": {},
    "rules": [],
}

_DEFAULT_GLOBAL = {
    "active_profile": "default",
    "global": {
        "log_level": "INFO",
        "log_file": str(CONFIG_DIR / "appctl.log"),
    },
}


class GlobalConfig:
    """Manages ~/.config/appctl/config.json (global settings)."""

    def __init__(self, path: Path = GLOBAL_CONFIG_PATH):
        self._path = path
        self._data: Dict[str, Any] = {}
        self._load()

    def _load(self):
        if self._path.exists():
            with open(self._path) as f:
                self._data = json.load(f)
        else:
            self._data = dict(_DEFAULT_GLOBAL)

    def save(self):
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with open(self._path, "w") as f:
            json.dump(self._data, f, indent=2, ensure_ascii=False)
            f.write("\n")

    @property
    def active_profile(self) -> str:
        return self._data.get("active_profile", "default")

    @active_profile.setter
    def active_profile(self, name: str):
        self._data["active_profile"] = name
        self.save()

    @property
    def log_level(self) -> str:
        return self._data.get("global", {}).get("log_level", "INFO")

    @property
    def log_file(self) -> str:
        return self._data.get("global", {}).get(
            "log_file", str(CONFIG_DIR / "appctl.log")
        )

    def to_dict(self) -> Dict[str, Any]:
        return dict(self._data)


class ProfileConfig:
    """Manages a single ~/.config/appctl/profiles/<name>.json."""

    def __init__(self, name: str, profiles_dir: Path = PROFILES_DIR):
        self._name = name
        self._path = profiles_dir / f"{name}.json"
        self._data: Dict[str, Any] = {}
        self._load()

    def _load(self):
        if self._path.exists():
            with open(self._path) as f:
                self._data = json.load(f)
        else:
            import copy
            self._data = copy.deepcopy(_EMPTY_PROFILE)

    def save(self):
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with open(self._path, "w") as f:
            json.dump(self._data, f, indent=2, ensure_ascii=False)
            f.write("\n")

    @property
    def name(self) -> str:
        return self._name

    @property
    def path(self) -> Path:
        return self._path

    @property
    def exists(self) -> bool:
        return self._path.exists()

    def to_dict(self) -> Dict[str, Any]:
        return self._data

    # ---- apps ----

    def get_apps(self) -> Dict[str, Any]:
        return self._data.get("apps", {})

    def get_app(self, app_id: str) -> Optional[Dict[str, Any]]:
        return self._data.get("apps", {}).get(app_id)

    def add_app(self, app_id: str, app_data: Dict[str, Any]):
        self._data.setdefault("apps", {})[app_id] = app_data
        self.save()

    def remove_app(self, app_id: str):
        self._data.get("apps", {}).pop(app_id, None)
        # Clean up references in all groups
        for group in self._data.get("groups", {}).values():
            for key in ("apps", "launch_order", "quit_order"):
                lst = group.get(key, [])
                if app_id in lst:
                    lst.remove(app_id)
        self.save()

    def resolve_app_id(self, name: str) -> Optional[str]:
        """Resolve app_id by exact ID or alias."""
        apps = self._data.get("apps", {})
        if name in apps:
            return name
        for app_id, app in apps.items():
            if name in app.get("aliases", []):
                return app_id
        return None

    # ---- groups ----

    def get_groups(self) -> Dict[str, Any]:
        return self._data.get("groups", {})

    def get_group(self, group_id: str) -> Optional[Dict[str, Any]]:
        return self._data.get("groups", {}).get(group_id)

    def add_group(self, group_id: str, group_data: Dict[str, Any]):
        self._data.setdefault("groups", {})[group_id] = group_data
        self.save()

    def remove_group(self, group_id: str):
        self._data.get("groups", {}).pop(group_id, None)
        self.save()

    # ---- schedules ----

    def get_schedules(self) -> List[Dict[str, Any]]:
        return self._data.get("schedules", [])

    def add_schedule(self, schedule: Dict[str, Any]):
        self._data.setdefault("schedules", []).append(schedule)
        self.save()

    def remove_schedule(self, schedule_id: str):
        self._data["schedules"] = [
            s for s in self._data.get("schedules", []) if s.get("id") != schedule_id
        ]
        self.save()

    # ---- autostart ----

    def get_autostart(self) -> Dict[str, Any]:
        return self._data.get("autostart", {"enabled_groups": []})

    def set_autostart_group(self, group_id: str, enabled: bool):
        autostart = self._data.setdefault("autostart", {"enabled_groups": []})
        enabled_groups = autostart.setdefault("enabled_groups", [])
        if enabled and group_id not in enabled_groups:
            enabled_groups.append(group_id)
        elif not enabled and group_id in enabled_groups:
            enabled_groups.remove(group_id)
        self.save()

    # ---- scenes ----

    def get_scenes(self) -> Dict[str, Any]:
        return self._data.get("scenes", {})

    def get_scene(self, scene_id: str) -> Optional[Dict[str, Any]]:
        return self._data.get("scenes", {}).get(scene_id)

    # ---- rules ----

    def get_rules(self) -> List[Dict[str, Any]]:
        return self._data.get("rules", [])

    def set_rule_enabled(self, rule_id: str, enabled: bool):
        for rule in self._data.get("rules", []):
            if rule.get("id") == rule_id:
                rule["enabled"] = enabled
        self.save()


class Config:
    """Facade that combines GlobalConfig and the active ProfileConfig."""

    def __init__(
        self,
        global_config_path: Path = GLOBAL_CONFIG_PATH,
        profiles_dir: Path = PROFILES_DIR,
        snapshots_dir: Path = SNAPSHOTS_DIR,
        profile_override: Optional[str] = None,
    ):
        self._global = GlobalConfig(global_config_path)
        self._profiles_dir = profiles_dir
        self._snapshots_dir = snapshots_dir
        self._profile_name = profile_override or self._global.active_profile
        self._profile = ProfileConfig(self._profile_name, profiles_dir)

    # ---- global ----

    @property
    def active_profile_name(self) -> str:
        return self._profile_name

    def switch_profile(self, name: str):
        self._global.active_profile = name
        self._profile_name = name
        self._profile = ProfileConfig(name, self._profiles_dir)

    def list_profiles(self) -> List[str]:
        if not self._profiles_dir.exists():
            return []
        return [p.stem for p in self._profiles_dir.glob("*.json")]

    def profile_exists(self, name: str) -> bool:
        return (self._profiles_dir / f"{name}.json").exists()

    def create_profile(self, name: str, copy_from: Optional[str] = None):
        """Create a new profile, optionally copying from another."""
        import copy
        dest = ProfileConfig(name, self._profiles_dir)
        if copy_from:
            src = ProfileConfig(copy_from, self._profiles_dir)
            dest._data = copy.deepcopy(src._data)
        dest.save()

    def delete_profile(self, name: str):
        path = self._profiles_dir / f"{name}.json"
        if path.exists():
            path.unlink()

    def get_global_config(self) -> GlobalConfig:
        return self._global

    def get_profile_config(self, name: Optional[str] = None) -> ProfileConfig:
        if name is None or name == self._profile_name:
            return self._profile
        return ProfileConfig(name, self._profiles_dir)

    # ---- profile delegation ----

    def get_app(self, app_id: str) -> Optional[Dict[str, Any]]:
        return self._profile.get_app(app_id)

    def get_apps(self) -> Dict[str, Any]:
        return self._profile.get_apps()

    def add_app(self, app_id: str, app_data: Dict[str, Any]):
        self._profile.add_app(app_id, app_data)

    def remove_app(self, app_id: str):
        self._profile.remove_app(app_id)

    def resolve_app_id(self, name: str) -> Optional[str]:
        return self._profile.resolve_app_id(name)

    def get_group(self, group_id: str) -> Optional[Dict[str, Any]]:
        return self._profile.get_group(group_id)

    def get_groups(self) -> Dict[str, Any]:
        return self._profile.get_groups()

    def add_group(self, group_id: str, group_data: Dict[str, Any]):
        self._profile.add_group(group_id, group_data)

    def remove_group(self, group_id: str):
        self._profile.remove_group(group_id)

    def get_schedules(self) -> List[Dict[str, Any]]:
        return self._profile.get_schedules()

    def add_schedule(self, schedule: Dict[str, Any]):
        self._profile.add_schedule(schedule)

    def remove_schedule(self, schedule_id: str):
        self._profile.remove_schedule(schedule_id)

    def get_autostart(self) -> Dict[str, Any]:
        return self._profile.get_autostart()

    def set_autostart_group(self, group_id: str, enabled: bool):
        self._profile.set_autostart_group(group_id, enabled)

    def get_scenes(self) -> Dict[str, Any]:
        return self._profile.get_scenes()

    def get_scene(self, scene_id: str) -> Optional[Dict[str, Any]]:
        return self._profile.get_scene(scene_id)

    def get_rules(self) -> List[Dict[str, Any]]:
        return self._profile.get_rules()

    def set_rule_enabled(self, rule_id: str, enabled: bool):
        self._profile.set_rule_enabled(rule_id, enabled)

    def profile_to_dict(self) -> Dict[str, Any]:
        return self._profile.to_dict()

    # ---- snapshots ----

    def save_snapshot(self, name: str, app_ids: List[str]):
        import datetime
        self._snapshots_dir.mkdir(parents=True, exist_ok=True)
        data = {
            "saved_at": datetime.datetime.now().isoformat(),
            "profile": self._profile_name,
            "apps": app_ids,
        }
        with open(self._snapshots_dir / f"{name}.json", "w") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.write("\n")

    def load_snapshot(self, name: str) -> Optional[Dict[str, Any]]:
        path = self._snapshots_dir / f"{name}.json"
        if not path.exists():
            return None
        with open(path) as f:
            return json.load(f)

    def list_snapshots(self) -> List[str]:
        if not self._snapshots_dir.exists():
            return []
        return [p.stem for p in sorted(self._snapshots_dir.glob("*.json"))]

    # ---- initialise ----

    def init(self):
        """Create config directory structure and default profile if missing."""
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        self._profiles_dir.mkdir(parents=True, exist_ok=True)
        self._snapshots_dir.mkdir(parents=True, exist_ok=True)
        if not self._global._path.exists():
            self._global.save()
        if not self._profile._path.exists():
            self._profile.save()

    def validate(self) -> List[str]:
        """Return a list of validation error strings (empty = valid)."""
        errors = []
        apps = self._profile.get_apps()
        groups = self._profile.get_groups()
        for group_id, group in groups.items():
            for app_id in group.get("apps", []):
                if app_id not in apps:
                    errors.append(
                        f"Group '{group_id}' references unknown app '{app_id}'"
                    )
            for key in ("launch_order", "quit_order"):
                for app_id in group.get(key, []):
                    if app_id not in apps:
                        errors.append(
                            f"Group '{group_id}' {key} references unknown app '{app_id}'"
                        )
        for scene_id, scene in self._profile.get_scenes().items():
            for gid in scene.get("start_groups", []) + scene.get("stop_groups", []):
                if gid not in groups:
                    errors.append(
                        f"Scene '{scene_id}' references unknown group '{gid}'"
                    )
        for sched in self._profile.get_schedules():
            if sched.get("target_type") == "app" and sched.get("target") not in apps:
                errors.append(
                    f"Schedule '{sched.get('id')}' references unknown app '{sched.get('target')}'"
                )
            if sched.get("target_type") == "group" and sched.get("target") not in groups:
                errors.append(
                    f"Schedule '{sched.get('id')}' references unknown group '{sched.get('target')}'"
                )
        return errors
