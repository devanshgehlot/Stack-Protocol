"""STARK PROTOCOL: Stark and Strange multiverse response API."""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

import simulation


@asynccontextmanager
async def lifespan(app: FastAPI):
    simulation.initialize()
    task = asyncio.create_task(simulation.simulation_loop())
    yield
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task


app = FastAPI(title="STARK PROTOCOL - Multiverse Threat Response", version="1.1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

EVENTS = {"nexus_spike", "dreamwalking", "incursion_surge", "anchor_decay"}
PROTOCOLS = {"reinforce_boundary", "incursion_containment", "preserve_archive"}


class EventRequest(BaseModel):
    event_type: str
    target_universe: str
    counterpart_universe: str | None = None


class InterventionRequest(BaseModel):
    protocol: str
    target_universe: str
    counterpart_universe: str | None = None


class ModeRequest(BaseModel):
    mode: str


class CollisionRequest(BaseModel):
    universe_a: str
    universe_b: str


class DoomAssessmentRequest(BaseModel):
    sample_id: str


class DoomResponseRequest(BaseModel):
    sample_id: str
    action: str


@app.get("/")
async def root():
    return {"service": "STARK PROTOCOL", "description": "Stark and Strange multiverse threat monitoring and response", "docs": "/docs"}


@app.get("/health")
async def health():
    return {"status": "online", "service": "STARK PROTOCOL"}


@app.get("/api/state")
async def api_state():
    return simulation.get_state()


@app.get("/api/doom/samples")
async def api_doom_samples():
    return simulation.get_doom_samples()


@app.post("/api/doom/assess")
async def api_doom_assess(request: DoomAssessmentRequest):
    try:
        return simulation.assess_doom_sample(request.sample_id)
    except KeyError:
        raise HTTPException(404, "Unknown Doom Protocol sample_id")


@app.post("/api/doom/respond")
async def api_doom_respond(request: DoomResponseRequest):
    try:
        return simulation.respond_to_doom_sample(request.sample_id, request.action)
    except KeyError:
        raise HTTPException(404, "Unknown Doom Protocol sample_id")
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@app.post("/api/mode")
async def api_mode(request: ModeRequest):
    try:
        return simulation.set_mode(request.mode)
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@app.post("/api/reset")
async def api_reset():
    return simulation.reset_demo()


@app.post("/api/demo/collision")
async def api_demo_collision(request: CollisionRequest):
    try:
        return simulation.complete_collision(request.universe_a, request.universe_b)
    except ValueError as exc:
        raise HTTPException(409, str(exc))
    except KeyError:
        raise HTTPException(404, "Unknown universe pair")


@app.post("/api/simulate")
async def api_simulate(request: EventRequest):
    if simulation.get_state().get("mode") == "normal":
        raise HTTPException(409, "Switch to Demo or Live mode before running an incident")
    if request.event_type not in EVENTS:
        raise HTTPException(422, f"event_type must be one of {sorted(EVENTS)}")
    try:
        if request.counterpart_universe and request.counterpart_universe not in {u["id"] for u in simulation.get_state()["universes"]}:
            raise KeyError(request.counterpart_universe)
        return simulation.apply_event(request.event_type, request.target_universe, request.counterpart_universe)
    except KeyError:
        raise HTTPException(404, "Unknown target_universe")


@app.post("/api/intervene")
async def api_intervene(request: InterventionRequest):
    if simulation.get_state().get("mode") == "normal":
        raise HTTPException(409, "Switch to Demo or Live mode before applying a response")
    if request.protocol not in PROTOCOLS:
        raise HTTPException(422, f"protocol must be one of {sorted(PROTOCOLS)}")
    try:
        return simulation.intervene(request.protocol, request.target_universe, request.counterpart_universe)
    except KeyError as exc:
        if str(exc).strip("'") == request.target_universe:
            raise HTTPException(404, "Unknown target_universe")
        raise HTTPException(422, "Unknown intervention")


