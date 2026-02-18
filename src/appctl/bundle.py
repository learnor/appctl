"""App list export (bundle) and interactive import."""
import datetime
import json
import sys
import tty
import termios
from pathlib import Path
from typing import Dict, Any, List, Optional, Set

from .upgrader import brew_install
from .logger import get_logger

log = get_logger()

# Fields to include in bundle (metadata only, no runtime config)
_BUNDLE_APP_FIELDS = ("name", "bundle_id", "cask_name", "tags", "description", "aliases")
_BUNDLE_GROUP_FIELDS = ("description", "apps")


def export_bundle(config, output_path: str, profile_name: Optional[str] = None) -> Path:
    """Export apps/groups to a bundle JSON file."""
    if profile_name:
        profile = config.get_profile_config(profile_name)
        apps = profile.get_apps()
        groups = profile.get_groups()
    else:
        apps = config.get_apps()
        groups = config.get_groups()
        profile_name = config.active_profile_name

    bundle_apps = {}
    for app_id, app in apps.items():
        bundle_apps[app_id] = {k: app[k] for k in _BUNDLE_APP_FIELDS if k in app}

    bundle_groups = {}
    for grp_id, grp in groups.items():
        bundle_groups[grp_id] = {k: grp[k] for k in _BUNDLE_GROUP_FIELDS if k in grp}

    bundle = {
        "version": 1,
        "exported_at": datetime.datetime.now().isoformat(),
        "source_profile": profile_name,
        "apps": bundle_apps,
        "groups": bundle_groups,
    }

    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        json.dump(bundle, f, indent=2, ensure_ascii=False)
        f.write("\n")

    print(f"Bundle exported to: {path}")
    print(f"  Apps: {len(bundle_apps)}  Groups: {len(bundle_groups)}")
    return path


def _read_char_raw() -> str:
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        return sys.stdin.read(1)
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


def _interactive_select(bundle: Dict[str, Any]) -> Set[str]:
    """Show interactive checkbox UI. Returns set of selected app IDs."""
    apps = bundle.get("apps", {})
    groups = bundle.get("groups", {})

    # Build ordered list of (group_id, app_id) pairs
    ordered_app_ids: List[str] = []
    seen: Set[str] = set()

    for grp_id, grp in groups.items():
        for app_id in grp.get("apps", []):
            if app_id in apps and app_id not in seen:
                ordered_app_ids.append(app_id)
                seen.add(app_id)

    # Apps not in any group
    for app_id in apps:
        if app_id not in seen:
            ordered_app_ids.append(app_id)

    if not ordered_app_ids:
        return set()

    selected: Set[str] = set(ordered_app_ids)  # default: all selected
    cursor = 0

    def render():
        print("\033[2J\033[H", end="")  # clear screen
        exported_at = bundle.get("exported_at", "")[:10]
        source = bundle.get("source_profile", "")
        print(f"=== 从 bundle 安装应用 ===")
        print(f"导出时间: {exported_at}  来源: {source} profile\n")

        current_group = None
        for app_id in ordered_app_ids:
            # Show group header
            for grp_id, grp in groups.items():
                if app_id in grp.get("apps", []) and grp_id != current_group:
                    current_group = grp_id
                    desc = grp.get("description", grp_id)
                    print(f"[分组: {grp_id} - {desc}]")

            app = apps[app_id]
            name = app.get("name", app_id)
            cask = app.get("cask_name", "")
            cask_str = f"(brew: {cask})" if cask else "(no cask)"
            check = "x" if app_id in selected else " "
            arrow = ">" if ordered_app_ids.index(app_id) == cursor else " "
            print(f"  {arrow}[{check}] {app_id:<16} {name:<24} {cask_str}")

        print("\n操作: 空格=切换选中  a=全选  n=全不选  ↑↓=移动  回车=确认安装  q=退出")

    def move_cursor(delta: int):
        nonlocal cursor
        cursor = max(0, min(len(ordered_app_ids) - 1, cursor + delta))

    while True:
        render()
        ch = _read_char_raw()

        if ch == " ":
            app_id = ordered_app_ids[cursor]
            if app_id in selected:
                selected.discard(app_id)
            else:
                selected.add(app_id)
        elif ch == "a":
            selected = set(ordered_app_ids)
        elif ch == "n":
            selected = set()
        elif ch in ("q", "\x03"):
            print("\033[2J\033[H", end="")
            return set()
        elif ch in ("\r", "\n"):
            print("\033[2J\033[H", end="")
            return selected
        elif ch == "\x1b":
            ch2 = sys.stdin.read(1)
            if ch2 == "[":
                ch3 = sys.stdin.read(1)
                if ch3 == "A":
                    move_cursor(-1)
                elif ch3 == "B":
                    move_cursor(1)


def import_bundle(config, bundle_path: str, non_interactive: bool = False) -> Dict[str, int]:
    """Import apps from a bundle file, interactively selecting which to install."""
    path = Path(bundle_path)
    if not path.exists():
        print(f"ERROR: Bundle file not found: {path}")
        return {}

    with open(path) as f:
        bundle = json.load(f)

    if non_interactive or not sys.stdout.isatty():
        # Select all by default
        selected = set(bundle.get("apps", {}).keys())
    else:
        selected = _interactive_select(bundle)

    if not selected:
        print("No apps selected. Aborted.")
        return {"installed": 0, "failed": 0, "skipped": 0}

    print(f"\nInstalling {len(selected)} apps...\n")
    stats = {"installed": 0, "failed": 0, "skipped": 0}

    bundle_apps = bundle.get("apps", {})
    for app_id in selected:
        app = bundle_apps.get(app_id, {})
        cask_name = app.get("cask_name")
        name = app.get("name", app_id)

        if cask_name:
            ok = brew_install(cask_name)
            if ok:
                stats["installed"] += 1
                # Write to config
                config.add_app(app_id, {
                    "name": name,
                    "bundle_id": app.get("bundle_id", ""),
                    "process_name": name,
                    "path": "",
                    "quit_method": "applescript",
                    "cask_name": cask_name,
                    "launch_args": [],
                    "aliases": app.get("aliases", []),
                    "tags": app.get("tags", []),
                    "description": app.get("description", ""),
                })
            else:
                stats["failed"] += 1
        else:
            print(f"  SKIP {name}: no cask_name configured")
            stats["skipped"] += 1
            # Still add to config even without cask
            config.add_app(app_id, {
                "name": name,
                "bundle_id": app.get("bundle_id", ""),
                "process_name": name,
                "path": "",
                "quit_method": "applescript",
                "cask_name": "",
                "launch_args": [],
                "aliases": app.get("aliases", []),
                "tags": app.get("tags", []),
                "description": app.get("description", ""),
            })

    # Import groups (only for selected apps)
    for grp_id, grp in bundle.get("groups", {}).items():
        grp_apps = [aid for aid in grp.get("apps", []) if aid in selected]
        if grp_apps:
            config.add_group(grp_id, {
                "description": grp.get("description", ""),
                "apps": grp_apps,
            })

    print(f"\n安装完成: {stats['installed']} 成功 / {stats['failed']} 失败 / {stats['skipped']} 跳过（无 cask）")
    print("配置已写入当前 profile。")
    return stats
