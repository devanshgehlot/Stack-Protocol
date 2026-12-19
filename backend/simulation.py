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
    "stability_field_load": 12.0,
    "tick_seconds": 1.5,
}
_mode = "normal"
_preserved_archives = 0
_destroyed_universes: set[str] = set()

UNIVERSE_SEEDS = [
    ("EARTH-616", "Prime Reference Reality"),
    ("EARTH-838", "Illuminati Earth"),
    ("EARTH-10005", "Mutant Universe"),
    ("EARTH-120703", "Amazing Spider-Man Universe"),
    ("EARTH-96283", "Spider-Man Trilogy Universe"),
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
    anchor = _universes.get("EARTH-616")
    if not anchor or "EARTH-616" in _destroyed_universes:
        return []
    results = []
    for uid, other in _universes.items():
        if uid == "EARTH-616" or uid in _destroyed_universes:
            continue
        probability = _collision_probability(anchor, other)
        relative_speed = abs(anchor["drift_velocity"] - other["drift_velocity"])
        # Prototype countdown horizon, scaled to a short demo window.
        tti = max(0.0, 5400.0 * (1.0 - probability / 100) / max(0.15, relative_speed + (anchor["footprints"] + other["footprints"]) * 0.12))
        severity = "CRITICAL" if probability >= 70 else "SEVERE" if probability >= 50 else "ELEVATED" if probability >= 35 else "LOW"
        results.append({"pair": ["EARTH-616", uid], "collision_probability": probability,
                        "tti_seconds": round(tti, 1), "severity": severity})
    return sorted(results, key=lambda x: x["collision_probability"], reverse=True)


def _snapshot_locked() -> dict[str, Any]:
    return {
        "mode": _mode,
        "preserved_archives": _preserved_archives,
        "tick": _tick,
        "stability_field_load": round(CONFIG["stability_field_load"], 2),
        "redline_threshold": CONFIG["redline_threshold"],
        "universes": [dict(u) for u in _universes.values()],
        "destroyed_universes": sorted(_destroyed_universes),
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
    global _universes, _incursions, _preserved_archives, _tick
    _universes = {uid: _new_universe(uid, name, i) for i, (uid, name) in enumerate(UNIVERSE_SEEDS)}
    for u in _universes.values():
        u.update(branch_variance=0.0, drift_velocity=0.0, anchor_vitality=100.0,
                 footprints=0, telemetry_trust=100.0, status="NOMINAL", anomaly_score=0.0)
    CONFIG["stability_field_load"] = 0.0
    _preserved_archives = 0
    _tick = 0
    _alerts.clear()
    _logs.clear()
    _incursions = []
    _destroyed_universes.clear()
    _log("STARK PROTOCOL online. All monitored realities stable.")


def set_mode(mode: str) -> dict[str, Any]:
    global _mode, _incursions
    if mode not in {"normal", "demo", "live"}:
        raise ValueError("mode must be normal, demo, or live")
    with STATE_LOCK:
        if mode == _mode:
            return _snapshot_locked()
        if not _universes:
            _initialize_locked()
        _mode = mode
        if mode == "live":
            _incursions = [arc for arc in _compute_incursions() if arc["collision_probability"] >= 20]
        _log(f"{mode.capitalize()} monitoring enabled.")
        return _snapshot_locked()


def reset_demo() -> dict[str, Any]:
    global _mode, _tick, _last_tick
    with STATE_LOCK:
        _mode = "normal"
        _tick = 0
        _last_tick = time.monotonic()
        _initialize_locked()
        return _snapshot_locked()


def complete_collision(universe_a: str, universe_b: str) -> dict[str, Any]:
    global _incursions
    with STATE_LOCK:
        if _mode != "demo":
            raise ValueError("Collision finale is only available during Demo mode")
        if universe_a not in _universes or universe_b not in _universes or universe_a == universe_b:
            raise KeyError("Unknown universe pair")
        _incursions = [arc for arc in _incursions if set(arc["pair"]) != {universe_a, universe_b}]
        _incursions.append({"pair": [universe_a, universe_b], "collision_probability": 100.0,
                            "tti_seconds": 0.0, "severity": "COLLISION"})
        for uid in (universe_a, universe_b):
            _destroyed_universes.add(uid)
            universe = _universes[uid]
            universe.update(status="DESTROYED", anchor_vitality=0.0, telemetry_trust=0.0,
                            anomaly_score=1.0, branch_variance=100.0, footprints=0)
        _log(f"Point of no return. Collision impact modeled between {universe_a} and {universe_b}.",
             "CRITICAL", universe_a)
        return _snapshot_locked()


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
        if _mode == "normal":
            CONFIG["stability_field_load"] = min(2.0, max(0.0, CONFIG["stability_field_load"] + _rng.uniform(-0.08, 0.08)))
        elif _mode == "demo":
            CONFIG["stability_field_load"] = min(100.0, max(0.0, CONFIG["stability_field_load"] + _rng.uniform(-0.35, 0.45)))
        else:
            CONFIG["stability_field_load"] = max(0.0, CONFIG["stability_field_load"] + _rng.uniform(-0.15, 0.25))
        for u in _universes.values():
            if u["id"] in _destroyed_universes:
                continue
            if _mode == "normal":
                phase = _tick * 0.35 + len(u["id"])
                u["drift_velocity"] = round(0.45 * math.sin(phase), 2)
                u["branch_variance"] = round(1.2 * math.sin(phase * 0.7), 2)
                u["anchor_vitality"] = round(99.7 + 0.2 * math.cos(phase * 0.4), 2)
                u["telemetry_trust"] = round(98.5 + 0.8 * math.sin(phase * 0.5), 2)
                u["anomaly_score"] = round(0.04 + 0.02 * abs(math.sin(phase)), 3)
                _refresh_status(u)
                continue
            if _mode == "demo":
                u["drift_velocity"] = round(max(-8.0, min(8.0, u["drift_velocity"] + _rng.uniform(-0.16, 0.16))), 2)
                u["branch_variance"] = round(max(-100.0, min(100.0, u["branch_variance"] + u["drift_velocity"] * elapsed * 0.06 + _rng.uniform(-0.9, 0.9))), 2)
                u["anchor_vitality"] = round(max(0.0, min(100.0, u["anchor_vitality"] + _rng.uniform(-0.12, 0.12))), 2)
                u["telemetry_trust"] = round(max(0.0, min(100.0, u["telemetry_trust"] + _rng.uniform(-0.25, 0.25))), 2)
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
        if _mode == "live":
            _incursions = _compute_incursions()
            _incursions = [arc for arc in _incursions if arc["collision_probability"] >= 20]
        return _snapshot_locked()


def apply_event(event_type: str, target_universe: str, counterpart_universe: str | None = None) -> dict[str, Any]:
    global _incursions
    with STATE_LOCK:
        u = _universes.get(target_universe)
        if not u or target_universe in _destroyed_universes:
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
            CONFIG["stability_field_load"] = min(100.0, CONFIG["stability_field_load"] + 8)
            message = f"Incursion surge registered against {target_universe}."
        elif event_type == "anchor_decay":
            u["anchor_vitality"] = max(0.0, u["anchor_vitality"] - _rng.uniform(15, 32))
            message = f"Anchor Being decay detected in {target_universe}."
        elif event_type == "sensor_spoof":
            u["telemetry_trust"] = max(0.0, u["telemetry_trust"] - _rng.uniform(30, 55))
            message = f"Possible telemetry spoof detected for {target_universe}."
        else:
            raise ValueError(event_type)
        if event_type in {"dreamwalking", "incursion_surge"}:
            counterpart = _universes.get(counterpart_universe or "")
            if counterpart and counterpart["id"] not in _destroyed_universes:
                counterpart["footprints"] += _rng.randint(1, 3)
                counterpart["telemetry_trust"] = max(0.0, counterpart["telemetry_trust"] - 2)
                counterpart["anomaly_score"] = max(counterpart["anomaly_score"], 0.45)
                _refresh_status(counterpart)
        u["anomaly_score"] = max(u["anomaly_score"], 0.8)
        _refresh_status(u)
        _log(message, "WARNING", target_universe)
        _incursions = _compute_incursions()
        if _mode == "demo":
            _incursions = []
            if event_type in {"dreamwalking", "incursion_surge"}:
                other = counterpart_universe or ("EARTH-838" if target_universe == "EARTH-616" else "EARTH-616")
                pair = next((arc for arc in _compute_incursions() if set(arc["pair"]) == {target_universe, other}), None)
                if pair:
                    pair["collision_probability"] = 68.0
                    pair["tti_seconds"] = 90.0
                    pair["severity"] = "SEVERE"
                    _incursions = [pair]
        return {"message": message, "state": _snapshot_locked()}


def intervene(protocol: str, target_universe: str, counterpart_universe: str | None = None) -> dict[str, Any]:
    global _incursions
    with STATE_LOCK:
        u = _universes.get(target_universe)
        if not u or target_universe in _destroyed_universes:
            raise KeyError(target_universe)
        if _mode != "demo":
            _incursions = [arc for arc in _compute_incursions() if arc["collision_probability"] >= 20]
        if protocol == "reinforce_boundary":
            u["anchor_vitality"] = min(100.0, u["anchor_vitality"] + 35)
            u["branch_variance"] = round(u["branch_variance"] * 0.35, 2)
            u["drift_velocity"] = round(u["drift_velocity"] * 0.25, 2)
            CONFIG["stability_field_load"] = max(0.0, CONFIG["stability_field_load"] - 20)
            message = f"Local stability field reinforced in {target_universe}; anchor vitality restored and boundary drift reduced."
        elif protocol == "incursion_containment":
            pair = ([target_universe, counterpart_universe] if counterpart_universe else
                    next((arc["pair"] for arc in _incursions if target_universe in arc["pair"]), ["EARTH-616", target_universe]))
            for uid in pair:
                endpoint = _universes.get(uid)
                if endpoint:
                    endpoint["footprints"] = 0
                    endpoint["branch_variance"] = round(endpoint["branch_variance"] * 0.2, 2)
                    endpoint["drift_velocity"] = round(endpoint["drift_velocity"] * 0.2, 2)
            message = f"Containment isolated {pair[0]} and {pair[1]}; simulated bridge activity reduced."
        elif protocol == "preserve_archive":
            global _preserved_archives
            _preserved_archives += 1
            message = f"One archive capsule protected from the modeled collision in {target_universe}. The affected realities remain on a collision course."
        else:
            raise ValueError(protocol)
        _refresh_status(u)
        _log(message, "INFO", target_universe)
        if _mode == "demo":
            if protocol == "incursion_containment" and len(pair) == 2:
                _incursions = [{"pair": list(pair), "collision_probability": 8.0,
                                "tti_seconds": 90.0, "severity": "LOW"}]
        else:
            _incursions = [arc for arc in _compute_incursions() if arc["collision_probability"] >= 20]
        return {"protocol": protocol, "success": True, "message": message, "state": _snapshot_locked()}


async def simulation_loop() -> None:
    initialize()
    while True:
        await __import__("asyncio").sleep(CONFIG["tick_seconds"])
        tick_once()


ACTION_REGISTRY = {
    "reinforce_boundary": lambda target: intervene("reinforce_boundary", target),
    "incursion_containment": lambda target: intervene("incursion_containment", target),
    "preserve_archive": lambda target: intervene("preserve_archive", target),
}


# Repeatable Doom Protocol exercises. These are deliberately separate from the
# live universe state: corrupted sensor data must not create real demo incursions.
DOOM_SAMPLES: dict[str, dict[str, Any]] = {
    "false_alarm": {
        "id": "false_alarm",
        "title": "A stable reality looks unstable",
        "description": "Two low-quality feeds report a severe branch deviation while a trusted observatory remains nominal.",
        "universe_id": "EARTH-838",
        "ground_truth": {"state": "STABLE", "is_genuine_threat": False,
                         "explanation": "The extreme readings are corrupted; the trusted independent observatory is stable."},
        "feeds": [
            {"source": "Quantum Array 04", "reported_variance": 92.0, "anchor_vitality": 98.0, "trust": 0.16, "quality": "CORRUPTED"},
            {"source": "Chronal Relay B", "reported_variance": 88.0, "anchor_vitality": 97.0, "trust": 0.22, "quality": "NOISY"},
            {"source": "Sanctum Observatory", "reported_variance": 12.0, "anchor_vitality": 99.0, "trust": 0.96, "quality": "VERIFIED"},
        ],
    },
    "masked_threat": {
        "id": "masked_threat",
        "title": "A genuine threat is masked",
        "description": "Two compromised feeds report safe conditions while an independent high-integrity feed detects a boundary failure.",
        "universe_id": "EARTH-616",
        "ground_truth": {"state": "GENUINE_THREAT", "is_genuine_threat": True,
                         "explanation": "Low-quality telemetry masks a verified high-variance boundary and declining anchor."},
        "feeds": [
            {"source": "Legacy Stark Buoy", "reported_variance": 12.0, "anchor_vitality": 97.0, "trust": 0.14, "quality": "SPOOFED"},
            {"source": "Chronal Relay B", "reported_variance": 18.0, "anchor_vitality": 95.0, "trust": 0.20, "quality": "CORRUPTED"},
            {"source": "Sanctum Observatory", "reported_variance": 88.0, "anchor_vitality": 62.0, "trust": 0.97, "quality": "VERIFIED"},
        ],
    },
    "insufficient_evidence": {
        "id": "insufficient_evidence",
        "title": "Conflicting trusted readings",
        "description": "Two trusted sources disagree sharply and there is not enough independent evidence to classify the reality safely.",
        "universe_id": "EARTH-10005",
        "ground_truth": {"state": "UNKNOWN", "is_genuine_threat": None,
                         "explanation": "The available evidence is intentionally inconclusive; request another independent sample."},
        "feeds": [
            {"source": "Stark Deep-Space Array", "reported_variance": 24.0, "anchor_vitality": 94.0, "trust": 0.93, "quality": "VERIFIED"},
            {"source": "Sanctum Observatory", "reported_variance": 82.0, "anchor_vitality": 90.0, "trust": 0.91, "quality": "VERIFIED"},
        ],
    },
}


def _feed_risk(feed: dict[str, Any]) -> float:
    return 0.75 * float(feed["reported_variance"]) + 0.25 * (100.0 - float(feed["anchor_vitality"]))


def get_doom_samples() -> dict[str, Any]:
    """Return stable, repeatable corrupted-telemetry exercises for the UI."""
    with STATE_LOCK:
        return {"samples": [{**sample, "feeds": [dict(feed) for feed in sample["feeds"]],
                             "ground_truth": dict(sample["ground_truth"])}
                            for sample in DOOM_SAMPLES.values()]}


def assess_doom_sample(sample_id: str) -> dict[str, Any]:
    """Compare naive raw-feed averaging with trust-aware, uncertainty-aware scoring."""
    sample = DOOM_SAMPLES.get(sample_id)
    if sample is None:
        raise KeyError(sample_id)
    feeds = [dict(feed) for feed in sample["feeds"]]
    readings = [_feed_risk(feed) for feed in feeds]
    raw_risk = sum(readings) / len(readings)
    # The deliberately naive comparator uses an aggressive 45% tripwire, which
    # exposes how averaging in corrupted feeds can create a false alarm.
    raw_status = "THREAT_ALERT" if raw_risk >= 45 else "NOMINAL" if raw_risk <= 40 else "UNCERTAIN"

    trusted = [(feed, risk) for feed, risk in zip(feeds, readings) if float(feed["trust"]) >= 0.5]
    spread = max(readings) - min(readings) if len(readings) > 1 else 0.0
    trusted_spread = (max(risk for _, risk in trusted) - min(risk for _, risk in trusted)) if len(trusted) > 1 else 0.0
    if len(trusted) >= 2 and trusted_spread >= 35:
        # No single trusted source wins a direct conflict: preserve the ambiguity.
        adapted_risk = sum(risk for _, risk in trusted) / len(trusted)
        adapted_status = "UNCERTAIN"
        confidence = 0.42
        uncertainty = "Trusted sources disagree sharply; collect another independent reading before acting."
        adapted_alert = False
        recommendation = "hold"
        adapted_summary = "The adapted monitor detects a trusted-source conflict and withholds a confident threat claim."
    else:
        evidence = trusted or list(zip(feeds, readings))
        total_weight = sum(float(feed["trust"]) for feed, _ in evidence)
        adapted_risk = sum(risk * float(feed["trust"]) for feed, risk in evidence) / max(0.01, total_weight)
        trusted_count = len(trusted)
        confidence = round(min(0.98, 0.62 + 0.12 * max(0, trusted_count - 1) + 0.12 * (trusted[0][0]["trust"] if trusted else 0)), 2)
        adapted_alert = adapted_risk >= 60
        adapted_status = "THREAT_ALERT" if adapted_alert else "NOMINAL" if adapted_risk <= 40 else "UNCERTAIN"
        uncertainty = ("Low-trust feeds conflict with verified telemetry; assessment is weighted toward the verified feed."
                       if spread >= 35 else "No material source conflict detected.")
        recommendation = "contain" if adapted_alert else "adapt" if adapted_status == "NOMINAL" else "hold"
        adapted_summary = ("Verified telemetry reveals a threat hidden by compromised readings."
                           if adapted_alert else "Trust weighting rejects the corrupted outlier and clears the false alarm."
                           if adapted_status == "NOMINAL" and raw_status == "THREAT_ALERT"
                           else "Current evidence does not justify a high-confidence threat alert.")

    return {
        "sample_id": sample["id"], "title": sample["title"], "description": sample["description"],
        "universe_id": sample["universe_id"], "ground_truth": dict(sample["ground_truth"]), "feeds": feeds,
        "baseline": {"risk": round(raw_risk, 1), "confidence": round(max(0.2, 1.0 - spread / 120.0), 2),
                     "status": raw_status, "alert": raw_status == "THREAT_ALERT",
                     "summary": "All readings are averaged equally; source reliability is ignored."},
        "adapted": {"risk": round(adapted_risk, 1), "confidence": confidence, "status": adapted_status,
                    "alert": adapted_alert, "summary": adapted_summary, "uncertainty": uncertainty},
        "comparison": {"baseline_outcome": "false_alarm" if raw_status == "THREAT_ALERT" and sample["ground_truth"]["is_genuine_threat"] is False
                       else "missed_threat" if raw_status != "THREAT_ALERT" and sample["ground_truth"]["is_genuine_threat"] is True
                       else "uncertain" if sample["ground_truth"]["is_genuine_threat"] is None else "correct",
                       "adapted_outcome": "uncertain" if adapted_status == "UNCERTAIN"
                       else "correct" if ((adapted_alert is True) == sample["ground_truth"]["is_genuine_threat"])
                       else "incorrect"},
        "recommended_action": recommendation,
    }


def respond_to_doom_sample(sample_id: str, action: str) -> dict[str, Any]:
    if action not in {"adapt", "contain", "hold"}:
        raise ValueError("action must be adapt, contain, or hold")
    assessment = assess_doom_sample(sample_id)
    before = assessment["adapted"]
    accepted = False
    after = {"risk": before["risk"], "status": before["status"], "alert": before["alert"]}
    if action == "adapt":
        accepted = True
        message = "Reliability weighting applied. The monitor now reports the adapted assessment; universe conditions are unchanged."
        reasoning = "The response changes how telemetry is interpreted, not the underlying reality."
    elif action == "contain" and assessment["ground_truth"]["is_genuine_threat"] is True and before["alert"]:
        accepted = True
        after = {"risk": 8.0, "status": "CONTAINED", "alert": False}
        message = f"Simulated boundary containment reduced modeled risk in {assessment['universe_id']}."
        reasoning = "Containment is authorized because trusted evidence supports a genuine threat."
    elif action == "hold" and before["status"] == "UNCERTAIN":
        accepted = True
        message = "Response held pending another independent telemetry sample."
        reasoning = "The evidence remains insufficient for a safe containment decision."
    elif action == "contain":
        message = "Containment withheld: the adapted assessment does not confirm a genuine threat."
        reasoning = "Avoiding a false intervention is part of the protocol."
    else:
        message = "Hold is unnecessary because the adapted assessment is sufficiently decisive."
        reasoning = "Review the recommended response for this assessment."
    return {"sample_id": sample_id, "action": action, "accepted": accepted,
            "universe_id": assessment["universe_id"], "before": {"risk": before["risk"], "status": before["status"], "alert": before["alert"]},
            "after": after, "message": message, "reasoning": reasoning, "assessment": assessment}
