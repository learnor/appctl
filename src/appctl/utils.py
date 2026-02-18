"""macOS command wrappers and progress bar utility."""
import subprocess
import sys
import time


def run(cmd, check=False, capture=True):
    """Run a subprocess command and return the CompletedProcess."""
    return subprocess.run(
        cmd,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.PIPE if capture else None,
        check=check,
    )


def is_app_running(process_name: str) -> bool:
    """Check if a process with the given name is running."""
    result = run(["pgrep", "-x", process_name])
    return result.returncode == 0


def launch_app(path=None, bundle_id=None, name=None, args=None):
    """Launch a macOS application."""
    cmd = ["open"]
    if bundle_id:
        cmd += ["-b", bundle_id]
    elif path:
        cmd += [path]
    elif name:
        cmd += ["-a", name]
    else:
        raise ValueError("Must provide path, bundle_id, or name")
    if args:
        cmd += ["--args"] + args
    result = run(cmd)
    return result.returncode == 0


def quit_app_applescript(app_name: str) -> bool:
    """Quit an app gracefully via AppleScript."""
    script = f'tell application "{app_name}" to quit'
    result = run(["osascript", "-e", script])
    return result.returncode == 0


def kill_app(process_name: str) -> bool:
    """Kill an app via SIGTERM (killall)."""
    result = run(["killall", process_name])
    return result.returncode == 0


def force_kill_app(process_name: str) -> bool:
    """Force-kill an app via SIGKILL (killall -9)."""
    result = run(["killall", "-9", process_name])
    return result.returncode == 0


def get_current_wifi_ssid() -> str:
    """Return the current Wi-Fi SSID, or empty string if not connected."""
    airport = (
        "/System/Library/PrivateFrameworks/Apple80211.framework"
        "/Versions/Current/Resources/airport"
    )
    result = run([airport, "-I"])
    if result.returncode != 0:
        return ""
    for line in result.stdout.decode(errors="replace").splitlines():
        line = line.strip()
        if line.startswith("SSID:"):
            return line.split(":", 1)[1].strip()
    return ""


def search_installed_apps():
    """Return a list of installed .app paths via Spotlight."""
    result = run(
        ["mdfind", "kMDItemContentType == 'com.apple.application-bundle'"]
    )
    if result.returncode != 0:
        return []
    return [p for p in result.stdout.decode(errors="replace").splitlines() if p]


def read_bundle_id(app_path: str) -> str:
    """Read CFBundleIdentifier from an app bundle's Info.plist."""
    plist = f"{app_path}/Contents/Info.plist"
    result = run(["defaults", "read", plist, "CFBundleIdentifier"])
    if result.returncode != 0:
        return ""
    return result.stdout.decode(errors="replace").strip()


# ---------------------------------------------------------------------------
# Progress bar
# ---------------------------------------------------------------------------

class ProgressBar:
    """Simple terminal progress bar (no third-party deps)."""

    def __init__(self, total: int, label: str = "", width: int = 20):
        self.total = max(total, 1)
        self.label = label
        self.width = width
        self.current = 0
        self._current_msg = ""

    def update(self, step_msg: str = ""):
        self.current += 1
        self._current_msg = step_msg
        self._render()

    def _render(self):
        filled = int(self.width * self.current / self.total)
        bar = "█" * filled + "░" * (self.width - filled)
        pct = f"[{self.current}/{self.total}]"
        msg = self._current_msg[:40] if self._current_msg else ""
        line = f"\r{self.label} {pct} {bar}  {msg}"
        sys.stdout.write(line)
        sys.stdout.flush()

    def finish(self):
        self._render()
        sys.stdout.write("\n")
        sys.stdout.flush()
