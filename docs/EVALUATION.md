# Evaluation

## How I tested the prototype

- Unit-tested the scoring engine with a candidate-vs-interviewer scenario.
- Exercised the HTTP API with session creation, event ingestion, decision retrieval, and explanation retrieval.
- Exercised the feedback loop that confirms the real candidate and updates learned calibration for future sessions.
- Included a realistic demo session where the candidate joins with a generic device name and later renames themselves.

## Edge cases covered

- Candidate name is missing or generic at join time.
- Known interviewer names must not be mistaken for the candidate.
- Confidence should improve as more events arrive.
- Candidate can still be identified through email, conversation behavior, and video presence.

## Accuracy discussion

This prototype is rule-weighted rather than trained on a labeled historical dataset, so the current notion of accuracy is qualitative and scenario-based. It demonstrates the right production behavior:

- Do not rely on one brittle rule.
- Update beliefs over time.
- Explain the decision.
- Stay uncertain when evidence is weak.
- Learn from confirmed outcomes instead of keeping static weights forever.

## Limitations

- No raw media processing; input is eventized for speed of prototyping.
- Calibration is lightweight and online, not trained from a large historical corpus.
- Transcript classification is heuristic.
- No identity reference photo matching.

## Next evaluation steps

1. Build a labeled replay dataset from past interviews.
2. Track top-1 identification accuracy at 30s, 60s, and interview end.
3. Measure confidence calibration with reliability curves.
4. Measure abstention quality when the model should stay uncertain.
