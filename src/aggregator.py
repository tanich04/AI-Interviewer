from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional
from uuid import uuid4

from src.models import (
    CandidateScore,
    EvidenceBreakdown,
    FeedbackResult,
    LearnedCalibration,
    ParticipantState,
    SessionConfig,
    SessionCreateRequest,
    SessionDecision,
    SessionState,
    SignalPerformance,
    SimulationEvent,
    TimelineSnapshot,
)
from src.pipelines.audio import answer_ratio, classify_utterance, question_ratio
from src.pipelines.metadata import email_match_score, fuzzy_name_score, interviewer_match_score
from src.pipelines.video import face_presence_ratio, screen_share_score, webcam_score


BASE_WEIGHTS: Dict[str, float] = {
    "name_match": 0.22,
    "email_match": 0.18,
    "interviewer_exclusion": 0.16,
    "speaking_share": 0.12,
    "qa_pattern": 0.12,
    "face_presence": 0.10,
    "webcam": 0.05,
    "join_timing": 0.03,
    "screen_share": 0.02,
}


class WeightLearner:
    def __init__(self, storage_path: Optional[Path] = None) -> None:
        self.storage_path = storage_path or Path(__file__).resolve().parent.parent / "data" / "learned_calibration.json"
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        self.calibration = self._load()

    def _load(self) -> LearnedCalibration:
        if not self.storage_path.exists():
            return LearnedCalibration(
                signal_stats={key: SignalPerformance() for key in BASE_WEIGHTS}
            )
        payload = json.loads(self.storage_path.read_text(encoding="utf-8"))
        calibration = LearnedCalibration(**payload)
        for key in BASE_WEIGHTS:
            calibration.signal_stats.setdefault(key, SignalPerformance())
        return calibration

    def save(self) -> None:
        self.storage_path.write_text(
            self.calibration.model_dump_json(indent=2),
            encoding="utf-8",
        )

    def get_weights(self) -> Dict[str, float]:
        adjusted: Dict[str, float] = {}
        for key, base_weight in BASE_WEIGHTS.items():
            stats = self.calibration.signal_stats.get(key, SignalPerformance())
            total = stats.correct_total + stats.incorrect_total
            if total <= 0:
                multiplier = 1.0
            else:
                reliability = stats.correct_total / total
                multiplier = 0.85 + (reliability * 0.35)
            adjusted[key] = round(base_weight * multiplier, 4)

        total_adjusted = sum(adjusted.values()) or 1.0
        return {key: round(value / total_adjusted, 4) for key, value in adjusted.items()}

    def update_from_feedback(
        self,
        actual_candidate_participant_id: str,
        scored_participants: List[CandidateScore],
    ) -> Dict[str, float]:
        by_participant = {participant.participant_id: participant for participant in scored_participants}
        actual = by_participant.get(actual_candidate_participant_id)
        if actual is None:
            raise KeyError(actual_candidate_participant_id)

        for key in BASE_WEIGHTS:
            self.calibration.signal_stats.setdefault(key, SignalPerformance())

        for evidence in actual.evidence:
            stats = self.calibration.signal_stats[evidence.key]
            stats.correct_total += evidence.score

        for participant in scored_participants:
            if participant.participant_id == actual_candidate_participant_id:
                continue
            for evidence in participant.evidence:
                stats = self.calibration.signal_stats[evidence.key]
                stats.incorrect_total += evidence.score * 0.5

        self.calibration.session_count += 1
        self.save()
        return self.get_weights()

    def calibration_summary(self) -> dict:
        weights = self.get_weights()
        return {
            "session_count": self.calibration.session_count,
            "weights": weights,
            "signal_stats": {
                key: value.model_dump()
                for key, value in self.calibration.signal_stats.items()
            },
        }


class EvidenceAggregator:
    def __init__(self, config: SessionConfig, learner: Optional[WeightLearner] = None):
        self.state = SessionState(config=config)
        self.learner = learner or WeightLearner()

    @classmethod
    def from_create_request(
        cls,
        request: SessionCreateRequest,
        learner: Optional[WeightLearner] = None,
    ) -> "EvidenceAggregator":
        session_id = request.session_id or f"session-{uuid4().hex[:8]}"
        config = SessionConfig(
            session_id=session_id,
            candidate_name=request.candidate_name,
            candidate_email=request.candidate_email,
            interviewer_names=request.interviewer_names,
            start_time=request.start_time or datetime.now(timezone.utc),
        )
        return cls(config, learner=learner)

    @property
    def session_id(self) -> str:
        return self.state.config.session_id

    def upsert_participant(
        self,
        participant_id: str,
        display_name: str,
        email: Optional[str] = None,
        joined_at: Optional[datetime] = None,
    ) -> ParticipantState:
        participant = self.state.participants.get(participant_id)
        if participant is None:
            participant = ParticipantState(
                participant_id=participant_id,
                display_name=display_name,
                email=email,
                joined_at=joined_at or self.state.config.start_time,
                display_name_history=[display_name],
            )
            self.state.participants[participant_id] = participant
        else:
            if display_name != participant.display_name:
                participant.display_name_history.append(display_name)
            participant.display_name = display_name
            participant.email = email or participant.email
            participant.joined_at = joined_at or participant.joined_at
        return participant

    def apply_event(self, event: SimulationEvent) -> None:
        participant = self.state.participants.get(event.participant_id)
        if participant is None:
            display_name = event.display_name or event.participant_id
            participant = self.upsert_participant(
                participant_id=event.participant_id,
                display_name=display_name,
                email=event.email,
                joined_at=event.timestamp,
            )

        if event.display_name and event.display_name != participant.display_name:
            participant.display_name_history.append(event.display_name)
            participant.display_name = event.display_name

        if event.email:
            participant.email = event.email

        if event.event_type == "join":
            participant.joined_at = event.timestamp
        elif event.event_type == "name_update" and event.display_name:
            participant.display_name = event.display_name
        elif event.event_type == "webcam" and event.webcam_on is not None:
            participant.webcam_on = event.webcam_on
        elif event.event_type == "screen_share" and event.screen_share_on is not None:
            participant.screen_share_on = event.screen_share_on
        elif event.event_type == "speech":
            participant.speaking_duration_seconds += event.speech_duration_seconds
            participant.speech_segments += 1
            speech_type = classify_utterance(event.transcript)
            if speech_type == "question":
                participant.question_count += 1
            elif speech_type == "answer":
                participant.answer_count += 1
        elif event.event_type == "face":
            participant.face_visible_seconds += event.face_visible_seconds
        elif event.event_type == "leave":
            participant.left_at = event.timestamp

        participant.last_updated_at = event.timestamp
        self._append_timeline_snapshot(event.timestamp)

    def apply_feedback(self, actual_candidate_participant_id: str) -> FeedbackResult:
        decision = self.get_decision()
        weights_before = decision.active_weights.copy()
        updated_weights = self.learner.update_from_feedback(
            actual_candidate_participant_id=actual_candidate_participant_id,
            scored_participants=decision.participants,
        )
        self.state.confirmed_candidate_participant_id = actual_candidate_participant_id
        return FeedbackResult(
            session_id=self.session_id,
            actual_candidate_participant_id=actual_candidate_participant_id,
            previous_top_candidate_participant_id=decision.top_candidate.participant_id if decision.top_candidate else None,
            weights_before=weights_before,
            weights_after=updated_weights,
            session_prediction_correct=(
                decision.top_candidate is not None
                and decision.top_candidate.participant_id == actual_candidate_participant_id
            ),
        )

    def _append_timeline_snapshot(self, timestamp: datetime) -> None:
        decision = self.get_decision(include_timeline=False)
        top = decision.top_candidate
        self.state.timeline.append(
            TimelineSnapshot(
                timestamp=timestamp,
                leader_participant_id=top.participant_id if top else None,
                leader_confidence=top.confidence if top else 0.0,
                status=decision.status,
            )
        )

    def get_decision(self, include_timeline: bool = True) -> SessionDecision:
        active_weights = self.learner.get_weights()
        scores = self._score_participants(active_weights)
        top = scores[0] if scores else None
        runner_up = scores[1] if len(scores) > 1 else None
        status = self._decision_status(top, runner_up)
        reasons = self._high_level_reasons(top, runner_up, status)
        return SessionDecision(
            session_id=self.session_id,
            status=status,
            decided_at=datetime.now(timezone.utc),
            top_candidate=top,
            runner_up=runner_up,
            participants=scores,
            timeline=self.state.timeline if include_timeline else [],
            reasons=reasons,
            active_weights=active_weights,
        )

    def _score_participants(self, active_weights: Dict[str, float]) -> List[CandidateScore]:
        participants = list(self.state.participants.values())
        total_speaking = sum(p.speaking_duration_seconds for p in participants)
        total_face = sum(p.face_visible_seconds for p in participants)

        scored: List[CandidateScore] = []
        for participant in participants:
            evidence = self._build_evidence(participant, total_speaking, total_face, active_weights)
            weighted_total = sum(item.contribution for item in evidence)
            observed_weight = sum(item.weight for item in evidence if item.score not in {0.5})
            confidence = round(weighted_total / (sum(active_weights.values()) or 1.0), 4)
            confidence *= 0.75 + min(0.25, observed_weight)
            learned_adjustment = round(sum(item.weight - BASE_WEIGHTS[item.key] for item in evidence), 4)
            confidence = round(min(max(confidence, 0.0), 0.99), 4)
            scored.append(
                CandidateScore(
                    participant_id=participant.participant_id,
                    display_name=participant.display_name,
                    confidence=confidence,
                    rank=0,
                    evidence=evidence,
                    learned_adjustment=learned_adjustment,
                )
            )

        scored.sort(key=lambda item: item.confidence, reverse=True)
        for rank, item in enumerate(scored, start=1):
            item.rank = rank
        return scored

    def _build_evidence(
        self,
        participant: ParticipantState,
        total_speaking: float,
        total_face: float,
        active_weights: Dict[str, float],
    ) -> List[EvidenceBreakdown]:
        config = self.state.config
        name_score = max(
            [fuzzy_name_score(participant.display_name, config.candidate_name)]
            + [fuzzy_name_score(name, config.candidate_name) for name in participant.display_name_history]
        )
        email_score = email_match_score(participant.email, config.candidate_email)
        interviewer_score = 1.0 - interviewer_match_score(participant.display_name, config.interviewer_names)
        speaking_share = participant.speaking_duration_seconds / total_speaking if total_speaking else 0.0
        qa_score = answer_ratio(participant.answer_count, participant.question_count)
        face_score = face_presence_ratio(participant.face_visible_seconds, total_face)
        join_timing_score = self._join_timing_score(participant.joined_at)
        webcam_signal = webcam_score(participant.webcam_on)
        share_signal = screen_share_score(participant.screen_share_on)

        evidence_data = [
            (
                "name_match",
                "Name Match",
                name_score,
                f"display name similarity to candidate is {name_score:.2f}",
            ),
            (
                "email_match",
                "Email Match",
                email_score,
                "email aligns with candidate metadata" if email_score >= 0.8 else "no strong email confirmation",
            ),
            (
                "interviewer_exclusion",
                "Interviewer Exclusion",
                interviewer_score,
                "participant does not resemble known interviewer names"
                if interviewer_score >= 0.7
                else "participant resembles a known interviewer",
            ),
            (
                "speaking_share",
                "Speaking Share",
                min(1.0, speaking_share * 2.2),
                f"participant contributed {speaking_share:.0%} of speaking time",
            ),
            (
                "qa_pattern",
                "Q/A Pattern",
                max(0.0, min(1.0, qa_score + (0.5 - question_ratio(participant.answer_count, participant.question_count)))),
                f"{participant.answer_count} answers vs {participant.question_count} questions",
            ),
            (
                "face_presence",
                "Face Presence",
                face_score,
                f"face visible for {participant.face_visible_seconds:.1f}s",
            ),
            (
                "webcam",
                "Webcam",
                webcam_signal,
                "webcam is on" if participant.webcam_on else "webcam has been off",
            ),
            (
                "join_timing",
                "Join Timing",
                join_timing_score,
                "join time is close to the scheduled start",
            ),
            (
                "screen_share",
                "Screen Share",
                share_signal,
                "screen sharing can be a mild candidate signal during coding rounds",
            ),
        ]

        return [
            EvidenceBreakdown(
                key=key,
                label=label,
                score=round(score, 4),
                weight=active_weights[key],
                contribution=round(score * active_weights[key], 4),
                rationale=rationale,
            )
            for key, label, score, rationale in evidence_data
        ]

    def _join_timing_score(self, joined_at: datetime) -> float:
        minutes = abs((joined_at - self.state.config.start_time).total_seconds()) / 60.0
        if minutes <= 2:
            return 1.0
        if minutes <= 5:
            return 0.7
        if minutes <= 10:
            return 0.45
        return 0.2

    def _decision_status(
        self,
        top: Optional[CandidateScore],
        runner_up: Optional[CandidateScore],
    ) -> str:
        if top is None:
            return "insufficient_data"
        gap = top.confidence - (runner_up.confidence if runner_up else 0.0)
        if top.confidence >= 0.72 and gap >= 0.12:
            return "identified"
        if top.confidence >= 0.55:
            return "leaning"
        return "ambiguous"

    def _high_level_reasons(
        self,
        top: Optional[CandidateScore],
        runner_up: Optional[CandidateScore],
        status: str,
    ) -> List[str]:
        if top is None:
            return ["No participants have been observed yet."]

        reasons = []
        strongest = sorted(top.evidence, key=lambda item: item.contribution, reverse=True)[:3]
        for item in strongest:
            reasons.append(f"{item.label}: {item.rationale}.")
        if runner_up is not None:
            reasons.append(f"Lead over runner-up is {top.confidence - runner_up.confidence:.2f}.")
        if self.learner.calibration.session_count > 0:
            reasons.append(
                f"Confidence uses calibration learned from {self.learner.calibration.session_count} confirmed past sessions."
            )
        if status != "identified":
            reasons.append("System is keeping the session open for more evidence.")
        return reasons


class SessionStore:
    def __init__(self, learner: Optional[WeightLearner] = None) -> None:
        self.learner = learner or WeightLearner()
        self._sessions: Dict[str, EvidenceAggregator] = {}

    def create(self, request: SessionCreateRequest) -> EvidenceAggregator:
        aggregator = EvidenceAggregator.from_create_request(request, learner=self.learner)
        self._sessions[aggregator.session_id] = aggregator
        return aggregator

    def get(self, session_id: str) -> EvidenceAggregator:
        if session_id not in self._sessions:
            raise KeyError(session_id)
        return self._sessions[session_id]

    def all(self) -> Dict[str, EvidenceAggregator]:
        return self._sessions

    def calibration_summary(self) -> dict:
        return self.learner.calibration_summary()
