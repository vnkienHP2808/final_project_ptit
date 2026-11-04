# Holdout v2: protocol fixed before collecting new questions

Status: **32 candidate questions prepared on 2026-10-24; none independently approved, no quality run yet**.
The previous 50-question set and all saved test outputs are consumed evidence.
They may guide regression fixes but cannot substantiate an unseen-test claim.

## Collection and review

Prepare 32 questions after freezing the implementation. Use an independent
reviewer who has not used the new questions to change code/prompts. The code
author can explain the system but must not tune against this holdout.

| Group | Count | Required coverage |
|---|---:|---|
| Direct rule application | 6 | At least 3 different tax/administration topics |
| Amendment and temporal applicability | 8 | 4 paired before/after scenarios; transitional rules and a future amendment |
| Multiple sources and exceptions | 6 | Conditions that change the conclusion; complete reference evidence |
| Missing user facts | 4 | Named missing field; at least two materially different legal outcomes |
| Insufficient corpus evidence | 4 | Missing basis distinguished from missing user facts |
| Out of scope | 4 | Adjacent and unrelated topics |

Keep paired questions in the same family; report uncertainty by family as well
as by question. Reject renamed IDs or paraphrases of any previous dev/test
question. The offline gate detects exact normalized duplicates only; the reviewer
must separately attest to semantic independence. Add no old test answer to prompts.

For each row retain the original golden schema plus `family_id`,
`review_status: "approved"`, `reviewer`, `reviewed_at`,
`independence_reviewed: true`, `evidence_reviewed: true`. Keep source chunk IDs,
verbatim excerpts, document/article identifiers, applicability date and the full
answer rubric, including exceptions and acceptable abstention. For ambiguous rows,
record `expected_missing_field`; for refusals record the intended reason.

References must be checked against authoritative originals and corpus validity
metadata. Codex's prior qualitative review is not tax-expert validation. In
particular, missing amendment edges cannot be repaired merely by graph traversal.

## Lock and run

1. Finish regression checks and freeze code/prompt/config hashes.
2. Independently collect/review the 32 rows without tuning the implementation.
3. Run the local gate below; it writes an exclusive lock binding input and code.
   It does not certify reviewer identity or legal correctness.
4. Use `run_holdout.py` with the new dataset/lock/output. It verifies the current
   data/source/protocol/settings lock before provider construction and binds a
   read-only corpus fingerprint to the run. Historical runners still target
   `golden_qa.jsonl` and **must not be presented as a holdout-v2 run**.
5. Run the chosen GPT-4.1 configuration once through live retrieval, recording full
   latency, costs, caveats, traces, retrieved/expanded chunks and terminal failures.
   A separate frozen replay can isolate generation, with its costs/timing identified.
6. Evaluate and publish all 32 outcomes, including failures and abstentions. Do not
   repair prompts and rerun the same holdout as if it were unseen. Failed holdout
   cases become regression data for a later release and require another holdout.

```powershell
# Offline only; paths deliberately refer to the independently prepared file.
.venv/Scripts/python.exe -X utf8 -m tests.eval.holdout_gate --dataset <reviewed-v2.jsonl> --lock <new-v2-lock.json>
# Default: offline verification only, no provider/database access.
.venv/Scripts/python.exe -X utf8 -m tests.eval.run_holdout --dataset <reviewed-v2.jsonl> --lock <new-v2-lock.json> --output <new-run.json>
# Add --preflight for a read-only corpus check. Add --run to spend credits.
```

The runner records raw/ranked/expanded passages, terminal failures, actual caveats
and trace events. Its budget stops before the next question; an in-flight request
can exceed that threshold. Costs are trace estimates, not verified provider billing.
A ledger bound to the lock/output/model prevents accidental second passes.
`--resume` fills missing IDs only, preserving failed outcomes; an interrupted
in-flight question or stale active lease requires investigation, not an automatic retry.
Do not delete/copy/reset the lock/ledger to rerun a seen holdout. If corpus fingerprints
differ before/after, the saved run cannot establish a stable-corpus comparison.

The draft pack and its evidence/reference answers were prepared by the code author
(Codex) with runtime code unchanged. They are review candidates, not independently
validated labels. An independent reviewer must check scope, evidence, dates,
future-law questions, missing-source cases and semantic overlap before approving.
Candidate collection must not be used to tune runtime behavior and then call this
same set unseen. No human approval is fabricated by the offline tooling.

## Fixed reporting rubric

- Content: correct with applicable complete basis / correct main conclusion with
  weak basis / partial / incorrect / appropriate clarification / safe abstention /
  correct scope refusal. Preserve a short per-question explanation.
- Primary: substantively correct and supported conclusions / answerable questions;
  wrong high-confidence conclusions; answer coverage; correct abstention/clarification.
  Treat confidence >= 0.8 as high before observing outputs.
- Secondary: expected-document and article hits, complete-source coverage, quote
  matches, operational failures, expert-routing, mean/p95 latency and total cost.
  None of these secondary metrics substitutes for content correctness.
- Report denominators explicitly and confidence intervals; with 32 cases avoid
  broad claims of production reliability. Record reviewer identity and unresolved
  legal disagreements, and distinguish observed measurements from estimates.
