from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI, HTTPException

from src.aggregator import SessionStore
from src.explainer import ExplanationGenerator
from src.llm import helper as llm_helper
from src.models import EventIngestRequest, SessionCreateRequest, SessionFeedbackRequest, SimulationEvent


app = FastAPI(
    title="Sherlock Candidate Identification Prototype",
    version="2.0.0",
    description="Multi-signal real-time candidate identification demo for live interviews.",
)

store = SessionStore()
explainer = ExplanationGenerator()


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "calibrated_sessions": store.calibration_summary()["session_count"],
        "llm_enabled": llm_helper.enabled,
        "llm_model": llm_helper.model if llm_helper.enabled else None,
    }


@app.post("/sessions")
def create_session(request: SessionCreateRequest) -> dict:
    aggregator = store.create(request)
    return {
        "session_id": aggregator.session_id,
        "status": "created",
        "candidate_name": aggregator.state.config.candidate_name,
    }


@app.post("/sessions/{session_id}/events")
def ingest_events(session_id: str, request: EventIngestRequest) -> dict:
    try:
        aggregator = store.get(session_id)
    except KeyError as error:
        raise HTTPException(status_code=404, detail="Session not found") from error

    for event in request.events:
        aggregator.apply_event(event)

    decision = aggregator.get_decision()
    return {
        "session_id": session_id,
        "status": decision.status,
        "top_candidate": decision.top_candidate.model_dump() if decision.top_candidate else None,
        "participants_seen": len(decision.participants),
    }


@app.get("/sessions/{session_id}/decision")
def get_decision(session_id: str) -> dict:
    try:
        aggregator = store.get(session_id)
    except KeyError as error:
        raise HTTPException(status_code=404, detail="Session not found") from error
    return aggregator.get_decision().model_dump(mode="json")


@app.get("/sessions/{session_id}/explanation")
def get_explanation(session_id: str) -> dict:
    try:
        aggregator = store.get(session_id)
    except KeyError as error:
        raise HTTPException(status_code=404, detail="Session not found") from error
    decision = aggregator.get_decision()
    return explainer.generate(decision).model_dump()


@app.post("/sessions/{session_id}/feedback")
def submit_feedback(session_id: str, request: SessionFeedbackRequest) -> dict:
    try:
        aggregator = store.get(session_id)
    except KeyError as error:
        raise HTTPException(status_code=404, detail="Session not found") from error

    try:
        result = aggregator.apply_feedback(request.actual_candidate_participant_id)
    except KeyError as error:
        raise HTTPException(status_code=400, detail="Actual candidate participant was not seen in this session") from error

    return result.model_dump()


@app.get("/learning/summary")
def learning_summary() -> dict:
    return store.calibration_summary()


@app.post("/demo/run")
def run_demo() -> dict:
    demo_path = Path(__file__).resolve().parent.parent / "examples" / "demo_session.json"
    payload = json.loads(demo_path.read_text(encoding="utf-8"))
    aggregator = store.create(SessionCreateRequest(**payload["session"]))
    for event in payload["events"]:
        aggregator.apply_event(SimulationEvent(**event))
    decision = aggregator.get_decision()
    explanation = explainer.generate(decision)
    return {
        "session_id": aggregator.session_id,
        "decision": decision.model_dump(mode="json"),
        "explanation": explanation.model_dump(),
    }
