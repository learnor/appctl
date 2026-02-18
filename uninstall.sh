#!/usr/bin/env bash
set -euo pipefail

INSTALL_PATH="/usr/local/bin/appctl"
FALLBACK_PATH="$HOME/bin/appctl"
LAUNCH_AGENTS="$HOME/Library/LaunchAgents"

echo "=== appctl uninstaller ==="

# Remove symlinks
if [ -L "$INSTALL_PATH" ]; then
    sudo rm -f "$INSTALL_PATH"
    echo "Removed: $INSTALL_PATH"
fi
if [ -L "$FALLBACK_PATH" ]; then
    rm -f "$FALLBACK_PATH"
    echo "Removed: $FALLBACK_PATH"
fi

# Unload and remove all launchd plists
for plist in "$LAUNCH_AGENTS"/io.appctl.*.plist; do
    if [ -f "$plist" ]; then
        launchctl unload "$plist" 2>/dev/null || true
        rm -f "$plist"
        echo "Removed plist: $plist"
    fi
done

echo ""
echo "appctl uninstalled."
echo "Note: config files in ~/.config/appctl/ were NOT removed."
echo "To remove them: rm -rf ~/.config/appctl"
