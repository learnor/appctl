"""argparse CLI with command alias pre-processing and full command routing."""
import argparse
import json
import sys
from typing import List, Optional

from .config import Config
from .logger import setup as setup_logger, get_logger
from . import remote

log = get_logger()

# Command alias map (short -> full)
CMD_ALIASES = {
    "s": "start",
    "x": "stop",
    "r": "restart",
    "st": "status",
    "ls": "list",
    "c": "config",
    "p": "profile",
    "up": "upgrade",
    "b": "bundle",
    "sc": "scene",
    "snap": "snapshot",
    "f": "focus",
    "o": "open",
    "rl": "rules",
    "as": "autostart",
    "sched": "schedule",
}

# Target type alias map
TARGET_ALIASES = {
    "a": "app",
    "g": "group",
}


def _expand_aliases(argv: List[str]) -> List[str]:
    """Expand command and target-type aliases before argparse sees them."""
    if not argv:
        return argv
    result = list(argv)
    # Skip over leading global flags (e.g. --profile work --host ...) to find the subcommand
    i = 0
    while i < len(result):
        token = result[i]
        if token.startswith("-"):
            # Flags that consume the next token as their value
            if token in ("--profile", "--host") and i + 1 < len(result):
                i += 2
            else:
                i += 1
            continue
        # First non-flag token: expand as subcommand
        result[i] = CMD_ALIASES.get(token, token)
        i += 1
        break

    # Expand target type (app/group) in remaining positional args
    while i < len(result):
        token = result[i]
        if not token.startswith("-") and token in TARGET_ALIASES:
            result[i] = TARGET_ALIASES[token]
        i += 1

    return result


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="appctl",
        description="Batch manage macOS applications",
    )
    p.add_argument("--profile", metavar="NAME", help="Use specified profile")
    p.add_argument("--host", metavar="USER@HOST", help="Run command on remote Mac via SSH")
    p.add_argument("--json", action="store_true", dest="output_json", help="Output as JSON")
    p.add_argument("--verbose", "-v", action="store_true", help="Verbose logging")
    p.add_argument("--dry-run", action="store_true", dest="dry_run", help="Show actions without executing")

    sub = p.add_subparsers(dest="command")

    # ---- start / stop / restart ----
    for cmd in ("start", "stop", "restart"):
        sp = sub.add_parser(cmd)
        sp.add_argument("target_type", choices=["app", "group"], metavar="app|group")
        sp.add_argument("target_id", metavar="ID")
        sp.add_argument("--parallel", action="store_true", default=None)
        if cmd in ("stop", "restart"):
            sp.add_argument("--force", action="store_true")

    # ---- status ----
    sp = sub.add_parser("status")
    sp.add_argument("target_type", nargs="?", choices=["app", "group"], metavar="app|group")
    sp.add_argument("target_id", nargs="?", metavar="ID")

    # ---- list ----
    sp = sub.add_parser("list")
    sp.add_argument("what", nargs="?", choices=["apps", "groups", "scenes", "all"], default="all")

    # ---- open ----
    sp = sub.add_parser("open")
    sp.add_argument("keyword", nargs="?", default="")

    # ---- config ----
    sp = sub.add_parser("config")
    sp.add_argument("subcommand", nargs="?", choices=["init", "show", "validate"])

    # ---- profile ----
    sp = sub.add_parser("profile")
    sp.add_argument("subcommand", choices=["list", "use", "create", "show", "delete"])
    sp.add_argument("name", nargs="?")

    # ---- scene ----
    sp = sub.add_parser("scene")
    sp.add_argument("name_or_list", metavar="NAME|list")

    # ---- snapshot ----
    sp = sub.add_parser("snapshot")
    sp.add_argument("subcommand", choices=["save", "restore", "list"])
    sp.add_argument("name", nargs="?")

    # ---- focus ----
    sp = sub.add_parser("focus")
    sp.add_argument("target_type", nargs="?", choices=["app", "group"], metavar="app|group")
    sp.add_argument("target_id", nargs="?", metavar="ID")
    sp.add_argument("--restore", action="store_true")

    # ---- rules ----
    sp = sub.add_parser("rules")
    sp.add_argument("subcommand", choices=["list", "enable", "disable", "daemon"])
    sp.add_argument("rule_id", nargs="?")
    sp.add_argument("--stop", action="store_true", dest="daemon_stop")
    sp.add_argument("--run", action="store_true", dest="daemon_run", help=argparse.SUPPRESS)

    # ---- schedule ----
    sp = sub.add_parser("schedule")
    sp.add_argument("subcommand", choices=["install", "uninstall", "list", "remove"])
    sp.add_argument("schedule_id", nargs="?")

    # ---- autostart ----
    sp = sub.add_parser("autostart")
    sp.add_argument("subcommand", choices=["enable", "disable", "list", "sync"])
    sp.add_argument("group_id", nargs="?")

    # ---- upgrade ----
    sp = sub.add_parser("upgrade")
    sp.add_argument("target_type", nargs="?", choices=["app", "group"], metavar="app|group")
    sp.add_argument("target_id", nargs="?", metavar="ID")
    sp.add_argument("--no-stop", action="store_true", dest="no_stop")
    sp.add_argument("--no-restart", action="store_true", dest="no_restart")

    # ---- bundle ----
    sp = sub.add_parser("bundle")
    sp.add_argument("subcommand", choices=["export", "install"])
    sp.add_argument("file", nargs="?")
    sp.add_argument("--output", metavar="PATH")

    return p


def _make_components(args):
    """Build config + manager objects from parsed args."""
    from .app_manager import AppManager
    from .group_manager import GroupManager
    from .scene import SceneManager
    from .upgrader import Upgrader

    config = Config(profile_override=args.profile)
    dry_run = args.dry_run

    app_mgr = AppManager(config, dry_run=dry_run)
    grp_mgr = GroupManager(config, app_mgr, dry_run=dry_run)
    scene_mgr = SceneManager(config, app_mgr, grp_mgr, dry_run=dry_run)
    upgrader = Upgrader(
        config, app_mgr, dry_run=dry_run,
        no_stop=getattr(args, "no_stop", False),
        no_restart=getattr(args, "no_restart", False),
    )
    return config, app_mgr, grp_mgr, scene_mgr, upgrader


def _resolve_app(config, name: str) -> str:
    resolved = config.resolve_app_id(name)
    if resolved is None:
        print(f"ERROR: app '{name}' not found (check ID or aliases)", file=sys.stderr)
        sys.exit(1)
    return resolved


def cmd_start(args, config, app_mgr, grp_mgr, **_):
    if args.target_type == "app":
        app_id = _resolve_app(config, args.target_id)
        app_mgr.start(app_id)
    else:
        grp_mgr.start_group(args.target_id, parallel=args.parallel or None)


def cmd_stop(args, config, app_mgr, grp_mgr, **_):
    force = getattr(args, "force", False)
    if args.target_type == "app":
        app_id = _resolve_app(config, args.target_id)
        app_mgr.stop(app_id, force=force)
    else:
        grp_mgr.stop_group(args.target_id, parallel=args.parallel or None, force=force)


def cmd_restart(args, config, app_mgr, grp_mgr, **_):
    force = getattr(args, "force", False)
    if args.target_type == "app":
        app_id = _resolve_app(config, args.target_id)
        app_mgr.restart(app_id, force=force)
    else:
        grp_mgr.restart_group(args.target_id, parallel=args.parallel or None, force=force)


def cmd_status(args, config, app_mgr, grp_mgr, **_):
    output_json = getattr(args, "output_json", False)

    if args.target_type == "app":
        app_id = _resolve_app(config, args.target_id)
        s = app_mgr.status(app_id)
        if output_json:
            print(json.dumps(s, indent=2))
        else:
            icon = "●" if s["running"] else "○"
            print(f"  {icon} {s['id']:<16} {s['name']:<30} {s['status']}")

    elif args.target_type == "group":
        statuses = grp_mgr.status_group(args.target_id)
        if output_json:
            print(json.dumps(statuses, indent=2))
        else:
            for s in statuses:
                icon = "●" if s["running"] else "○"
                print(f"  {icon} {s['id']:<16} {s['name']:<30} {s['status']}")

    else:
        # All apps
        apps = config.get_apps()
        statuses = [app_mgr.status(aid) for aid in apps]
        if output_json:
            print(json.dumps(statuses, indent=2))
        else:
            print(f"  {'ID':<16} {'Name':<30} {'Status'}")
            print(f"  {'-'*16} {'-'*30} {'-'*10}")
            for s in statuses:
                icon = "●" if s["running"] else "○"
                print(f"  {icon} {s['id']:<16} {s['name']:<30} {s['status']}")


def cmd_list(args, config, **_):
    what = getattr(args, "what", "all")
    if what in ("apps", "all"):
        apps = config.get_apps()
        print(f"\nApps ({len(apps)}):")
        for app_id, app in apps.items():
            aliases = ", ".join(app.get("aliases", []))
            alias_str = f"  [{aliases}]" if aliases else ""
            print(f"  {app_id:<16} {app.get('name', '')}{alias_str}")
    if what in ("groups", "all"):
        groups = config.get_groups()
        print(f"\nGroups ({len(groups)}):")
        for grp_id, grp in groups.items():
            parallel = "parallel" if grp.get("parallel") else "sequential"
            print(f"  {grp_id:<16} {grp.get('description', ''):<30} [{', '.join(grp.get('apps', []))}] ({parallel})")
    if what in ("scenes", "all"):
        scenes = config.get_scenes()
        print(f"\nScenes ({len(scenes)}):")
        for scene_id, scene in scenes.items():
            print(f"  {scene_id:<16} start={scene.get('start_groups',[])} stop={scene.get('stop_groups',[])}")


def cmd_open(args, config, app_mgr, **_):
    from .search import interactive_search
    apps = config.get_apps()
    if not apps:
        print("No apps configured. Run 'appctl config' to add apps.")
        return
    app_id = interactive_search(apps, initial_query=args.keyword)
    if app_id:
        app_mgr.start(app_id)


def cmd_config(args, config, **_):
    from .interactive import run_wizard
    subcmd = getattr(args, "subcommand", None)
    if subcmd == "init":
        config.init()
        print("Configuration initialized.")
    elif subcmd == "show":
        print(json.dumps(config.profile_to_dict(), indent=2, ensure_ascii=False))
    elif subcmd == "validate":
        errors = config.validate()
        if errors:
            print("Validation errors:")
            for e in errors:
                print(f"  - {e}")
            sys.exit(1)
        else:
            print("Configuration is valid.")
    else:
        run_wizard(config)


def cmd_profile(args, config, **_):
    subcmd = args.subcommand
    name = getattr(args, "name", None)

    if subcmd == "list":
        profiles = config.list_profiles()
        active = config.active_profile_name
        for p in profiles:
            marker = "*" if p == active else " "
            print(f"  {marker} {p}")
    elif subcmd == "use":
        if not name:
            print("ERROR: profile name required", file=sys.stderr)
            sys.exit(1)
        if not config.profile_exists(name):
            print(f"ERROR: profile '{name}' does not exist", file=sys.stderr)
            sys.exit(1)
        config.switch_profile(name)
        print(f"Switched to profile '{name}'")
    elif subcmd == "create":
        if not name:
            print("ERROR: profile name required", file=sys.stderr)
            sys.exit(1)
        # Copy from current profile if it has content, else create empty
        apps = config.get_apps()
        copy_from = config.active_profile_name if apps else None
        config.create_profile(name, copy_from=copy_from)
        print(f"Profile '{name}' created.")
    elif subcmd == "show":
        target = name or config.active_profile_name
        profile = config.get_profile_config(target)
        print(json.dumps(profile.to_dict(), indent=2, ensure_ascii=False))
    elif subcmd == "delete":
        if not name:
            print("ERROR: profile name required", file=sys.stderr)
            sys.exit(1)
        if name == config.active_profile_name:
            print("ERROR: cannot delete the active profile", file=sys.stderr)
            sys.exit(1)
        config.delete_profile(name)
        print(f"Profile '{name}' deleted.")


def cmd_scene(args, config, scene_mgr, **_):
    target = args.name_or_list
    if target == "list":
        scenes = scene_mgr.list_scenes()
        for sid, scene in scenes.items():
            print(f"  {sid:<16} start={scene.get('start_groups',[])} stop={scene.get('stop_groups',[])}")
    else:
        scene_mgr.switch_scene(target)


def cmd_snapshot(args, config, scene_mgr, **_):
    subcmd = args.subcommand
    name = getattr(args, "name", None)

    if subcmd == "save":
        scene_mgr.snapshot_save(name)
    elif subcmd == "restore":
        if not name:
            snaps = config.list_snapshots()
            if not snaps:
                print("No snapshots found.")
                return
            print("Available snapshots:", ", ".join(snaps))
            name = input("  Restore which snapshot? ").strip()
        scene_mgr.snapshot_restore(name)
    elif subcmd == "list":
        snaps = config.list_snapshots()
        if snaps:
            for s in snaps:
                print(f"  {s}")
        else:
            print("No snapshots found.")


def cmd_focus(args, config, app_mgr, grp_mgr, scene_mgr, **_):
    if args.restore:
        scene_mgr.focus_restore()
        return

    if not args.target_type or not args.target_id:
        print("ERROR: specify 'app <id>' or 'group <id>', or --restore", file=sys.stderr)
        sys.exit(1)

    if args.target_type == "app":
        app_id = _resolve_app(config, args.target_id)
        scene_mgr.focus_app(app_id)
    else:
        scene_mgr.focus_group(args.target_id)


def cmd_rules(args, config, scene_mgr, **_):
    from . import rules, scheduler
    subcmd = args.subcommand

    if subcmd == "list":
        rule_list = config.get_rules()
        if not rule_list:
            print("No rules configured.")
            return
        for rule in rule_list:
            enabled = "enabled" if rule.get("enabled", True) else "disabled"
            print(f"  {rule.get('id','?'):<20} {enabled:<10} {rule.get('description','')}")
    elif subcmd == "enable":
        if not args.rule_id:
            print("ERROR: rule ID required", file=sys.stderr)
            sys.exit(1)
        config.set_rule_enabled(args.rule_id, True)
        print(f"Rule '{args.rule_id}' enabled.")
    elif subcmd == "disable":
        if not args.rule_id:
            print("ERROR: rule ID required", file=sys.stderr)
            sys.exit(1)
        config.set_rule_enabled(args.rule_id, False)
        print(f"Rule '{args.rule_id}' disabled.")
    elif subcmd == "daemon":
        if getattr(args, "daemon_run", False):
            # Actually run the blocking daemon loop (called by launchd)
            rules.run_daemon(config, scene_mgr)
        elif getattr(args, "daemon_stop", False):
            scheduler.uninstall_rules_daemon()
            print("Rules daemon stopped.")
        else:
            scheduler.install_rules_daemon()
            print("Rules daemon installed and started.")


def cmd_schedule(args, config, **_):
    from . import scheduler
    subcmd = args.subcommand

    if subcmd == "install":
        installed = scheduler.install_all_schedules(config)
        print(f"Installed {len(installed)} schedule(s):", ", ".join(installed))
    elif subcmd == "uninstall":
        scheduler.uninstall_all_schedules()
        print("All schedules uninstalled.")
    elif subcmd == "list":
        items = scheduler.list_installed_schedules()
        if items:
            for item in items:
                print(f"  {item}")
        else:
            print("No schedules installed.")
    elif subcmd == "remove":
        sid = getattr(args, "schedule_id", None)
        if not sid:
            print("ERROR: schedule ID required", file=sys.stderr)
            sys.exit(1)
        config.remove_schedule(sid)
        scheduler.uninstall_schedule(sid)
        print(f"Schedule '{sid}' removed.")


def cmd_autostart(args, config, **_):
    from . import scheduler
    subcmd = args.subcommand
    group_id = getattr(args, "group_id", None)

    if subcmd == "enable":
        if not group_id:
            print("ERROR: group ID required", file=sys.stderr)
            sys.exit(1)
        config.set_autostart_group(group_id, True)
        scheduler.install_autostart(group_id)
        print(f"Autostart enabled for group '{group_id}'.")
    elif subcmd == "disable":
        if not group_id:
            print("ERROR: group ID required", file=sys.stderr)
            sys.exit(1)
        config.set_autostart_group(group_id, False)
        scheduler.uninstall_autostart(group_id)
        print(f"Autostart disabled for group '{group_id}'.")
    elif subcmd == "list":
        items = scheduler.list_autostart()
        if items:
            for item in items:
                print(f"  {item}")
        else:
            print("No autostart groups configured.")
    elif subcmd == "sync":
        results = scheduler.sync_autostart(config)
        for gid, ok in results.items():
            status = "ok" if ok else "failed"
            print(f"  {gid}: {status}")


def cmd_upgrade(args, config, app_mgr, **_):
    from .upgrader import Upgrader
    upgrader = Upgrader(
        config, app_mgr,
        dry_run=args.dry_run,
        no_stop=getattr(args, "no_stop", False),
        no_restart=getattr(args, "no_restart", False),
    )
    target_type = getattr(args, "target_type", None)
    target_id = getattr(args, "target_id", None)

    if target_type == "app":
        app_id = _resolve_app(config, target_id)
        upgrader.upgrade_apps([app_id])
    elif target_type == "group":
        upgrader.upgrade_group(target_id)
    else:
        upgrader.upgrade_apps()


def cmd_bundle(args, config, **_):
    from . import bundle
    subcmd = args.subcommand

    if subcmd == "export":
        output = getattr(args, "output", None) or "appctl-bundle.json"
        profile_name = getattr(args, "profile", None)
        bundle.export_bundle(config, output, profile_name=profile_name)
    elif subcmd == "install":
        file_path = getattr(args, "file", None)
        if not file_path:
            print("ERROR: bundle file path required", file=sys.stderr)
            sys.exit(1)
        bundle.import_bundle(config, file_path)


COMMAND_MAP = {
    "start": cmd_start,
    "stop": cmd_stop,
    "restart": cmd_restart,
    "status": cmd_status,
    "list": cmd_list,
    "open": cmd_open,
    "config": cmd_config,
    "profile": cmd_profile,
    "scene": cmd_scene,
    "snapshot": cmd_snapshot,
    "focus": cmd_focus,
    "rules": cmd_rules,
    "schedule": cmd_schedule,
    "autostart": cmd_autostart,
    "upgrade": cmd_upgrade,
    "bundle": cmd_bundle,
}


def main(argv: Optional[List[str]] = None):
    if argv is None:
        argv = sys.argv[1:]

    # Check for --host early (forward to remote before any parsing)
    host = None
    cleaned_argv = []
    i = 0
    while i < len(argv):
        if argv[i] == "--host" and i + 1 < len(argv):
            host = argv[i + 1]
            i += 2
        elif argv[i].startswith("--host="):
            host = argv[i].split("=", 1)[1]
            i += 1
        else:
            cleaned_argv.append(argv[i])
            i += 1

    if host:
        sys.exit(remote.run_remote(host, cleaned_argv))

    expanded = _expand_aliases(cleaned_argv)
    parser = build_parser()
    args = parser.parse_args(expanded)

    # Setup logging
    try:
        config_for_log = Config(profile_override=getattr(args, "profile", None))
        log_file = config_for_log.get_global_config().log_file
        log_level = config_for_log.get_global_config().log_level
    except Exception:
        log_file = ""
        log_level = "INFO"
    setup_logger(log_file=log_file, log_level=log_level, verbose=getattr(args, "verbose", False))

    if not args.command:
        parser.print_help()
        return

    handler = COMMAND_MAP.get(args.command)
    if handler is None:
        print(f"ERROR: unknown command '{args.command}'", file=sys.stderr)
        sys.exit(1)

    # Build components
    try:
        config, app_mgr, grp_mgr, scene_mgr, upgrader = _make_components(args)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)

    try:
        handler(
            args,
            config=config,
            app_mgr=app_mgr,
            grp_mgr=grp_mgr,
            scene_mgr=scene_mgr,
            upgrader=upgrader,
        )
    except KeyError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print("\nInterrupted.")
        sys.exit(130)
