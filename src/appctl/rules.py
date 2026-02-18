"""Wi-Fi condition rules and daemon polling loop."""
import time
from typing import List, Dict, Any

from . import utils
from .logger import get_logger
from . import scheduler

log = get_logger()

POLL_INTERVAL = 30  # seconds


def get_enabled_rules(config) -> List[Dict[str, Any]]:
    return [r for r in config.get_rules() if r.get("enabled", True)]


def evaluate_rules(config, scene_manager) -> None:
    """Check Wi-Fi SSID once and fire matching rules."""
    rules = get_enabled_rules(config)
    if not rules:
        return

    current_ssid = utils.get_current_wifi_ssid()
    log.debug("Current Wi-Fi SSID: '%s'", current_ssid)

    for rule in rules:
        trigger = rule.get("trigger", {})
        if trigger.get("type") != "wifi":
            continue
        if trigger.get("ssid") != current_ssid:
            continue

        action = rule.get("action", {})
        action_type = action.get("type")
        target = action.get("target", "")

        log.info("Rule '%s' matched (ssid=%s), action=%s target=%s",
                 rule.get("id"), current_ssid, action_type, target)

        if action_type == "scene":
            try:
                scene_manager.switch_scene(target)
            except Exception as exc:
                log.error("Rule '%s' scene switch failed: %s", rule.get("id"), exc)
        elif action_type == "profile":
            # Profile switching in daemon context: just log for now
            log.info("Profile switch to '%s' requested by rule '%s'", target, rule.get("id"))


def run_daemon(config, scene_manager) -> None:
    """Blocking poll loop for the rules daemon."""
    log.info("Rules daemon started (poll every %ds)", POLL_INTERVAL)
    print(f"Rules daemon running (polling every {POLL_INTERVAL}s). Press Ctrl-C to stop.")
    last_ssid = None
    while True:
        try:
            current_ssid = utils.get_current_wifi_ssid()
            if current_ssid != last_ssid:
                log.debug("SSID changed: '%s' -> '%s'", last_ssid, current_ssid)
                last_ssid = current_ssid
                evaluate_rules(config, scene_manager)
            time.sleep(POLL_INTERVAL)
        except KeyboardInterrupt:
            print("\nRules daemon stopped.")
            break
        except Exception as exc:
            log.error("Daemon error: %s", exc)
            time.sleep(POLL_INTERVAL)
