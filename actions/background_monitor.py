# actions/background_monitor.py
"""
Background Monitor Action for Jarvis.

Allows the AI to schedule background polling for system health, crypto prices, or website uptime.
"""

import threading
import time
import requests
import json
from datetime import datetime
from actions.system_manager import get_system_health

_monitors = {}
_monitor_lock = threading.Lock()
_speech_sink = None

def set_monitor_speech_sink(sink_fn):
    global _speech_sink
    _speech_sink = sink_fn

def _monitor_loop():
    while True:
        time.sleep(10)
        with _monitor_lock:
            current_time = time.time()
            due = [(mid, m) for mid, m in _monitors.items() if current_time - m['last_check'] >= m['interval']]
            for _, m in due:
                m['last_check'] = current_time
        for m_id, m in due:
            _run_check(m_id, m)

def _run_check(m_id, m):
    try:
        alert_msg = None
        
        if m['type'] == 'system':
            health = get_system_health()
            field = {"ram":"ram_usage_percent", "cpu":"cpu_usage_percent"}.get(m['target'])
            if field:
                value = health[field]
                crossed = value < m['threshold'] if m['condition'] == 'below' else value > m['threshold']
                if crossed:
                    alert_msg = f"Alert: {m['target']} is {value}%, {m['condition']} {m['threshold']}%."

        elif m['type'] == 'crypto':
            # Target should be a coin id like 'bitcoin'
            url = f"https://api.coingecko.com/api/v3/simple/price?ids={m['target']}&vs_currencies=usd"
            resp = requests.get(url, timeout=5).json()
            if m['target'] in resp:
                price = resp[m['target']]['usd']
                # Condition: "above" or "below"
                if m['condition'] == 'above' and price > m['threshold']:
                    alert_msg = f"Alert: {m['target'].capitalize()} has gone above ${m['threshold']}. Current price is ${price}."
                elif m['condition'] == 'below' and price < m['threshold']:
                    alert_msg = f"Alert: {m['target'].capitalize()} has dropped below ${m['threshold']}. Current price is ${price}."
                    
        elif m['type'] == 'website':
            try:
                resp = requests.get(m['target'], timeout=5)
                if resp.status_code >= 400:
                    alert_msg = f"Alert: Website {m['target']} is returning status code {resp.status_code}."
            except Exception:
                alert_msg = f"Alert: Website {m['target']} appears to be down or unreachable."

        if alert_msg:
            # Alert triggered! Remove monitor and speak.
            sink = _speech_sink
            if sink is not None and sink(alert_msg) is not False:
                with _monitor_lock:
                    if _monitors.get(m_id) is m:
                        _monitors.pop(m_id, None)
            
    except Exception as e:
        print(f"[Monitor] Error checking {m_id}: {e}")

# Start polling only when the user requests a threshold monitor.
_monitor_thread = None

def _ensure_monitor_loop():
    global _monitor_thread
    if _monitor_thread is None or not _monitor_thread.is_alive():
        _monitor_thread = threading.Thread(target=_monitor_loop, daemon=True, name="threshold-monitor")
        _monitor_thread.start()


def add_monitor(monitor_type: str, target: str = None, threshold: float = 0, condition: str = "above", interval_sec: int = 60) -> str:
    if target is None:
        from actions import _topic_monitor
        return _topic_monitor.add_monitor(monitor_type)
    if monitor_type not in {"system", "crypto", "website"}:
        return "Monitor type must be system, crypto or website."
    interval_sec = max(10, int(interval_sec))
    if condition not in {"above", "below"}:
        return "Condition must be above or below."
    _ensure_monitor_loop()
    m_id = f"{monitor_type}_{target}_{time.time_ns()}"
    with _monitor_lock:
        _monitors[m_id] = {
            "type": monitor_type,
            "target": target.lower(),
            "threshold": threshold,
            "condition": condition,
            "interval": interval_sec,
            "last_check": time.time()
        }
    return f"Started monitoring {monitor_type} ({target}) every {interval_sec} seconds."

def get_monitors() -> str:
    with _monitor_lock:
        if not _monitors:
            return "No active background monitors."
        return json.dumps(_monitors, indent=2)

def run(parameters: dict, player=None, session_memory=None) -> str:
    action = parameters.get("action", "add")
    if action == "list":
        return get_monitors()
    
    m_type = parameters.get("type")
    target = parameters.get("target")
    threshold = parameters.get("threshold", 0.0)
    condition = parameters.get("condition", "above")
    interval = parameters.get("interval", 60)
    
    if not m_type or not target:
        return "You must provide a 'type' (system/crypto/website) and a 'target' (ram/cpu/bitcoin/url)."
        
    res = add_monitor(m_type, target, float(threshold), condition, int(interval))
    if player:
        player.write_log(f"SYS: {res}")
    return res

TOOL = {"name": "background_monitor", "description": "Manage background system/price/activity monitors and alerts.", "parameters": {"type": "OBJECT", "properties": {"action": {"type": "STRING"}, "target": {"type": "STRING"}}}, "handler": run}


def list_monitors():
    from actions import _topic_monitor
    topics = _topic_monitor.list_monitors()
    with _monitor_lock:
        return topics + [f"{m['type']}: {m['target']}" for m in _monitors.values()]


def remove_monitor(monitor_id=None, *args, **kwargs):
    with _monitor_lock:
        if monitor_id in _monitors:
            del _monitors[monitor_id]
            return "Threshold monitor removed."
    from actions import _topic_monitor
    return _topic_monitor.remove_monitor(str(monitor_id or ""))


def check_all():
    from actions import _topic_monitor
    return _topic_monitor.check_all()


_threshold_run = run

def run(parameters, player=None, session_memory=None):
    action = parameters.get("action", "list")
    if action == "remove": return remove_monitor(parameters.get("id") or parameters.get("topic") or parameters.get("target"))
    if action == "list": return json.dumps(list_monitors(), ensure_ascii=False)
    if action == "check": return json.dumps(check_all(), ensure_ascii=False)
    if action != "add": return "Use add, remove, list or check."
    if parameters.get("topic"): return add_monitor(parameters["topic"])
    return _threshold_run(parameters, player, session_memory)

TOOL.update(handler=run, parameters={"type":"OBJECT","properties":{
    "action":{"type":"STRING","enum":["add","remove","list","check"]},
    "topic":{"type":"STRING"}, "type":{"type":"STRING","enum":["system","crypto","website"]},
    "target":{"type":"STRING"}, "id":{"type":"STRING"}, "threshold":{"type":"NUMBER"},
    "condition":{"type":"STRING","enum":["above","below"]}, "interval":{"type":"INTEGER"}}})
