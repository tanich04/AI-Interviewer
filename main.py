import json
from pathlib import Path

from src.aggregator import EvidenceAggregator
from src.explainer import ExplanationGenerator
from src.models import SessionConfig, SimulationEvent


def load_demo_events() -> tuple[SessionConfig, list[SimulationEvent]]:
    demo_path = Path(__file__).parent / "examples" / "demo_session.json"
    payload = json.loads(demo_path.read_text(encoding="utf-8"))
    config = SessionConfig(**payload["session"])
    events = [SimulationEvent(**event) for event in payload["events"]]
    return config, events


def main() -> None:
    config, events = load_demo_events()
    aggregator = EvidenceAggregator(config)

    for event in events:
        aggregator.apply_event(event)

    decision = aggregator.get_decision()
    explanation = ExplanationGenerator().generate(decision)

    print("Sherlock Candidate ID Demo")
    print(f"Session: {decision.session_id}")
    print(f"Status: {decision.status}")
    if decision.top_candidate:
        print(
            f"Top candidate: {decision.top_candidate.display_name} "
            f"({decision.top_candidate.participant_id})"
        )
        print(f"Confidence: {decision.top_candidate.confidence:.3f}")
    print()
    print(explanation.summary)
    print()
    for line in explanation.bullets:
        print(f"- {line}")


if __name__ == "__main__":
    main()
