# Demo Video Script

## 1. Problem framing

Sherlock's detectors must follow the candidate, not the interviewer. In live meetings that is surprisingly hard because the candidate can join as `MacBook Pro`, use the wrong name, rename themselves mid-call, or appear alongside multiple interviewers and observers.

## 2. Core idea

This prototype does not trust one signal. It combines multiple weak signals:

- Name similarity
- Email alignment
- Interviewer-name exclusion
- Speaking share
- Question-versus-answer behavior
- Face presence
- Webcam and screen-sharing events
- Join timing

## 3. Architecture walkthrough

Show `architecture_diagram.svg` and explain:

1. Event ingestion from meeting infrastructure
2. Metadata, audio, and video pipelines
3. Weighted evidence fusion
4. Continuous confidence updates
5. Human-readable explanations

## 4. Live demo

Run:

```bash
python main.py
```

Explain that the candidate initially joins as `MacBook Pro`, then becomes `Aarav M`, and still wins because the system uses email, speaking behavior, and face presence.

## 5. API demo

Run:

```bash
uvicorn src.main:app --reload
```

Open `/docs` and show:

- `POST /sessions`
- `POST /sessions/{session_id}/events`
- `GET /sessions/{session_id}/decision`
- `GET /sessions/{session_id}/explanation`
- `POST /sessions/{session_id}/feedback`
- `GET /learning/summary`
- `POST /demo/run`

## 6. Learning story

Show that after the interview ends, a reviewer or downstream system can confirm the true candidate. The prototype uses that confirmation to recalibrate which signals deserve more weight in future interviews.

## 7. Trade-offs

- Eventized inputs let us prove the decision logic quickly.
- Heuristic transcript classification keeps the prototype lightweight.
- In production, I would replace these heuristics with real streaming ASR, diarization, and calibration.

## 8. What I would improve next

1. Train confidence weights on historical interview replays.
2. Add meeting-platform connectors.
3. Integrate actual face embeddings and diarization where permissioned.
4. Add abstention and analyst review workflows for low-confidence cases.
