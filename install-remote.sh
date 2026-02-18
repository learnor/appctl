#!/usr/bin/env bash
# install-remote.sh — one-liner installer for appctl
# Usage: curl -fsSL https://raw.githubusercontent.com/learnor/appctl/main/install-remote.sh | bash
set -euo pipefail

# Check prerequisites
if ! command -v git >/dev/null 2>&1; then
    echo "❌ Error: git is required but not installed."
    echo "   Install Xcode Command Line Tools: xcode-select --install"
    exit 1
fi

if ! command -v python3 >/dev/null 2>&1; then
    echo "❌ Error: python3 is required but not installed."
    echo "   Install via Homebrew: brew install python3"
    exit 1
fi

TMP_DIR=$(mktemp -d)
trap 'rm -rf "$TMP_DIR"' EXIT

echo "=== appctl one-liner installer ==="
echo "Cloning repository..."
git clone --depth=1 https://github.com/learnor/appctl.git "$TMP_DIR/appctl" 2>&1

echo ""
bash "$TMP_DIR/appctl/install.sh"
