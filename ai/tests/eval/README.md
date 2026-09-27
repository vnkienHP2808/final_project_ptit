# Evaluation sets (spec mục 4.6.5)

`golden_qa.jsonl` — one JSON object per line:

| Field | Meaning |
|---|---|
| `id` | stable identifier |
| `question` | question asked through `POST /ai/chat` |
| `expected_document` | document number that must be cited (null when the answer must be a refusal) |
| `expected_path` | prefix of the cited structure path, e.g. `Điều 3` (null for refusals) |
| `must_refuse` | true when the corpus has no basis: the service must ask for clarification or state insufficiency |

The five items shipped here target the fictional fixture `tests/fixtures/sample_thong_tu.txt` and only show the
format. The thesis set (50 questions, 10 of them outside the corpus) must be written against the real tax
documents that are ingested.

Run against a running API + worker with the documents already ingested:

```powershell
uv run python -m tests.eval.run_eval --base-url http://localhost:8000 --file tests/eval/golden_qa.jsonl
```

Metrics: citation accuracy (answerable questions whose citations include the expected document and path),
refusal accuracy (unanswerable questions that are refused), mean latency, and needs-expert rate.
Evaluation calls real models; it is never part of `pytest`. Labelled products for the tax-alert flow and
forecast backtest fixtures will be added here with flows 2 and 3.
