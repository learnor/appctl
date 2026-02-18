"""Unified launchd plist management for schedules, autostart, and rules daemon."""
import os
import subprocess
from pathlib import Path
from typing import Dict, Any, List

LAUNCH_AGENTS_DIR = Path.home() / "Library" / "LaunchAgents"
SCHEDULE_LABEL_PREFIX = "io.appctl.schedule"
AUTOSTART_LABEL_PREFIX = "io.appctl.autostart"
RULES_DAEMON_LABEL = "io.appctl.rules.daemon"


def _plist_path(label: str) -> Path:
    return LAUNCH_AGENTS_DIR / f"{label}.plist"


def _write_plist(path: Path, content: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


def _launchctl(action: str, path: Path) -> bool:
    result = subprocess.run(
        ["launchctl", action, str(path)],
        capture_output=True,
    )
    return result.returncode == 0


def _make_calendar_plist(label: str, program_args: List[str], trigger: Dict[str, Any], keep_alive: bool = False) -> str:
    weekdays = trigger.get("weekdays", list(range(0, 8)))
    hour = trigger.get("hour", 9)
    minute = trigger.get("minute", 0)

    weekday_keys = "\n".join(
        f"            <integer>{d}</integer>" for d in weekdays
    )
    args_xml = "\n".join(f"        <string>{a}</string>" for a in program_args)
    keep_alive_str = "<true/>" if keep_alive else "<false/>"

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>{label}</string>
    <key>ProgramArguments</key>
    <array>
{args_xml}
    </array>
    <key>StartCalendarInterval</key>
    <array>
        <dict>
            <key>Weekday</key>
            <array>
{weekday_keys}
            </array>
            <key>Hour</key>
            <integer>{hour}</integer>
            <key>Minute</key>
            <integer>{minute}</integer>
        </dict>
    </array>
    <key>RunAtLoad</key>
    <false/>
    <key>KeepAlive</key>
    {keep_alive_str}
</dict>
</plist>
"""


def _make_run_at_load_plist(label: str, program_args: List[str]) -> str:
    args_xml = "\n".join(f"        <string>{a}</string>" for a in program_args)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>{label}</string>
    <key>ProgramArguments</key>
    <array>
{args_xml}
    </array>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <false/>
</dict>
</plist>
"""


def _make_keep_alive_plist(label: str, program_args: List[str]) -> str:
    args_xml = "\n".join(f"        <string>{a}</string>" for a in program_args)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>{label}</string>
    <key>ProgramArguments</key>
    <array>
{args_xml}
    </array>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
</dict>
</plist>
"""


def _appctl_path() -> str:
    """Try to find the appctl executable path."""
    import shutil
    p = shutil.which("appctl")
    return p or "appctl"


# ---- Schedules ----

def install_schedule(schedule: Dict[str, Any]) -> bool:
    sid = schedule.get("id", "unknown")
    label = f"{SCHEDULE_LABEL_PREFIX}.{sid}"
    action = schedule.get("action", "start")
    target_type = schedule.get("target_type", "group")
    target = schedule.get("target", "")
    trigger = schedule.get("trigger", {})

    program_args = [_appctl_path(), action, target_type, target]
    plist_content = _make_calendar_plist(label, program_args, trigger)
    path = _plist_path(label)
    _write_plist(path, plist_content)
    return _launchctl("load", path)


def uninstall_schedule(schedule_id: str) -> bool:
    label = f"{SCHEDULE_LABEL_PREFIX}.{schedule_id}"
    path = _plist_path(label)
    if path.exists():
        _launchctl("unload", path)
        path.unlink()
        return True
    return False


def install_all_schedules(config) -> List[str]:
    installed = []
    for sched in config.get_schedules():
        if sched.get("enabled", True):
            if install_schedule(sched):
                installed.append(sched.get("id", ""))
    return installed


def uninstall_all_schedules():
    for plist in LAUNCH_AGENTS_DIR.glob(f"{SCHEDULE_LABEL_PREFIX}.*.plist"):
        _launchctl("unload", plist)
        plist.unlink()


def list_installed_schedules() -> List[str]:
    return [
        p.stem
        for p in LAUNCH_AGENTS_DIR.glob(f"{SCHEDULE_LABEL_PREFIX}.*.plist")
        if p.exists()
    ]


# ---- Autostart ----

def install_autostart(group_id: str) -> bool:
    label = f"{AUTOSTART_LABEL_PREFIX}.{group_id}"
    program_args = [_appctl_path(), "start", "group", group_id]
    plist_content = _make_run_at_load_plist(label, program_args)
    path = _plist_path(label)
    _write_plist(path, plist_content)
    return _launchctl("load", path)


def uninstall_autostart(group_id: str) -> bool:
    label = f"{AUTOSTART_LABEL_PREFIX}.{group_id}"
    path = _plist_path(label)
    if path.exists():
        _launchctl("unload", path)
        path.unlink()
        return True
    return False


def sync_autostart(config) -> Dict[str, bool]:
    enabled = set(config.get_autostart().get("enabled_groups", []))
    results = {}
    # Remove groups that are no longer enabled
    for plist in LAUNCH_AGENTS_DIR.glob(f"{AUTOSTART_LABEL_PREFIX}.*.plist"):
        group_id = plist.stem.replace(f"{AUTOSTART_LABEL_PREFIX}.", "", 1)
        if group_id not in enabled:
            _launchctl("unload", plist)
            plist.unlink()
    # Install enabled groups
    for group_id in enabled:
        results[group_id] = install_autostart(group_id)
    return results


def list_autostart() -> List[str]:
    return [
        p.stem.replace(f"{AUTOSTART_LABEL_PREFIX}.", "", 1)
        for p in LAUNCH_AGENTS_DIR.glob(f"{AUTOSTART_LABEL_PREFIX}.*.plist")
    ]


# ---- Rules Daemon ----

def install_rules_daemon() -> bool:
    program_args = [_appctl_path(), "rules", "daemon", "--run"]
    plist_content = _make_keep_alive_plist(RULES_DAEMON_LABEL, program_args)
    path = _plist_path(RULES_DAEMON_LABEL)
    _write_plist(path, plist_content)
    return _launchctl("load", path)


def uninstall_rules_daemon() -> bool:
    path = _plist_path(RULES_DAEMON_LABEL)
    if path.exists():
        _launchctl("unload", path)
        path.unlink()
        return True
    return False


def is_rules_daemon_running() -> bool:
    return _plist_path(RULES_DAEMON_LABEL).exists()
