"""STARK PROTOCOL: TVA multiverse monitoring API."""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager, suppress
from functools import partial

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

import cv_scanner
import miss_minutes
import simulation


@asynccontextmanager
async def lifespan(app: FastAPI):
    simulation.initialize()
    task = asyncio.create_task(simulation.simulation_loop())
    yield
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task


app = FastAPI(title="STARK PROTOCOL — TVA Multiverse Monitoring", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

EVENTS = {"nexus_spike", "dreamwalking", "incursion_surge", "anchor_decay", "sensor_spoof"}
PROTOCOLS = {"reset_charge", "rethread_loom", "incursion_containment", "verify_telemetry"}


class EventRequest(BaseModel):
    event_type: str
    target_universe: str


class InterventionRequest(BaseModel):
    protocol: str
    target_universe: str


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


@app.get("/")
async def root():
    return {"service": "STARK PROTOCOL", "description": "TVA Boundary Sky-Fracture Detection and Multiverse Monitoring", "docs": "/docs"}


@app.get("/health")
async def health():
    return {"status": "online", "service": "STARK PROTOCOL"}


@app.get("/api/state")
async def api_state():
    state = simulation.get_state()
    state["miss_minutes"] = miss_minutes.briefing(state)
    return state


@app.post("/api/simulate")
async def api_simulate(request: EventRequest):
    if request.event_type not in EVENTS:
        raise HTTPException(422, f"event_type must be one of {sorted(EVENTS)}")
    try:
        return simulation.apply_event(request.event_type, request.target_universe)
    except KeyError:
        raise HTTPException(404, "Unknown target_universe")


@app.post("/api/intervene")
async def api_intervene(request: InterventionRequest):
    if request.protocol not in PROTOCOLS:
        raise HTTPException(422, f"protocol must be one of {sorted(PROTOCOLS)}")
    try:
        return simulation.ACTION_REGISTRY[request.protocol](request.target_universe)
    except KeyError as exc:
        if str(exc).strip("'") == request.target_universe:
            raise HTTPException(404, "Unknown target_universe")
        raise HTTPException(422, "Unknown intervention")


@app.post("/api/scan-rift")
async def api_scan_rift(file: UploadFile | None = File(default=None), preset: str | None = Form(default=None)):
    try:
        image_bytes = await file.read() if file else None
        result = cv_scanner.analyze_rift_frame(image_bytes, preset)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    except Exception as exc:
        raise HTTPException(400, f"Could not analyze image: {exc}")
    target = None
    if result["glitch_score"] > 50:
        target = simulation.inject_stability_penalty()
        result["alert"] = "High sky-fracture score injected a stability penalty and chrono-audit alert."
    result["target_universe"] = target
    return result


@app.post("/api/miss-minutes/ask")
async def api_ask(request: AskRequest):
    return await asyncio.to_thread(partial(miss_minutes.answer, request.question, simulation.get_state()))
