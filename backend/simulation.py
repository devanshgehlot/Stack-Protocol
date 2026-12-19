"""Thread-safe multiverse telemetry simulator and intervention registry."""
from __future__ import annotations

import math
import random
import threading
import time
from collections import deque
from typing import Any

import numpy as np
from sklearn.ensemble import IsolationForest

CONFIG: dict[str, Any] = {
    "redline_threshold": 75.0,
    "reset_charges_remaining": 5,
    "loom_radiation_load": 12.0,
    "tick_seconds": 1.5,
}

UNIVERSE_SEEDS = [
    ("EARTH-616", "Sacred Anchor"),
    ("EARTH-838", "Illuminati Earth"),
    ("EARTH-10005", "Mutant Timeline"),
    ("EARTH-120703", "Amazing Spider-Man Timeline"),
    ("EARTH-96283", "Spider-Man Trilogy Timeline"),
]

STATE_LOCK = threading.RLock()
_rng = random.Random()
_universes: dict[str, dict[str, Any]] = {}
_tick = 0
_last_tick = time.monotonic()
_alerts: deque[dict[str, Any]] = deque(maxlen=50)
_logs: deque[dict[str, Any]] = deque(maxlen=100)
_incursions: list[dict[str, Any]] = []
_anomaly_model = IsolationForest(n_estimators=100, contamination=0.06, random_state=42)
_baseline = np.array([
    [_rng.uniform(0, 12), _rng.uniform(0, 1.8), _rng.randint(0, 2), _rng.uniform(0, 5)]
    for _ in range(500)
])
_anomaly_model.fit(_baseline)


def _new_universe(uid: str, name: str, index: int) -> dict[str, Any]:
    return {
        "id": uid, "name": name,
        "branch_variance": round(_rng.uniform(-7, 7), 2),
        "drift_velocity": round(_rng.uniform(-1.2, 1.2), 2),
        "anchor_vitality": round(100 - index * 2, 2),
        "footprints": 0,
        "telemetry_trust": 100.0,
        "status": "NOMINAL",
        "anomaly_score": 0.0,
    }


def _log(message: str, level: str = "INFO", universe_id: str | None = None) -> None:
    entry = {"timestamp": time.time(), "level": level, "message": message}
    if universe_id:
        entry["universe_id"] = universe_id
    _logs.appendleft(entry)
    if level in {"WARNING", "CRITICAL"}:
        _alerts.appendleft(entry)


def _refresh_status(u: dict[str, Any]) -> None:
    if u["footprints"] >= 8 and u["anchor_vitality"] < 45:
        u["status"] = "INCURSION_CRITICAL"
    elif abs(u["branch_variance"]) >= CONFIG["redline_threshold"]:
        u["status"] = "REDLINE_BREACH"
    elif abs(u["branch_variance"]) >= 45 or u["anomaly_score"] >= 0.65:
        u["status"] = "NEXUS_WARNING"
    else:
        u["status"] = "NOMINAL"


def _collision_probability(a: dict[str, Any], b: dict[str, Any]) -> float:
    # Branches are dangerous when both approach the redline, drift toward one
    # another, or have active cross-dimensional bridges. Similar velocity alone
    # must not imply an active Incursion.
    threshold = float(CONFIG["redline_threshold"])
    boundary_pressure = min(1.0, max(abs(a["branch_variance"]), abs(b["branch_variance"])) / threshold)
    relative_drift = b["drift_velocity"] - a["drift_velocity"]
    convergence_pressure = min(1.0, max(0.0, -relative_drift) / 8.0)
    footprint_pressure = min(1.0, (a["footprints"] + b["footprints"]) / 10.0)
    anchor_bridge = min(1.0, (a["footprints"] * b["footprints"]) / 25.0)
    score = 100 * (0.42 * boundary_pressure + 0.30 * convergence_pressure +
                   0.20 * footprint_pressure + 0.08 * anchor_bridge)
    return round(min(100.0, max(0.0, score)), 2)


def _compute_incursions() -> list[dict[str, Any]]:
    anchor = _universes["EARTH-616"]
    results = []
    for uid, other in _universes.items():
        if uid == "EARTH-616":
            continue
        probability = _collision_probability(anchor, other)
        relative_speed = abs(anchor["drift_velocity"] - other["drift_velocity"])
        # Marvel's 8-hour rule is accelerated to a 90-minute demo horizon.
        tti = max(0.0, 5400.0 * (1.0 - probability / 100) / max(0.15, relative_speed + (anchor["footprints"] + other["footprints"]) * 0.12))
        severity = "CRITICAL" if probability >= 70 else "SEVERE" if probability >= 50 else "ELEVATED" if probability >= 35 else "LOW"
        results.append({"pair": ["EARTH-616", uid], "collision_probability": probability,
                        "tti_seconds": round(tti, 1), "severity": severity})
    return sorted(results, key=lambda x: x["collision_probability"], reverse=True)


def _snapshot_locked() -> dict[str, Any]:
    return {
        "tick": _tick,
        "loom_radiation_load": round(CONFIG["loom_radiation_load"], 2),
        "reset_charges_remaining": CONFIG["reset_charges_remaining"],
        "redline_threshold": CONFIG["redline_threshold"],
        "universes": [dict(u) for u in _universes.values()],
        "incursions": [dict(i, pair=list(i["pair"])) for i in _incursions],
        "alerts": list(_alerts),
        "recent_logs": list(_logs)[:20],
    }


def get_state() -> dict[str, Any]:
    with STATE_LOCK:
        if not _universes:
            _initialize_locked()
        return _snapshot_locked()


def _initialize_locked() -> None:
    global _universes, _incursions
    _universes = {uid: _new_universe(uid, name, i) for i, (uid, name) in enumerate(UNIVERSE_SEEDS)}
    _incursions = _compute_incursions()
    _log("STARK PROTOCOL telemetry online. Sacred Anchor: EARTH-616.")


def initialize() -> None:
    with STATE_LOCK:
        if not _universes:
            _initialize_locked()


def tick_once() -> dict[str, Any]:
    global _tick, _last_tick, _incursions
    with STATE_LOCK:
        if not _universes:
            _initialize_locked()
        _tick += 1
        elapsed = max(0.1, time.monotonic() - _last_tick)
        _last_tick = time.monotonic()
        CONFIG["loom_radiation_load"] = max(0.0, CONFIG["loom_radiation_load"] + _rng.uniform(-0.15, 0.25))
        if CONFIG["reset_charges_remaining"] < 5 and _tick % 100 == 0:
            CONFIG["reset_charges_remaining"] += 1
        for u in _universes.values():
            u["drift_velocity"] = round(max(-8.0, min(8.0, u["drift_velocity"] + _rng.uniform(-0.22, 0.22))), 2)
            u["branch_variance"] = round(max(-100.0, min(100.0, u["branch_variance"] + u["drift_velocity"] * elapsed * 0.12 + _rng.uniform(-1.0, 1.0))), 2)
            features = np.array([[abs(u["branch_variance"]), abs(u["drift_velocity"]), u["footprints"], 100 - u["anchor_vitality"]]])
            raw = float(_anomaly_model.decision_function(features)[0])
            u["anomaly_score"] = round(max(0.0, min(1.0, 0.5 - raw / 0.5)), 3)
            _refresh_status(u)
            if u["anomaly_score"] >= 0.7:
                _log(f"IsolationForest flagged early Nexus anomaly ({u['anomaly_score']:.2f}).", "WARNING", u["id"])
            if abs(u["branch_variance"]) >= CONFIG["redline_threshold"]:
                _log(f"Redline breach: {u['id']} at {abs(u['branch_variance']):.1f}% variance.", "CRITICAL", u["id"])
        _incursions = _compute_incursions()
        return _snapshot_locked()


def apply_event(event_type: str, target_universe: str) -> dict[str, Any]:
    global _incursions
    with STATE_LOCK:
        u = _universes.get(target_universe)
        if not u:
            raise KeyError(target_universe)
        if event_type == "nexus_spike":
            direction = _rng.choice([-1, 1])
            u["branch_variance"] = round(max(-100, min(100, u["branch_variance"] + direction * _rng.uniform(18, 38))), 2)
            u["drift_velocity"] = round(u["drift_velocity"] + direction * _rng.uniform(1.5, 4), 2)
            message = f"Nexus spike injected into {target_universe}."
        elif event_type == "dreamwalking":
            u["footprints"] += _rng.randint(3, 6)
            u["telemetry_trust"] = max(0.0, u["telemetry_trust"] - 8)
            message = f"Dreamwalking bridge detected at {target_universe}; footprints increased."
        elif event_type == "incursion_surge":
            u["footprints"] += _rng.randint(5, 9)
            u["branch_variance"] = round(max(-100, min(100, u["branch_variance"] + _rng.choice([-1, 1]) * _rng.uniform(15, 30))), 2)
            CONFIG["loom_radiation_load"] = min(100.0, CONFIG["loom_radiation_load"] + 8)
            message = f"Incursion surge registered against {target_universe}."
        elif event_type == "anchor_decay":
            u["anchor_vitality"] = max(0.0, u["anchor_vitality"] - _rng.uniform(15, 32))
            message = f"Anchor Being decay detected in {target_universe}."
        elif event_type == "sensor_spoof":
            u["telemetry_trust"] = max(0.0, u["telemetry_trust"] - _rng.uniform(30, 55))
            message = f"Possible Kang/Doom telemetry spoof detected for {target_universe}."
        else:
            raise ValueError(event_type)
        u["anomaly_score"] = max(u["anomaly_score"], 0.8)
        _refresh_status(u)
        _log(message, "WARNING", target_universe)
        _incursions = _compute_incursions()
        return {"message": message, "state": _snapshot_locked()}


def inject_stability_penalty() -> str:
    global _incursions
    with STATE_LOCK:
        _incursions = _compute_incursions()
        highest = max(_universes.values(), key=lambda u: _collision_probability(_universes["EARTH-616"], u) if u["id"] != "EARTH-616" else -1)
        highest["branch_variance"] = round(max(-100, min(100, highest["branch_variance"] + _rng.choice([-1, 1]) * 12)), 2)
        _refresh_status(highest)
        message = "Boundary sky-fracture scanner injected a 12-point stability penalty."
        _log(message, "WARNING", highest["id"])
        _incursions = _compute_incursions()
        return highest["id"]


def intervene(protocol: str, target_universe: str) -> dict[str, Any]:
    global _incursions
    with STATE_LOCK:
        u = _universes.get(target_universe)
        if not u:
            raise KeyError(target_universe)
        _incursions = _compute_incursions()
        active_incursion = next((i for i in _incursions if target_universe in i["pair"] and i["collision_probability"] > 50), None)
        if protocol == "reset_charge":
            if active_incursion:
                message = f"Bless your heart, Variant. A Reset Charge cannot prune an active Incursion between {active_incursion['pair'][0]} and {active_incursion['pair'][1]} ({active_incursion['collision_probability']:.1f}% collision risk). Containment is required."
                _log(message, "WARNING", target_universe)
                return {"protocol": protocol, "success": False, "message": message, "state": _snapshot_locked()}
            if CONFIG["reset_charges_remaining"] <= 0:
                return {"protocol": protocol, "success": False, "message": "No Reset Charges remain.", "state": _snapshot_locked()}
            CONFIG["reset_charges_remaining"] -= 1
            u["branch_variance"] = round(u["branch_variance"] * 0.35, 2)
            message = f"Reset Charge applied to Nexus variance in {target_universe}."
        elif protocol == "rethread_loom":
            u["anchor_vitality"] = min(100.0, u["anchor_vitality"] + 35)
            CONFIG["loom_radiation_load"] = max(0.0, CONFIG["loom_radiation_load"] - 20)
            message = f"Loom rethreaded; Anchor Being vitality restored in {target_universe}."
        elif protocol == "incursion_containment":
            u["footprints"] = 0
            # Clear only this target and the Sacred Anchor endpoint of its arc.
            if target_universe != "EARTH-616":
                _universes["EARTH-616"]["footprints"] = 0
            message = f"Containment severed Dreamwalking bridges and canceled collision arcs for {target_universe}."
        elif protocol == "verify_telemetry":
            u["telemetry_trust"] = min(100.0, u["telemetry_trust"] + 55)
            message = f"Independent TVA telemetry verification complete for {target_universe}."
        else:
            raise ValueError(protocol)
        _refresh_status(u)
        _log(message, "INFO", target_universe)
        _incursions = _compute_incursions()
        return {"protocol": protocol, "success": True, "message": message, "state": _snapshot_locked()}


async def simulation_loop() -> None:
    initialize()
    while True:
        await __import__("asyncio").sleep(CONFIG["tick_seconds"])
        tick_once()


ACTION_REGISTRY = {
    "reset_charge": lambda target: intervene("reset_charge", target),
    "rethread_loom": lambda target: intervene("rethread_loom", target),
    "incursion_containment": lambda target: intervene("incursion_containment", target),
    "verify_telemetry": lambda target: intervene("verify_telemetry", target),
}
