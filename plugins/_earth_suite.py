"""JARVIS Plugin: Earth Suite — earth_hologram + planet_watch in un solo plugin.

Non riscrive nulla: importa i due plugin originali e smista le azioni.

    planet_watch (globo Qt live, ha la precedenza sulle azioni in comune)
        globe, map, navigate, earthquakes, disasters, route, aurora, quake_watch,
        stop_quake_watch, iss, iss_passes, iss_remind, cancel_reminders, satellites,
        country, hands
    earth_hologram (HUD web)
        street (Street View / prima persona), solar (Sistema Solare), universe (Universo
        N-corpi), daynight, switch_layer (holographic / osm, o quando l'HUD web è già aperto)
    in comune
        start / show -> globe · close / stop -> chiude entrambi · status -> unisce i due stati

Un solo display alla volta occupa il centro dell'HUD: aprendo l'uno si chiude l'altro.
Regola di contesto: se l'HUD web è in modalità STREET e l'utente nomina un luogo, 'navigate'
resta nell'HUD web (si cammina lì) invece di chiudere la vista strada.

INSTALLAZIONE
    Rinomina i due originali in  _earth_hologram.py  e  _planet_watch.py  (il prefisso "_"
    è lo stesso dei moduli di supporto come _planet_view) e metti questo file accanto a loro:
    così JARVIS carica solo "earth_suite" e non registra due volte gli stessi strumenti.
    Il modulo cerca prima i nomi con "_", poi quelli originali.
"""
from __future__ import annotations

import copy
import difflib
import importlib
from typing import Any, Optional

_NAMES = {
    "eh": ("_earth_hologram", "earth_hologram"),
    "pw": ("_planet_watch", "planet_watch"),
}
_mods: dict = {}


def _load(key: str) -> tuple[Any, str]:
    """(modulo, errore). I fallimenti non vengono memorizzati: si riprova alla chiamata dopo."""
    if key in _mods:
        return _mods[key], ""
    errors = []
    for name in _NAMES[key]:
        for pkg in ("plugins.", ""):
            try:
                mod = importlib.import_module(pkg + name)
            except ImportError as exc:
                errors.append(f"{pkg}{name}: {exc}")
                continue
            _mods[key] = mod
            return mod, ""
    return None, "; ".join(errors)[:300]


def _unavailable(label: str, err: str) -> str:
    return f"Sir, the {label} module could not be loaded ({err or 'not found'})."


# ─────────────────────────────────────────────────────────────────────────────
# Azioni
# ─────────────────────────────────────────────────────────────────────────────

PW_ACTIONS = (
    "globe", "map", "navigate", "earthquakes", "disasters", "route", "aurora",
    "quake_watch", "stop_quake_watch", "iss", "iss_passes", "iss_remind",
    "cancel_reminders", "satellites", "country", "hands", "close", "status",
)
EH_ONLY = ("street", "solar", "universe", "daynight")
EXTRA = ("start", "show", "switch_layer", "stop")
ALL_ACTIONS = PW_ACTIONS + EH_ONLY + EXTRA
_ALIASES = {"start": "globe", "show": "globe", "sandbox": "universe"}

# azioni di planet_watch che occupano il centro dell'HUD (le altre non toccano il display)
_PW_DISPLAY = {"globe", "map", "navigate", "earthquakes", "disasters", "route", "aurora",
               "iss", "iss_passes", "satellites", "country", "hands"}


def _web_running() -> bool:
    eh = _mods.get("eh")
    try:
        return bool(eh is not None and eh.is_running())
    except Exception:
        return False


def _web_in_street() -> bool:
    eh = _mods.get("eh")
    try:
        with eh.state_lock:
            return eh.state["view"].get("mode") == "street"
    except Exception:
        return False


def _release_web(player) -> None:
    """Chiude l'HUD web (server + pannello) prima che il globo Qt prenda il centro."""
    eh = _mods.get("eh")
    if eh is None or not _web_running():
        return
    try:
        eh._stop_server()
    except Exception:
        pass
    hide = getattr(player, "hide_earth", None)
    if callable(hide):
        try:
            hide()
        except Exception:
            pass


def _qt_view(player):
    pw = _mods.get("pw")
    if pw is None:
        return None
    try:
        return pw._live_view(player, open_it=False)
    except Exception:
        return None


def _release_qt(player) -> None:
    """Chiude la vista live Qt (senza toccare eventuali video)."""
    pw, lv = _mods.get("pw"), _qt_view(player)
    if pw is None or lv is None:
        return
    try:
        pw._on_live(lv, lambda w: w.close_view())
    except Exception:
        pass


def _current_center(player) -> Optional[tuple]:
    """Dove sta guardando l'utente adesso (vista Qt, ultima vista, poi casa)."""
    pw = _mods.get("pw")
    if pw is None:
        return None
    try:
        lv = _qt_view(player)
        if lv is not None:
            cam = pw._on_live(lv, lambda w: w.camera())
            if cam:
                return float(cam["lat"]), float(cam["lon"])
    except Exception:
        pass
    try:
        st = pw._state.get("now")
        if st:
            return float(st["center"][0]), float(st["center"][1])
        home = pw._home()
        if home:
            return float(home["lat"]), float(home["lon"])
    except Exception:
        pass
    return None


# ─────────────────────────────────────────────────────────────────────────────
# Traduzione dei parametri
# ─────────────────────────────────────────────────────────────────────────────

def _to_pw(p: dict) -> dict:
    q = dict(p)
    if q.get("action") == "route":
        # earth_hologram: location -> destination; planet_watch: from -> to
        q["from"] = q.get("from") or q.get("location") or ""
        q["to"] = q.get("to") or q.get("destination") or q.get("place") or ""
    elif not q.get("place") and q.get("location"):
        q["place"] = q["location"]
    if q.get("show_earthquakes") and q.get("action") in ("globe", "map"):
        shown = q.get("show")
        shown = list(shown) if isinstance(shown, (list, tuple)) else ([shown] if shown else [])
        if "quakes" not in shown:
            shown.append("quakes")
        q["show"] = shown
    layer = str(q.get("layer") or "").lower()
    if layer in ("satellite", "dark") and not q.get("style"):
        q["style"] = layer
    return q


def _to_eh(p: dict, player) -> dict:
    q = dict(p)
    if not q.get("location") and q.get("place"):
        q["location"] = q["place"]
    if q.get("action") == "street" and not q.get("location"):
        center = _current_center(player)          # prima di chiudere la vista Qt
        if center:
            q["location"] = f"{center[0]:.6f}, {center[1]:.6f}"
    if q.get("action") == "route" and not q.get("destination"):
        q["destination"] = q.get("to") or ""
    return q


# ─────────────────────────────────────────────────────────────────────────────
# Smistamento
# ─────────────────────────────────────────────────────────────────────────────

def _run_web(action: str, p: dict, player, session_memory) -> str:
    eh, err = _load("eh")
    if eh is None:
        return _unavailable("web Earth hologram", err)
    _load("pw")                                   # serve per sapere dove sta guardando l'utente
    q = _to_eh(dict(p, action=action), player)
    _release_qt(player)
    return eh.run(q, player, session_memory)


def _run_planet(action: str, p: dict, player, session_memory) -> str:
    pw, err = _load("pw")
    if pw is None:
        return _unavailable("Planet watch", err)
    if action in _PW_DISPLAY:
        _release_web(player)
    return pw.run(_to_pw(dict(p, action=action)), player, session_memory)


def _close_all(p: dict, player, session_memory) -> str:
    parts = []
    web = _web_running()
    if web:
        parts.append(_mods["eh"].run({"action": "stop"}, player, session_memory))
    pw, err = _load("pw")
    if pw is None:
        return "\n".join(parts) or _unavailable("Planet watch", err)
    if _qt_view(player) is not None or not web:
        parts.append(pw.run({"action": "close"}, player, session_memory))
    return "\n".join(parts)


def _status_all(p: dict, player, session_memory) -> str:
    parts = []
    pw, err = _load("pw")
    if pw is not None:
        parts.append(pw.run({"action": "status"}, player, session_memory))
    if _web_running():
        parts.append(_mods["eh"].run({"action": "status"}, player, session_memory))
    return "\n".join(parts) or _unavailable("Planet watch", err)


def run(parameters: dict, player=None, session_memory=None) -> str:
    p = dict(parameters) if isinstance(parameters, dict) else {}
    action = str(p.get("action") or "globe").strip().lower()
    action = _ALIASES.get(action, action)
    if action not in ALL_ACTIONS:
        close = difflib.get_close_matches(action, ALL_ACTIONS, n=1, cutoff=0.6)
        action = close[0] if close else "globe"
    try:
        if action in ("close", "stop"):
            return _close_all(p, player, session_memory)
        if action == "status":
            return _status_all(p, player, session_memory)
        if action in EH_ONLY:
            return _run_web(action, p, player, session_memory)
        if action == "switch_layer":
            layer = str(p.get("layer") or "satellite").lower()
            if _web_running() or layer in ("holographic", "osm"):
                return _run_web("switch_layer", p, player, session_memory)
            style = layer if layer in ("satellite", "dark") else "satellite"
            return _run_planet("navigate", dict(p, style=style), player, session_memory)
        if action == "navigate" and _web_running() and _web_in_street() \
                and (p.get("place") or p.get("location")):
            return _run_web("navigate", p, player, session_memory)
        return _run_planet(action, p, player, session_memory)
    except Exception as exc:
        return f"Sir, the Earth suite encountered an issue: {type(exc).__name__}: {exc}"


# ─────────────────────────────────────────────────────────────────────────────
# Impostazioni e schema (ereditati dai due plugin)
# ─────────────────────────────────────────────────────────────────────────────

_pw0, _ = _load("pw")
if _pw0 is not None and getattr(_pw0, "PLUGIN_SETTINGS", None):
    PLUGIN_SETTINGS = _pw0.PLUGIN_SETTINGS          # le impostazioni (luogo, unità, soglie) restano quelle di Planet watch

_EH_PROPS = {
    "layer": {"type": "STRING", "enum": ["satellite", "holographic", "dark", "osm"],
              "description": "switch_layer / start: web HUD layer. satellite and dark also change the "
                             "map style of the live globe."},
    "theme": {"type": "STRING", "enum": ["blue", "gold"],
              "description": "Colour theme of the web holographic HUD."},
    "location": {"type": "STRING",
                 "description": "Alias of 'place'. street: where to stand (omit for where the user is looking)."},
    "destination": {"type": "STRING", "description": "Alias of 'to' for route."},
    "scenario": {"type": "STRING",
                 "enum": ["universe", "solar", "belt", "earthmoon", "jupiter", "impact", "rogue",
                          "binary", "figure8", "empty"],
                 "description": "universe: starting scenario (universe = Milky Way overview)."},
    "body": {"type": "STRING",
             "description": "solar: the planet, moon or the Sun to fly to (Jupiter, Saturn, Moon, Titan, Sun...)."},
    "enabled": {"type": "BOOLEAN",
                "description": "solar / universe / daynight: true to show (default), false to hide."},
    "show_earthquakes": {"type": "BOOLEAN",
                         "description": "start / globe: also show earthquakes."},
}
_PW_PROPS = copy.deepcopy(((getattr(_pw0, "PLUGIN", None) or {}).get("parameters") or {}).get("properties") or {})
_PROPS = {**_EH_PROPS, **_PW_PROPS}
_PROPS["action"] = {
    "type": "STRING", "enum": list(ALL_ACTIONS),
    "description": "globe (default; also start/show), map, navigate, earthquakes, disasters, route, aurora, "
                   "quake_watch, stop_quake_watch, iss, iss_passes, iss_remind, cancel_reminders, satellites, "
                   "country, hands, street, solar, universe, daynight, switch_layer, close (also stop), status.",
}

PLUGIN = {
    "level": "advanced",
    "label": "Earth suite (globe, street, solar system, universe)",
    "summary": "Earth Suite bridge; live globe available. Web modes require the original Earth hologram module.",
    "setup": [
        "Say: \"Show me the planet\", \"Walk me through the streets of Rome\", \"Show me Saturn\" or \"Open the universe\".",
        "Settings (Planet watch): your location, units and the quake watch. Street View asks once for a Google Maps key.",
    ],
    "name": "earth_suite",
    "description": (
        "Everything about the Earth and space on the HUD, in ANY language. The live 3-D globe/map "
        "(planet_watch) is the default display: 'globe' (also start/show), 'map', 'navigate' (moves the view "
        "already on screen: zoom in/out, move n/ne/e/..., rotate_degrees, spin_seconds, place, radius_km, back, "
        "home, style, show/hide layers), 'earthquakes' (scope near|world), 'disasters', 'route' (from/location "
        "to to/destination: distance, flight time, time difference), 'aurora', 'quake_watch' / "
        "'stop_quake_watch', 'iss' / 'iss_passes' / 'iss_remind' / 'cancel_reminders', 'satellites' (all ~17 000 "
        "in orbit, or one by 'query'), 'country' (light up one with its flag and facts), 'hands' (camera "
        "control). The web HUD (earth_hologram) adds 'street' (first-person walk or Google Street View at a "
        "place), 'solar' (explorable 3-D Solar System, optionally flying to 'body'; enabled=false closes it), "
        "'universe' (Milky Way, stars, nebulae, black holes and galaxies with real N-body physics where the "
        "user can create and edit stars, planets and black holes, optionally from a 'scenario'; enabled=false "
        "closes it), 'daynight' (shade the night side on the web map) and 'switch_layer' (holographic / osm "
        "layers, or satellite / dark). 'close' (also stop) closes whatever is open; 'status' reports both. "
        "Only one display holds the centre of the HUD at a time. Earthquake and disaster reports come after "
        "the fact: never present them as warnings and never predict them. Answer briefly from the facts returned."
    ),
    "brief": "Earth and space on the HUD, steered by voice: live globe or street map (zoom, pan, spin, layers: "
             "quakes, disasters, aircraft, aurora, ISS, satellites, city lights), countries with flag and facts, "
             "weather, routes, ISS passes, quake alerts, hand control, plus first-person Street View, the "
             "explorable Solar System, the Universe sandbox (create stars, planets, black holes) and day/night.",
    "parameters": {
        "type": "OBJECT",
        "properties": _PROPS,
        "required": [],
    },
}
