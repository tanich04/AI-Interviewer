# Sherlock Candidate Identification Prototype

This repository contains a working prototype for the Sherlock internship challenge: identify the interview candidate in real time using multiple weak signals instead of a single brittle rule.

The system fuses metadata, audio behavior, and video presence into a continuous confidence score for each participant. It is designed to stay useful even when names are wrong, devices are generic, or evidence is incomplete.

It also supports an optional OpenAI-backed enhancement layer for better utterance classification and more natural explanations.

## What this prototype does

- Starts an interview session with candidate metadata and known interviewer names.
- Accepts a live stream of participant events such as join, name changes, webcam updates, speech, face presence, and screen sharing.
- Recomputes per-participant confidence after every event.
- Returns a ranked candidate decision with evidence breakdowns and human-readable explanations.
- Handles uncertainty with explicit statuses: `identified`, `leaning`, `ambiguous`, and `insufficient_data`.
- Learns from confirmed outcomes through a feedback endpoint that recalibrates signal weights across interviews.

## Why this approach fits Sherlock

Sherlock needs candidate-only fraud detectors. The hard part is deciding who the candidate actually is in a noisy live call. This prototype uses a multi-signal strategy that is practical in production:

- Metadata signals: display name similarity, email alignment, known interviewer exclusion.
- Conversation signals: speaking share and question-vs-answer behavior.
- Video signals: webcam availability and face presence over time.
- Temporal signals: whether the participant joined near the scheduled start.
- Optional LLM enhancement: OpenAI can classify utterances and refine explanation text.

Each signal is weak on its own. Combined, they become much more reliable and much easier to explain.
When ground truth becomes available after an interview, the system can also update future signal weights instead of staying static forever.

## Architecture

![Architecture](architecture_diagram.svg)

Core flow:

1. Ingest live participant events.
2. Update participant state incrementally.
3. Score each participant across weighted evidence dimensions.
4. Produce a ranked decision and explanation.
5. Keep updating as more evidence arrives.
6. Recalibrate signal weights after confirmed outcomes.

## Repository layout

```text
.
├── architecture_diagram.svg
├── examples/demo_session.json
├── main.py
├── README.md
├── requirements.txt
├── src
│   ├── aggregator.py
│   ├── explainer.py
│   ├── main.py
│   ├── models.py
│   └── pipelines
│       ├── audio.py
│       ├── metadata.py
│       └── video.py
└── tests
    ├── test_api.py
    └── test_scoring.py
```

## Quick start

```bash
pip install -r requirements.txt
uvicorn src.main:app --reload
```

API docs will be available at `http://127.0.0.1:8000/docs`.

To run the local CLI demo:

```bash
python main.py
```

To run tests:

```bash
pytest
```

### Optional OpenAI enhancement

If you want stronger question-vs-answer classification and richer explanations, set:

```bash
OPENAI_API_KEY=your_key_here
OPENAI_MODEL=gpt-4o-mini
```

Without these environment variables, the system falls back to local deterministic heuristics.

## API walkthrough

### 1. Create a session

```http
POST /sessions
```

```json
{
  "session_id": "demo-session",
  "candidate_name": "Aarav Mehta",
  "candidate_email": "aarav.mehta@gmail.com",
  "interviewer_names": ["Priya Sharma", "Dev Khanna"],
  "start_time": "2026-07-10T09:00:00Z"
}
```

### 2. Stream participant events

```http
POST /sessions/demo-session/events
```

```json
{
  "events": [
    {
      "participant_id": "p2",
      "event_type": "join",
      "timestamp": "2026-07-10T09:00:15Z",
      "display_name": "MacBook Pro",
      "email": "aarav.mehta@gmail.com"
    },
    {
      "participant_id": "p2",
      "event_type": "speech",
      "timestamp": "2026-07-10T09:01:25Z",
      "speech_duration_seconds": 24,
      "transcript": "Sure, I am Aarav and I have been building data platforms for the last three years."
    }
  ]
}
```

### 3. Fetch the current decision

```http
GET /sessions/demo-session/decision
```

The response includes:

- Ranked participants
- Confidence for each participant
- Evidence breakdown by signal
- Timeline snapshots showing how the leader evolved over time
- Active learned weights currently being applied

### 4. Feed back the true candidate after the interview

```http
POST /sessions/demo-session/feedback
```

```json
{
  "actual_candidate_participant_id": "p2"
}
```

This lets the system learn from confirmed outcomes and update future signal weights.

### 5. Inspect learned calibration

```http
GET /learning/summary
```

## Scoring logic

The score is a weighted fusion of the following signals:

| Signal | Weight | Notes |
| --- | ---: | --- |
| Name match | 0.22 | Fuzzy match against the expected candidate name, including past display names. |
| Email match | 0.18 | Strongest metadata confirmation when available. |
| Interviewer exclusion | 0.16 | Reduces confidence if someone resembles a known interviewer. |
| Speaking share | 0.12 | Candidate tends to speak meaningfully during the interview. |
| Q/A pattern | 0.12 | Candidates answer more; interviewers ask more. |
| Face presence | 0.10 | Persistent video presence is a useful weak signal. |
| Webcam | 0.05 | Candidate often has webcam on, but not always. |
| Join timing | 0.03 | Joining near the scheduled time is mildly useful. |
| Screen share | 0.02 | Helpful in technical rounds, intentionally low weight. |

When `OPENAI_API_KEY` is present, transcript labeling can use an LLM first and fall back to heuristics if the API is unavailable.

The prototype avoids over-committing too early. Final session status is:

- `identified` when confidence is high and clearly ahead of the runner-up
- `leaning` when one participant leads but uncertainty remains
- `ambiguous` when the evidence is still too mixed
- `insufficient_data` when there is not enough signal yet

## Bonus-point coverage

| Bonus point | Status | How this repo covers it |
| --- | --- | --- |
| Use multiple weak signals | Implemented | Metadata, Q/A behavior, speaking share, face presence, webcam, join timing, screen share |
| Produce a confidence score | Implemented | Per-participant ranked confidence after every event |
| Explain why a participant was selected | Implemented | Evidence breakdown plus explanation endpoint |
| Continue learning as more interview data becomes available | Implemented in prototype form | Feedback endpoint recalibrates signal weights across confirmed sessions |
| Work in real time | Implemented | Event-driven ingestion with immediate rescoring |
| Gracefully handle uncertainty | Implemented | `identified`, `leaning`, `ambiguous`, `insufficient_data` |

## Demo scenario included

`examples/demo_session.json` simulates a meeting where:

- The candidate joins as `MacBook Pro`
- The candidate still has the correct email
- Two interviewers are present
- The candidate later renames to `Aarav M`
- The candidate answers questions, speaks the most, and shares screen

This demonstrates why Sherlock should rely on multiple weak signals rather than a single name match.

## Evaluation and edge cases

### Tested edge cases

- Candidate joins under a device name.
- Candidate changes display name mid-call.
- Multiple interviewers are present.
- Interviewer names are known and used as negative evidence.
- Candidate wins through email, speaking behavior, and video presence even with weak initial name evidence.

### Current limitations

- Transcript question detection is heuristic by default, with optional OpenAI-based classification.
- Video input is represented as event summaries instead of raw frame analysis.
- This version assumes one candidate per interview.
- Learned calibration is lightweight and signal-level, not a full trained model.

## What I would improve next

1. Expand the optional OpenAI layer into richer transcript reasoning and interviewer/candidate conversational modeling.
2. Plug in actual meeting connectors and media pipelines for Zoom, Teams, and Google Meet.
3. Upgrade lightweight calibration into a richer learned model using replayed historical interviews.
4. Use face embeddings or resume/profile photos when permissioned reference images exist.
5. Add explicit abstention routing when confidence stays low for too long.

## Suggested demo video structure

For the 5 to 10 minute walkthrough:

1. Explain the ambiguity problem and why single-rule systems fail.
2. Show the architecture diagram and scoring philosophy.
3. Run `python main.py` and explain the output.
4. Start the API locally and show `/docs`.
5. Walk through `examples/demo_session.json`.
6. End with trade-offs, failure modes, and what you would productionize next.
