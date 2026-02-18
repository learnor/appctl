"""Interactive configuration wizard for adding/managing apps and groups."""
import sys
from typing import Optional, Dict, Any

from . import utils
from .search import interactive_search
from .logger import get_logger

log = get_logger()


def _prompt(msg: str, default: str = "") -> str:
    if default:
        val = input(f"  {msg} [{default}]: ").strip()
        return val if val else default
    val = input(f"  {msg}: ").strip()
    return val


def _yn(msg: str, default: bool = True) -> bool:
    suffix = "[Y/n]" if default else "[y/N]"
    raw = input(f"  {msg} {suffix}: ").strip().lower()
    if not raw:
        return default
    return raw.startswith("y")


def wizard_add_app(config) -> Optional[str]:
    """Interactive wizard to add a single app to the profile."""
    print("\n=== Add Application ===")
    app_id = _prompt("App ID (short key, e.g. 'chrome')")
    if not app_id:
        print("  Cancelled.")
        return None
    if config.get_app(app_id):
        print(f"  App '{app_id}' already exists.")
        return None

    name = _prompt("App name (e.g. 'Google Chrome')")
    bundle_id = _prompt("Bundle ID (e.g. 'com.google.Chrome')", default="")
    process_name = _prompt("Process name for pgrep (default = app name)", default=name)
    path = _prompt("App path (e.g. '/Applications/Google Chrome.app')", default="")
    cask_name = _prompt("Homebrew cask name (leave blank if none)", default="")
    aliases_raw = _prompt("Aliases (comma-separated, e.g. 'gc,browser')", default="")
    aliases = [a.strip() for a in aliases_raw.split(",") if a.strip()]
    tags_raw = _prompt("Tags (comma-separated)", default="")
    tags = [t.strip() for t in tags_raw.split(",") if t.strip()]
    description = _prompt("Description", default="")

    app_data: Dict[str, Any] = {
        "name": name,
        "bundle_id": bundle_id,
        "process_name": process_name,
        "path": path,
        "quit_method": "applescript",
        "cask_name": cask_name,
        "launch_args": [],
        "aliases": aliases,
        "tags": tags,
        "description": description,
    }
    config.add_app(app_id, app_data)
    print(f"  App '{app_id}' added.")
    log.info("Added app '%s'", app_id)
    return app_id


def wizard_add_group(config) -> Optional[str]:
    """Interactive wizard to add a group."""
    print("\n=== Add Group ===")
    all_apps = config.get_apps()
    if not all_apps:
        print("  No apps configured yet. Add apps first.")
        return None

    group_id = _prompt("Group ID (e.g. 'work')")
    if not group_id:
        print("  Cancelled.")
        return None
    if config.get_group(group_id):
        print(f"  Group '{group_id}' already exists.")
        return None

    description = _prompt("Description", default="")
    print("  Available apps:", ", ".join(all_apps.keys()))
    apps_raw = _prompt("Apps in group (comma-separated app IDs)")
    apps = [a.strip() for a in apps_raw.split(",") if a.strip() and a.strip() in all_apps]

    parallel = _yn("Run in parallel?", default=False)
    delay = 0.0
    if not parallel:
        delay_str = _prompt("Delay between app launches (seconds)", default="1.0")
        try:
            delay = float(delay_str)
        except ValueError:
            delay = 1.0

    group_data: Dict[str, Any] = {
        "description": description,
        "apps": apps,
        "parallel": parallel,
        "launch_order": apps[:],
        "quit_order": list(reversed(apps)),
        "launch_delay": delay,
    }
    config.add_group(group_id, group_data)
    print(f"  Group '{group_id}' added with {len(apps)} apps.")
    log.info("Added group '%s'", group_id)
    return group_id


def run_wizard(config):
    """Main interactive configuration wizard."""
    print("\n=== appctl Configuration Wizard ===")
    while True:
        print("\nOptions:")
        print("  1) Add app")
        print("  2) Add group")
        print("  3) List apps")
        print("  4) List groups")
        print("  5) Remove app")
        print("  6) Remove group")
        print("  q) Quit")
        choice = input("\nChoice: ").strip().lower()

        if choice == "1":
            wizard_add_app(config)
        elif choice == "2":
            wizard_add_group(config)
        elif choice == "3":
            apps = config.get_apps()
            if apps:
                for app_id, app in apps.items():
                    print(f"  {app_id:<16} {app.get('name', '')}")
            else:
                print("  No apps configured.")
        elif choice == "4":
            groups = config.get_groups()
            if groups:
                for grp_id, grp in groups.items():
                    print(f"  {grp_id:<16} {grp.get('description', '')} [{', '.join(grp.get('apps', []))}]")
            else:
                print("  No groups configured.")
        elif choice == "5":
            apps = config.get_apps()
            if not apps:
                print("  No apps to remove.")
                continue
            app_id = _prompt("App ID to remove")
            if app_id in apps:
                if _yn(f"Remove '{app_id}'?", default=False):
                    config.remove_app(app_id)
                    print(f"  Removed '{app_id}'.")
            else:
                print(f"  App '{app_id}' not found.")
        elif choice == "6":
            groups = config.get_groups()
            if not groups:
                print("  No groups to remove.")
                continue
            grp_id = _prompt("Group ID to remove")
            if grp_id in groups:
                if _yn(f"Remove group '{grp_id}'?", default=False):
                    config.remove_group(grp_id)
                    print(f"  Removed group '{grp_id}'.")
            else:
                print(f"  Group '{grp_id}' not found.")
        elif choice in ("q", "quit", "exit"):
            break
        else:
            print("  Invalid choice.")
