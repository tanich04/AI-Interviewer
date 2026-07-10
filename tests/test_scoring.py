from src.aggregator import EvidenceAggregator
from src.models import SessionConfig, SimulationEvent


def test_candidate_beats_interviewer_on_multi_signal_fusion() -> None:
    aggregator = EvidenceAggregator(
        SessionConfig(
            session_id="score-test",
            candidate_name="Aarav Mehta",
            candidate_email="aarav.mehta@gmail.com",
            interviewer_names=["Priya Sharma", "Dev Khanna"],
            start_time="2026-07-10T09:00:00Z",
        )
    )

    events = [
        SimulationEvent(
            participant_id="candidate",
            event_type="join",
            timestamp="2026-07-10T09:00:02Z",
            display_name="MacBook Pro",
            email="aarav.mehta@gmail.com",
        ),
        SimulationEvent(
            participant_id="candidate",
            event_type="speech",
            timestamp="2026-07-10T09:00:20Z",
            speech_duration_seconds=30,
            transcript="I built a real-time risk platform for interviews.",
        ),
        SimulationEvent(
            participant_id="candidate",
            event_type="face",
            timestamp="2026-07-10T09:00:21Z",
            face_visible_seconds=30,
        ),
        SimulationEvent(
            participant_id="interviewer",
            event_type="join",
            timestamp="2026-07-10T08:59:55Z",
            display_name="Priya Sharma",
            email="priya@sherlock.sh",
        ),
        SimulationEvent(
            participant_id="interviewer",
            event_type="speech",
            timestamp="2026-07-10T09:00:10Z",
            speech_duration_seconds=6,
            transcript="Tell me about yourself.",
        ),
    ]

    for event in events:
        aggregator.apply_event(event)

    decision = aggregator.get_decision()
    assert decision.top_candidate is not None
    assert decision.top_candidate.participant_id == "candidate"
    assert decision.top_candidate.confidence > decision.runner_up.confidence
