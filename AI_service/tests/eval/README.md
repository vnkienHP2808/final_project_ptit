# Evaluation sets (spec mục 4.6.5)

`golden_qa.jsonl` — one JSON object per line:

| Field | Meaning |
|---|---|
| `id` | stable identifier |
| `question` | question asked through `POST /ai/chat` |
| `expected_document` | document number that must be cited (null when the answer must be a refusal) |
| `expected_path` | prefix of the cited structure path, e.g. `Điều 3` (null for refusals) |
| `must_refuse` | true when the corpus has no basis: the service must ask for clarification or state insufficiency |

`golden_qa.jsonl` now holds the 50-question thesis set built by `build_golden_proposed.py` from the real corpus
(20 single_clause, 8 multi_hop, 8 temporal_validity, 8 out_of_scope, 6 ambiguous). Its rows carry richer fields
(`query`, `as_of_date`, `expected_doc`, `expected_path`, `secondary_docs/paths`, `reference_answer`,
`needs_clarification`, `source_chunk_ids`); `run_eval.load_items` maps them to the fields above and treats
`needs_clarification` as an expected refusal/clarification. Provenance: drafts generated semi-automatically, screened,
then reviewed by hand (see `GOLDEN_PROPOSED_REVIEW.md`).

Run against a running API + worker with the documents already ingested:

```powershell
uv run python -m tests.eval.run_eval --base-url http://localhost:8000 --file tests/eval/golden_qa.jsonl
```

Metrics: citation accuracy (answerable questions whose citations include the expected document and path),
refusal accuracy (unanswerable questions that are refused), mean latency, and needs-expert rate.
Evaluation calls real models; it is never part of `pytest`. Labelled products for the tax-alert flow and
forecast backtest fixtures will be added here with flows 2 and 3.
