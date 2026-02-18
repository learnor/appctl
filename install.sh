#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ENTRY_SCRIPT="$SCRIPT_DIR/src/appctl.py"

# Guard: when piped via curl, $0 is "bash" and SCRIPT_DIR resolves incorrectly,
# so ENTRY_SCRIPT won't exist. Detect this and point to the correct installer.
if [ ! -f "$ENTRY_SCRIPT" ]; then
    echo "❌ Error: install.sh must be run from the repository root, not via curl pipe."
    echo ""
    echo "   For a one-liner install, use:"
    echo "   curl -fsSL https://raw.githubusercontent.com/learnor/appctl/main/install-remote.sh | bash"
    exit 1
fi

INSTALL_PATH="/usr/local/bin/appctl"
FALLBACK_DIR="$HOME/bin"
FALLBACK_PATH="$FALLBACK_DIR/appctl"
CONFIG_DIR="$HOME/.config/appctl"

echo "=== appctl installer ==="

# Make entry script executable
chmod +x "$ENTRY_SCRIPT"

# Try /usr/local/bin (may need sudo)
installed=false
if [ -d "/usr/local/bin" ] || sudo mkdir -p "/usr/local/bin" 2>/dev/null; then
    if sudo ln -sf "$ENTRY_SCRIPT" "$INSTALL_PATH" 2>/dev/null; then
        echo "Installed: $INSTALL_PATH -> $ENTRY_SCRIPT"
        installed=true
    fi
fi

# Fallback to ~/bin if /usr/local/bin failed
if [ "$installed" = false ]; then
    mkdir -p "$FALLBACK_DIR"
    ln -sf "$ENTRY_SCRIPT" "$FALLBACK_PATH"
    echo "Installed (fallback): $FALLBACK_PATH -> $ENTRY_SCRIPT"
    if [[ ":$PATH:" != *":$FALLBACK_DIR:"* ]]; then
        echo ""
        echo "NOTE: Add the following to your shell profile (~/.zshrc or ~/.bash_profile):"
        echo "  export PATH=\"\$HOME/bin:\$PATH\""
    fi
fi

# Create config directories
mkdir -p "$CONFIG_DIR/profiles" "$CONFIG_DIR/snapshots"

# Initialize default config if missing
if [ ! -f "$CONFIG_DIR/config.json" ]; then
    cat > "$CONFIG_DIR/config.json" <<'JSON'
{
  "active_profile": "default",
  "global": {
    "log_level": "INFO",
    "log_file": "~/.config/appctl/appctl.log"
  }
}
JSON
    echo "Created: $CONFIG_DIR/config.json"
fi

# Initialize default profile if missing
if [ ! -f "$CONFIG_DIR/profiles/default.json" ]; then
    cat > "$CONFIG_DIR/profiles/default.json" <<'JSON'
{
  "version": 1,
  "apps": {},
  "groups": {},
  "schedules": [],
  "autostart": { "enabled_groups": [] },
  "scenes": {},
  "rules": []
}
JSON
    echo "Created: $CONFIG_DIR/profiles/default.json"
fi

echo ""
echo "Installation complete!"
echo "Run 'appctl --help' to get started."
echo "Run 'appctl config init' to set up your configuration."
