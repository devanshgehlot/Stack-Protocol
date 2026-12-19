"""Offline-first Miss Minutes briefings grounded in live telemetry."""
from __future__ import annotations

import os
import json
import urllib.request
import urllib.error
from typing import Any


def _mood(state: dict[str, Any]) -> str:
    universes = state.get("universes", [])
    if any(u.get("status") == "INCURSION_CRITICAL" for u in universes):
        return "ALARMED"
    if any(i.get("collision_probability", 0) > 50 for i in state.get("incursions", [])):
        return "URGENT"
    if any(u.get("status") in {"REDLINE_BREACH", "NEXUS_WARNING"} for u in universes):
        return "CONCERNED"
    return "CHEERFUL"


def briefing(state: dict[str, Any]) -> dict[str, str]:
    mood = _mood(state)
    intros = {"CHEERFUL": "Hey y'all!", "CONCERNED": "Well now, y'all.", "URGENT": "Bless your heart, Variant...", "ALARMED": "Oh sugar, this here's serious!"}
    risky = sorted(state.get("universes", []), key=lambda u: abs(u.get("branch_variance", 0)), reverse=True)
    parts = [intros[mood], f"TVA tick {state.get('tick', 0)} is in the books."]
    if risky:
        u = risky[0]
        parts.append(f"{u['id']} is at {abs(u['branch_variance']):.1f}% Redline variance ({u.get('status', 'NOMINAL')}); its Anchor Being vitality is {u.get('anchor_vitality', 0):.1f}%.")
    footprints = [(u["id"], u.get("footprints", 0)) for u in state.get("universes", []) if u.get("footprints", 0)]
    if footprints:
        parts.append("Dreamwalking footprints: " + ", ".join(f"{uid} has {n}" for uid, n in footprints) + ".")
    else:
        parts.append("Dreamwalking footprints are clear across the monitored branches.")
    active = [i for i in state.get("incursions", []) if i.get("collision_probability", 0) >= 35]
    if active:
        i = active[0]
        parts.append(f"Incursion watch {i['pair'][0]} / {i['pair'][1]} is at {i['collision_probability']:.1f}% probability, TTI {i['tti_seconds']:.0f} seconds.")
    else:
        i = max(state.get("incursions", []), key=lambda x: x.get("collision_probability", 0), default=None)
        if i:
            parts.append(f"Closest Incursion watch is {i['pair'][0]} / {i['pair'][1]} at {i['collision_probability']:.1f}%, TTI {i['tti_seconds']:.0f} seconds.")
    return {"mood": mood, "message": " ".join(parts)}


def answer(question: str, state: dict[str, Any]) -> dict[str, str]:
    q = question.lower()
    report = briefing(state)
    if "reset" in q and any(i.get("collision_probability", 0) > 50 for i in state.get("incursions", [])):
        reply = "Bless your heart, Variant, Reset Charges prune Nexus branches by reducing branch variance. They cannot prune an active Incursion; use Incursion Containment to sever the Dreamwalking bridge. " + report["message"]
    elif any(word in q for word in ("incursion", "collision", "tti")):
        reply = report["message"] + " Incursion containment severs Dreamwalking bridges and cancels their collision arcs."
    elif any(word in q for word in ("anchor", "vitality", "decay")):
        reply = report["message"] + " Rethreading the Loom restores Anchor Being vitality and lowers Loom radiation."
    elif any(word in q for word in ("dream", "footprint", "walking")):
        reply = report["message"] + " Containment clears Dreamwalking footprints at the affected branch and Sacred Anchor."
    elif any(word in q for word in ("variance", "redline", "nexus")):
        reply = report["message"] + " A Reset Charge reduces Nexus branch variance when the target is not in an active Incursion."
    else:
        reply = report["message"] + " I can help with Redline variance, Anchor vitality, Dreamwalking footprints, Incursion countdowns, or TVA protocols."
    # Optional provider enhancement. Any configuration, network, or response failure
    # falls back to the deterministic lore-grounded response above.
    provider_reply = _provider_answer(question, state, report["message"])
    if provider_reply:
        reply = provider_reply
    return {"reply": reply, "mood": report["mood"]}


def _provider_answer(question: str, state: dict[str, Any], fallback: str) -> str | None:
    """Call OpenAI or Gemini when configured; return None on any provider failure."""
    timeout = float(os.getenv("MISS_MINUTES_TIMEOUT", "8"))
    state_json = json.dumps(state, ensure_ascii=False, separators=(",", ":"))
    prompt = (
        "You are Miss Minutes, a charming Southern TVA guide. Answer briefly and warmly. "
        "Follow MCU multiverse rules: Reset Charges only reduce Nexus branch variance and cannot prune active Incursions; "
        "Loom rethreading restores Anchor vitality and lowers radiation; Incursion containment clears Dreamwalking footprints. "
        "Ground every telemetry claim in this exact current state JSON; do not invent values.\n"
        f"Current state: {state_json}\nFallback briefing: {fallback}\nQuestion: {question}"
    )
    try:
        if os.getenv("OPENAI_API_KEY"):
            model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
            payload = json.dumps({"model": model, "messages": [{"role": "user", "content": prompt}], "temperature": 0.4}).encode()
            req = urllib.request.Request("https://api.openai.com/v1/chat/completions", data=payload,
                                         headers={"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}", "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as response:
                result = json.load(response)
            text = result["choices"][0]["message"]["content"].strip()
            return text or None
        if os.getenv("GEMINI_API_KEY"):
            model = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={os.environ['GEMINI_API_KEY']}"
            payload = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode()
            req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as response:
                result = json.load(response)
            text = result["candidates"][0]["content"]["parts"][0]["text"].strip()
            return text or None
    except (OSError, ValueError, KeyError, IndexError, TypeError, urllib.error.URLError):
        return None
    return None
