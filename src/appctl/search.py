"""Interactive fuzzy search with arrow-key navigation (pure stdlib, termios)."""
import sys
import os
import tty
import termios
from typing import List, Dict, Any, Optional, Tuple


def _fuzzy_match(query: str, text: str) -> bool:
    """Simple subsequence-based fuzzy match (case-insensitive)."""
    if not query:
        return True
    query = query.lower()
    text = text.lower()
    it = iter(text)
    return all(c in it for c in query)


def _filter_apps(apps: Dict[str, Any], query: str) -> List[Tuple[str, str]]:
    """Return list of (app_id, display_name) matching query."""
    results = []
    for app_id, app in apps.items():
        name = app.get("name", app_id)
        search_text = f"{app_id} {name} {' '.join(app.get('aliases', []))}"
        if _fuzzy_match(query, search_text):
            results.append((app_id, name))
    return results


def _read_char() -> str:
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        ch = sys.stdin.read(1)
        if ch == "\x1b":
            ch2 = sys.stdin.read(1)
            if ch2 == "[":
                ch3 = sys.stdin.read(1)
                return f"\x1b[{ch3}"
        return ch
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


def _clear_lines(n: int):
    for _ in range(n):
        sys.stdout.write("\x1b[A\x1b[2K")


def interactive_search(apps: Dict[str, Any], initial_query: str = "") -> Optional[str]:
    """
    Show interactive search UI. Returns selected app_id or None if cancelled.

    Controls:
      - Type to filter
      - Up/Down arrows to move selection
      - Enter to confirm
      - Backspace to delete
      - q or Ctrl-C to quit
    """
    if not sys.stdout.isatty():
        return None

    query = initial_query
    selected_idx = 0
    matches = _filter_apps(apps, query)

    def render():
        lines = []
        lines.append(f"> {query}_")
        if matches:
            for i, (app_id, name) in enumerate(matches):
                marker = "✓" if i == selected_idx else " "
                lines.append(f"  {marker} {app_id:<16} {name}")
        else:
            lines.append("  (no matches)")
        lines.append("")
        lines.append("↑↓ navigate  Enter launch  Backspace delete  q quit")
        for line in lines:
            sys.stdout.write(line + "\n")
        sys.stdout.flush()
        return len(lines)

    prev_lines = 0
    try:
        while True:
            if prev_lines:
                _clear_lines(prev_lines)
            prev_lines = render()

            ch = _read_char()

            if ch in ("\x03", "q"):  # Ctrl-C or q
                _clear_lines(prev_lines)
                return None
            elif ch in ("\r", "\n"):  # Enter
                _clear_lines(prev_lines)
                if matches:
                    return matches[selected_idx][0]
                return None
            elif ch == "\x7f":  # Backspace
                query = query[:-1]
            elif ch == "\x1b[A":  # Up arrow
                selected_idx = max(0, selected_idx - 1)
            elif ch == "\x1b[B":  # Down arrow
                selected_idx = min(len(matches) - 1, selected_idx + 1) if matches else 0
            elif ch.isprintable():
                query += ch

            matches = _filter_apps(apps, query)
            selected_idx = min(selected_idx, max(0, len(matches) - 1))

    except Exception:
        # Restore terminal on any error
        try:
            _clear_lines(prev_lines)
        except Exception:
            pass
        return None


def filter_apps(apps: Dict[str, Any], query: str) -> List[Tuple[str, str]]:
    """Public helper for non-interactive filtering (used in tests)."""
    return _filter_apps(apps, query)
