# Evaluation sets (spec mục 4.6.5)

Saved supermarket content review (2026-10-26, no new model calls):
[50 verdicts with evidence](results/supermarket_manual_review_final_20261026.md)
and [RAG review/remediation](../../docs/SUPERMARKET_CONTENT_AND_RAG_REVIEW_20261026.md).
The savedv5 run has10 provisional passes,12 partial,10 material-source issues,
10 clarification-only and8 withheld. These are manual source-bound judgments,
not currentv7 accuracy or an independent legal benchmark. Reproduce technical
evidence via `scripts.audit_supermarket_saved_answers` and render the authored
verdicts via `scripts.render_supermarket_review`; both avoid paid model calls.

Current supermarket work (2026-10-26): `supermarket_qa.v1.json` contains 50 retail
regression candidates with review criteria, not a second independent legal gold set.
`run_supermarket` defaults to a read-only source-family preflight (no model fees):

```powershell
.\.venv\Scripts\python.exe -m tests.eval.run_supermarket --output tests/eval/results/NEW_PREFLIGHT.json
```

`--run-live` explicitly calls the billed local API; use `--ids retail_001,retail_023`
and optionally `--max-recorded-cost-usd 0.30` for a focused check. The recorded-cost
limit is checked after each case, not a hard invoice cap. Output must be a new path.
Each response and trace is checkpointed; billing/read failures stop further calls.
The historical [50-case responses](results/supermarket_live_50_v5_20261026.md) retain
known defects; status `answered` does not prove correctness. Current implementation,
tests and limits: [Task 1 progress](../../docs/TASK1_SUPERMARKET_PROGRESS_20261026.md).

Latest free fixes: [offline regression report](artifacts/OFFLINE_FIXES_REPORT_20261024.md).
Date-scoped reference metrics retain legacy gold/scores, and paired modes must bind the same policy.
`python -m tests.eval.reference_policy --source SAVED --output NEW` reads metadata and rescores saved answers;
`python -m tests.eval.replay_applicability --source SAVED --output NEW` validates saved drafts without model clients.
The two dev retrieval regressions and saved-answer guards are verified locally; 554 tests pass.
These are not new answer-quality/JEV results. Prepared protocol: `paired_protocol_offline_fixes_final_20261024.json`.

Latest status: [baseline and JEV report](artifacts/EVALUATION_REPORT.md). The live 25-question dev baseline
is captured; RAGAS-style judging is partial (6/13 eligible answers, 7 provider failures). JEV code is
implemented and disabled by default. It reuses `OPENROUTER_API_KEY` through `https://openrouter.ai/api`
with pinned `jev-1.14`; no separate TypeSafe key is needed. One gateway smoke preceded the user's pause;
no quality comparison has run. Mock tests do not establish JEV quality.

**The full paid baseline/JEV comparison and offline judging remain deferred.** Later authorized local
chat/regression calls are tracked separately, including the supermarket artifacts above. See the
[unexecuted measurement plan and estimates](artifacts/MEASUREMENT_PLAN_OPENROUTER_20261024.md).
`run_eval --mode baseline|jev --split all --tag NEW --ragas` supports the full 50-question comparison;
both modes must share source/corpus/model/prompt, with separate tags. This comparison is descriptive
on consumed data. `--judge-source` judges saved answers/context without regenerating them;
`--resume-judge-from` preserves successful verdicts and failure history. `paired_report` checks matching
controls and full judging coverage before writing a free report. RAGAS-style Gemini judging stays outside chat.
`run_holdout`/`holdout_gate` accept the same mode for separately reviewed and bound datasets. Provider failure
or unknown cost stops before the next question; unknown charges are not reported as zero, and budget
thresholds are not hard invoice caps.

The completed [offline audit](artifacts/OFFLINE_AUDIT_REPORT_20261024.md) reads saved answers and the
existing corpus, then diagnoses dev retrieval using cached intent/rewrite and local models. Reproduction
commands use `scripts/audit_offline_qa.py` and `scripts/diagnose_local_retrieval.py`; they do not rebuild
chunks, ingest documents or update metadata. These diagnostics are separate from answer-quality scores.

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

## Contract v3 and reproducible prompt comparison (2026-10-21)

That historical phase used `answer_with_citation.v3` and `citation_support.v2`. Historical answer templates v1/v2 remain unchanged;
the checker contract is now stricter for every answer version. Old scores cannot be used as v3 results.

Follow-up text is rendered from `missing_field`; new outcomes store the actual `clarification_text`.
`ambiguous_clarified` still counts status only. Review the text using [CLARIFICATION_RUBRIC.md](CLARIFICATION_RUBRIC.md).
Golden labels and the locked test set were not changed.

Replay results now include a manifest with prompt text, hashes of source/data/frozen input and selected non-secret
settings. Resuming old files without a matching manifest fails before model calls. Use a new `--tag`.
Current tooling never overwrites frozen inputs; use a new `--context-tag` instead of the removed `--replace-frozen`.

The following evaluation commands call real models; they were **not run** as part of this implementation:

```powershell
# Reuse existing frozen dev inputs; choose a new tag for the v3 checker contract.
uv run --no-sync python -m tests.eval.compare_prompts --models openai/gpt-4.1 --versions v1,v3 --split dev --tag v3_contract_20261021 --budget 0.5
```

The budget is a stop-before-next-question threshold, not a hard cap on an in-flight request. Do not overwrite
historical artifacts to compare new code. Confirm model quality separately from passing local tests.

## Offline content review of the saved GPT-4.1 test run (2026-10-23)

The existing `compare_prompts_test_gpt41_test.json` run was reviewed question by question without new model calls.
Read [the full review](results/review_gpt41_test_20261023.md); the corresponding JSON stores the qualitative
judgements, reviewer identity and evidence. This is a post-hoc LLM-assisted review, pending tax-expert validation.
It preserves the original scores, results, golden dataset and frozen contexts.

Verify the input hashes, coverage and numerical metrics locally:

```powershell
.venv/Scripts/python.exe -m tests.eval.audit_saved_run --review tests/eval/results/review_gpt41_test_20261023.json
```

This command is read-only and does not connect to providers or the database. Add `--source-snapshot <ai-before.zip>`
to verify the archived pre-refactor source. `--write-reports` explicitly writes derived audit JSON/Markdown;
existing differing reports are refused. Qualitative judgements are read from the review, not regenerated by the script.

The reported 4.7-second latency is a frozen-context replay measurement. The 0.27914 USD is the recorded sum of
answer/checker and other live LLM calls during that replay; it excludes freezing. Quote matches and document hits
do not establish substantive correctness: three high-confidence wrong conclusions were found in the saved test run.
Use a new holdout for future evaluations after inspecting these test answers.

## Amendment context and provenance correction (2026-10-23)

That amendment-context phase used answer v3 and support v4, intent/rewrite v2, clarify v2 and missing-info v1.
`current_prompt_versions()` is shared by workflow construction and manifest creation. New manifests embed
all those templates, retrieval/embedding/reranker settings and frozen metadata. Outcomes now retain actual
`caveats` text. Historical manifests, outcomes and frozen files are preserved with their original limitations.

Future freeze/full-graph scripts instantiate the configured reranker. A context that fails legal closure stays
insufficient on replay; retrieval failures abort freezing. Each prompt replay receives its own immutable
prompt configuration. Resume still requires an identical manifest before paid calls.

As of the conditional-conclusion fix on 2026-10-24, runtime defaults are answer v4 and support v5.
The checker can return source-backed `unresolved_conditions`; the workflow retries once, then asks a
code-rendered question for a single missing field or withholds a conclusion whose decisive conditions
remain unresolved. `performance_status` asks about delivery/service completion rather than invoice date.
Historical prompt files/results remain unchanged. The 411 passing tests use fake LLM outputs: they verify
workflow behavior, not GPT-4.1's semantic detection or improved holdout accuracy. A new evaluation must
record both answer and checker versions; selecting answer v3 with the current checker is not the old baseline.

For development work only, the updated CLI supports new snapshot names:

```powershell
# These commands spend credits; not run during implementation.
.venv/Scripts/python.exe -m tests.eval.compare_prompts --freeze --split dev --context-tag legal_closure_v1
.venv/Scripts/python.exe -m tests.eval.compare_prompts --split dev --context-tag legal_closure_v1 --models openai/gpt-4.1 --versions v3 --tag legal_closure_v1 --budget 0.5
```

Do not rerun the consumed old test to claim generalization. [Holdout v2 protocol](HOLDOUT_V2_PROTOCOL.md)
fixes a 32-question collection plan and reporting rubric. `holdout_gate.py` checks reviewed input completeness,
exact normalized overlap and writes an exclusive source/data lock offline. It does not certify legal correctness,
reviewer identity or semantic independence. No independently reviewed v2 dataset or new quality result exists yet.

## Holdout v2 runner and review candidates (2026-10-24)

The [32-row draft review sheet](HOLDOUT_V2_REVIEW_20261024.md) and
`holdout_v2_candidates_20261024.jsonl` are ready for independent review. All rows
remain `draft`; reference answers are proposals, not expert-approved labels.
The code author prepared them while runtime/prompts stayed unchanged. Lexical
screening finds no exact old-query/ID reuse and no old reference-chunk overlap;
that does not establish semantic independence. See `holdout_v2_candidate_audit_20261024.json`.

`run_holdout.py` accepts a separate reviewed dataset and lock. The lock binds data,
all runtime/evaluation Python source, prompt files, protocol and non-secret settings.
Category counts, temporal families, response flags and evidence/review fields are checked.
Default validation uses no providers or database; `--preflight` only reads the corpus.
Unreviewed rows or changed locks cannot reach provider construction.

The live runner stores raw/ranked/expanded chunks, trace events, failures and caveats;
it checks corpus content, vectors, dates, statuses and relations before/after the run.
Costs are recorded trace estimates. Latency covers the question graph including retrieval,
excluding run preflight and provider construction. Automatic metrics leave content review pending.
The execution ledger prevents accidental repeat passes using the same lock; `--resume`
fills only missing IDs and retains operational failures. Interrupted in-flight attempts,
active leases and corpus changes require investigation rather than automatic repetition.

After independent review, write a **new** reviewed JSONL; do not mark drafts approved
just to bypass the gate. Commands from `AI_service`:

```powershell
# Offline screening of the existing draft; does not grant approval.
.venv/Scripts/python.exe -X utf8 -m tests.eval.candidate_audit --dataset tests/eval/holdout_v2_candidates_20261024.jsonl
# Only after independent review (replace filenames with real reviewed files).
.venv/Scripts/python.exe -X utf8 -m tests.eval.holdout_gate --dataset reviewed-v2.jsonl --lock reviewed-v2.lock.json
.venv/Scripts/python.exe -X utf8 -m tests.eval.run_holdout --dataset reviewed-v2.jsonl --lock reviewed-v2.lock.json --output reviewed-v2.run.json --preflight
# This command calls paid models; it was not run during preparation.
.venv/Scripts/python.exe -X utf8 -m tests.eval.run_holdout --dataset reviewed-v2.jsonl --lock reviewed-v2.lock.json --output reviewed-v2.run.json --model openai/gpt-4.1 --budget 0.5 --run
```

Budget is a stop-before-next-question threshold, not a hard cap on provider billing.
The current draft-reference audit (`holdout_v2_preflight_20261024.json`) verifies that
reference IDs exist and demonstrates rejection of unapproved data; it is not an approved
holdout run. No new model-quality score exists. Historical results and preparation snapshots
remain unchanged.

### Local API spot checks with Vietnamese inputs

Use UTF-8 case files instead of embedding Vietnamese Python literals in a
PowerShell pipeline. `PYTHONIOENCODING` alone fixes output, not text already
damaged on the way into stdin. The spot-check runner rejects common encoding
damage, stores the exact request/hash, checkpoints each response before printing,
and never retries a POST after a display failure. Review expected points offline;
they are not part of the API request.

```powershell
# Offline preparation; no provider calls. Use a new output filename every run.
.venv/Scripts/python.exe -m tests.eval.chat_spotcheck --cases tests/eval/cit_2025_spotcheck.json --ids cit25_rate_30bn cit25_sci_fund_cap --on-date 2026-10-27 --out docs/verification/cit-prepared-new.json
# Append --live only for an authorized paid API run with the local BE already ready.
```

The earlier `CIT_2025_SPOTCHECK_20261027.json` contains corrupted input and is
excluded from clean-input quality scores. See
`docs/CIT_2025_FAILURE_ANALYSIS_20261027.md` for the corrected measurements,
intermediate failures and remaining limitations.
