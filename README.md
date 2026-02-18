# appctl

[![CI](https://github.com/learnor/appctl/actions/workflows/ci.yml/badge.svg)](https://github.com/learnor/appctl/actions/workflows/ci.yml)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![macOS only](https://img.shields.io/badge/platform-macOS-lightgrey.svg)](https://www.apple.com/macos/)

Batch manage macOS applications from the command line. Start, stop, and organize your apps into groups — with parallel execution, profiles, scene switching, snapshots, and more.

**Zero runtime dependencies** — pure Python 3 stdlib only.

---

## Features

- **Group management** — start/stop/restart multiple apps as a group
- **Parallel execution** — launch all apps in a group simultaneously
- **Multiple profiles** — switch between work/personal/etc. configurations
- **Scene switching** — one command to stop old apps and start new ones
- **Snapshots** — save and restore running state
- **Focus mode** — keep only one app/group, close everything else
- **Homebrew upgrade** — batch upgrade apps via `brew cask`
- **Bundle export/import** — back up and migrate your app list to a new Mac
- **Wi-Fi rules** — auto-switch profiles when joining a network
- **SSH remote** — control another Mac's apps over SSH
- **Interactive search** — fuzzy search with arrow-key navigation (`appctl open`)
- **App aliases** — short names for frequently used apps (`gc` → Google Chrome)
- **Command aliases** — `appctl s a chrome` = `appctl start app chrome`
- **Progress bars** — real-time feedback during batch operations
- **Scheduled tasks** — launchd-based scheduling and autostart

---

## Installation

### Option 1 — Homebrew tap (recommended, after v0.1.0 release)

```bash
brew tap learnor/appctl
brew install appctl
```

### Option 2 — One-liner (curl)

```bash
curl -fsSL https://raw.githubusercontent.com/learnor/appctl/main/install-remote.sh | bash
```

Requires `git` and `python3` (both available via `xcode-select --install`).

### Option 3 — Clone and install

```bash
git clone https://github.com/learnor/appctl.git
cd appctl
bash install.sh
```

Creates a symlink at `/usr/local/bin/appctl` (or `~/bin/appctl` as fallback).

### Option 4 — pip (for developers)

```bash
pip install git+https://github.com/learnor/appctl.git
# or, after cloning:
pip install -e .
```

---

## Quick Start

```bash
# Initialize config
appctl config init

# Add apps (interactive wizard)
appctl config

# Check status of all configured apps
appctl status                        # or: appctl st

# Start / stop a single app
appctl start app chrome              # or: appctl s a chrome
appctl stop app chrome               # or: appctl x a chrome

# Start / stop a group
appctl start group work              # or: appctl s g work
appctl stop group work               # or: appctl x g work

# Force parallel start
appctl start group work --parallel

# Switch scene (stop old, start new)
appctl scene work

# Save and restore running state
appctl snapshot save morning
appctl snapshot restore morning

# Fuzzy search and launch
appctl open ch
```

---

## Command Reference

| Command | Alias | Description |
|---------|-------|-------------|
| `start app <id>` | `s a <id>` | Start a single app |
| `start group <id\|all>` | `s g <id>` | Start a group (or all groups) |
| `stop app <id>` | `x a <id>` | Stop a single app |
| `stop group <id\|all>` | `x g <id>` | Stop a group |
| `restart app <id>` | `r a <id>` | Restart a single app |
| `restart group <id>` | `r g <id>` | Restart a group |
| `status` | `st` | Show status of all configured apps |
| `status app <id>` | `st a <id>` | Show status of one app |
| `list [apps\|groups\|scenes\|all]` | `ls` | List configured items |
| `open [keyword]` | `o` | Interactive fuzzy search and launch |
| `scene <name>` | `sc <name>` | Switch to a scene |
| `snapshot save [name]` | `snap save` | Save running state |
| `snapshot restore [name]` | `snap restore` | Restore running state |
| `focus app <id>` | `f a <id>` | Keep only this app running |
| `focus --restore` | `f --restore` | Undo focus mode |
| `upgrade` | `up` | Upgrade all apps via Homebrew |
| `upgrade --dry-run` | `up --dry-run` | Check for available updates |
| `bundle export` | `b export` | Export app list to JSON |
| `bundle install <file>` | `b install` | Install from bundle file |
| `profile list` | `p list` | List profiles |
| `profile use <name>` | `p use <name>` | Switch active profile |
| `config show` | `c show` | Print current profile config |
| `config validate` | `c validate` | Validate config file |
| `rules list` | `rl list` | List Wi-Fi trigger rules |
| `rules daemon` | `rl daemon` | Start rules daemon (via launchd) |

**Global flags** (before the subcommand):

```bash
appctl --profile work <command>   # Use a specific profile
appctl --host user@mac <command>  # Run on remote Mac via SSH
appctl --json <command>           # Output as JSON
appctl --dry-run <command>        # Preview without executing
```

### Command aliases

| Full | Short |
|------|-------|
| `start` | `s` |
| `stop` | `x` |
| `restart` | `r` |
| `status` | `st` |
| `list` | `ls` |
| `scene` | `sc` |
| `snapshot` | `snap` |
| `focus` | `f` |
| `open` | `o` |
| `profile` | `p` |
| `config` | `c` |
| `upgrade` | `up` |
| `bundle` | `b` |
| `rules` | `rl` |
| `schedule` | `sched` |
| `autostart` | `as` |
| `app` | `a` |
| `group` | `g` |

---

## Configuration

Config is stored in `~/.config/appctl/`:

```
~/.config/appctl/
├── config.json          # Global settings (active profile)
├── profiles/
│   ├── default.json     # Default profile
│   └── work.json        # Work profile
└── snapshots/           # Saved snapshots
```

### Profile format

```json
{
  "version": 1,
  "apps": {
    "chrome": {
      "name": "Google Chrome",
      "bundle_id": "com.google.Chrome",
      "process_name": "Google Chrome",
      "path": "/Applications/Google Chrome.app",
      "quit_method": "applescript",
      "cask_name": "google-chrome",
      "aliases": ["gc", "browser"],
      "tags": ["browser"]
    },
    "slack": {
      "name": "Slack",
      "bundle_id": "com.tinyspeck.slackmacgap",
      "process_name": "Slack",
      "cask_name": "slack"
    }
  },
  "groups": {
    "work": {
      "description": "Work mode",
      "apps": ["chrome", "slack"],
      "parallel": false,
      "launch_order": ["slack", "chrome"],
      "quit_order": ["chrome", "slack"],
      "launch_delay": 1.0
    }
  },
  "scenes": {
    "work": {
      "start_groups": ["work"],
      "stop_groups": ["personal"]
    }
  },
  "rules": [
    {
      "id": "office-wifi",
      "trigger": { "type": "wifi", "ssid": "OfficeWiFi" },
      "action": { "type": "scene", "target": "work" },
      "enabled": true
    }
  ]
}
```

---

## Development & Testing

```bash
git clone https://github.com/learnor/appctl.git
cd appctl

# Install test dependency (only pytest, no runtime deps)
pip install pytest

# Run all tests
PYTHONPATH=src python -m pytest tests/ -v

# Run with coverage
pip install pytest-cov
PYTHONPATH=src python -m pytest tests/ --cov=src/appctl --cov-report=term-missing
```

Tests run on macOS only (the code uses macOS-specific `termios`/`tty` modules).

---

## License

MIT — see [LICENSE](LICENSE).
