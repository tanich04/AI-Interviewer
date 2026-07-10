from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class EventType(str, Enum):
    JOIN = "join"
    NAME_UPDATE = "name_update"
    WEBCAM = "webcam"
    SCREEN_SHARE = "screen_share"
    SPEECH = "speech"
    FACE = "face"
    LEAVE = "leave"


class SessionConfig(BaseModel):
    session_id: str
    candidate_name: str
    candidate_email: Optional[str] = None
    interviewer_names: List[str] = Field(default_factory=list)
    start_time: datetime


class ParticipantUpsert(BaseModel):
    participant_id: str
    display_name: str
    email: Optional[str] = None
    joined_at: Optional[datetime] = None


class SimulationEvent(BaseModel):
    participant_id: str
    event_type: EventType
    timestamp: datetime
    display_name: Optional[str] = None
    email: Optional[str] = None
    webcam_on: Optional[bool] = None
    screen_share_on: Optional[bool] = None
    speech_duration_seconds: float = 0.0
    transcript: Optional[str] = None
    face_visible_seconds: float = 0.0


class SessionCreateRequest(BaseModel):
    session_id: Optional[str] = None
    candidate_name: str
    candidate_email: Optional[str] = None
    interviewer_names: List[str] = Field(default_factory=list)
    start_time: Optional[datetime] = None


class EventIngestRequest(BaseModel):
    events: List[SimulationEvent]


class SessionFeedbackRequest(BaseModel):
    actual_candidate_participant_id: str


class ParticipantState(BaseModel):
    participant_id: str
    display_name: str
    email: Optional[str] = None
    joined_at: datetime
    left_at: Optional[datetime] = None
    webcam_on: bool = False
    screen_share_on: bool = False
    speaking_duration_seconds: float = 0.0
    speech_segments: int = 0
    answer_count: int = 0
    question_count: int = 0
    face_visible_seconds: float = 0.0
    display_name_history: List[str] = Field(default_factory=list)
    last_updated_at: datetime = Field(default_factory=utc_now)


class EvidenceBreakdown(BaseModel):
    key: str
    label: str
    score: float
    weight: float
    contribution: float
    rationale: str


class CandidateScore(BaseModel):
    participant_id: str
    display_name: str
    confidence: float
    rank: int
    evidence: List[EvidenceBreakdown]
    learned_adjustment: float = 0.0


class TimelineSnapshot(BaseModel):
    timestamp: datetime
    leader_participant_id: Optional[str] = None
    leader_confidence: float = 0.0
    status: str


class SessionDecision(BaseModel):
    session_id: str
    status: str
    decided_at: datetime
    top_candidate: Optional[CandidateScore] = None
    runner_up: Optional[CandidateScore] = None
    participants: List[CandidateScore]
    timeline: List[TimelineSnapshot]
    reasons: List[str]
    active_weights: Dict[str, float] = Field(default_factory=dict)


class Explanation(BaseModel):
    summary: str
    bullets: List[str]
    why_not_others: List[str]


class SessionState(BaseModel):
    config: SessionConfig
    participants: Dict[str, ParticipantState] = Field(default_factory=dict)
    timeline: List[TimelineSnapshot] = Field(default_factory=list)
    confirmed_candidate_participant_id: Optional[str] = None


class SignalPerformance(BaseModel):
    correct_total: float = 0.0
    incorrect_total: float = 0.0


class LearnedCalibration(BaseModel):
    signal_stats: Dict[str, SignalPerformance] = Field(default_factory=dict)
    session_count: int = 0


class FeedbackResult(BaseModel):
    session_id: str
    actual_candidate_participant_id: str
    previous_top_candidate_participant_id: Optional[str] = None
    weights_before: Dict[str, float]
    weights_after: Dict[str, float]
    session_prediction_correct: bool
