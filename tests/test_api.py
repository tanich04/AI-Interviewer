from fastapi.testclient import TestClient

from src.main import app, store


client = TestClient(app)


def test_session_lifecycle() -> None:
    create_response = client.post(
        "/sessions",
        json={
            "session_id": "test-session",
            "candidate_name": "Aarav Mehta",
            "candidate_email": "aarav.mehta@gmail.com",
            "interviewer_names": ["Priya Sharma"],
            "start_time": "2026-07-10T09:00:00Z",
        },
    )
    assert create_response.status_code == 200

    ingest_response = client.post(
        "/sessions/test-session/events",
        json={
            "events": [
                {
                    "participant_id": "cand",
                    "event_type": "join",
                    "timestamp": "2026-07-10T09:00:05Z",
                    "display_name": "MacBook Pro",
                    "email": "aarav.mehta@gmail.com",
                },
                {
                    "participant_id": "cand",
                    "event_type": "speech",
                    "timestamp": "2026-07-10T09:00:20Z",
                    "speech_duration_seconds": 20,
                    "transcript": "I am Aarav and I love building backend systems.",
                },
                {
                    "participant_id": "cand",
                    "event_type": "face",
                    "timestamp": "2026-07-10T09:00:21Z",
                    "face_visible_seconds": 20,
                },
                {
                    "participant_id": "int1",
                    "event_type": "join",
                    "timestamp": "2026-07-10T08:59:55Z",
                    "display_name": "Priya Sharma",
                    "email": "priya@sherlock.sh",
                },
                {
                    "participant_id": "int1",
                    "event_type": "speech",
                    "timestamp": "2026-07-10T09:00:10Z",
                    "speech_duration_seconds": 6,
                    "transcript": "Can you introduce yourself?",
                },
            ]
        },
    )
    assert ingest_response.status_code == 200
    payload = ingest_response.json()
    assert payload["top_candidate"]["participant_id"] == "cand"

    decision_response = client.get("/sessions/test-session/decision")
    assert decision_response.status_code == 200
    decision = decision_response.json()
    assert decision["top_candidate"]["participant_id"] == "cand"
    assert decision["status"] in {"identified", "leaning"}


def test_explanation_endpoint() -> None:
    client.post(
        "/sessions",
        json={
            "session_id": "explain-session",
            "candidate_name": "John Doe",
            "interviewer_names": ["Jane Smith"],
            "start_time": "2026-07-10T10:00:00Z",
        },
    )
    client.post(
        "/sessions/explain-session/events",
        json={
            "events": [
                {
                    "participant_id": "p1",
                    "event_type": "join",
                    "timestamp": "2026-07-10T10:00:01Z",
                    "display_name": "John D",
                }
            ]
        },
    )
    response = client.get("/sessions/explain-session/explanation")
    assert response.status_code == 200
    body = response.json()
    assert "summary" in body
    assert len(body["bullets"]) >= 1


def test_feedback_updates_learning_summary() -> None:
    before = store.calibration_summary()["session_count"]

    client.post(
        "/sessions",
        json={
            "session_id": "feedback-session",
            "candidate_name": "Aarav Mehta",
            "candidate_email": "aarav.mehta@gmail.com",
            "interviewer_names": ["Priya Sharma"],
            "start_time": "2026-07-10T11:00:00Z",
        },
    )
    client.post(
        "/sessions/feedback-session/events",
        json={
            "events": [
                {
                    "participant_id": "cand",
                    "event_type": "join",
                    "timestamp": "2026-07-10T11:00:03Z",
                    "display_name": "Aarav M",
                    "email": "aarav.mehta@gmail.com"
                },
                {
                    "participant_id": "cand",
                    "event_type": "speech",
                    "timestamp": "2026-07-10T11:00:10Z",
                    "speech_duration_seconds": 15,
                    "transcript": "I can walk you through the architecture I built."
                },
                {
                    "participant_id": "int1",
                    "event_type": "join",
                    "timestamp": "2026-07-10T10:59:58Z",
                    "display_name": "Priya Sharma"
                }
            ]
        },
    )
    feedback = client.post(
        "/sessions/feedback-session/feedback",
        json={"actual_candidate_participant_id": "cand"},
    )
    assert feedback.status_code == 200
    payload = feedback.json()
    assert payload["session_prediction_correct"] is True

    after = client.get("/learning/summary")
    assert after.status_code == 200
    assert after.json()["session_count"] == before + 1
