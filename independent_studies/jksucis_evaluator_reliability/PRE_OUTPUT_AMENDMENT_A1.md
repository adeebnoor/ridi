# Pre-output amendment A1 — LLM-EVAL-RELIABILITY (formerly LLM-EVAL-RELIABILITY-JKSU-v1)

**Timing:** written on 11 Dec 2026, before any complete model output of this study exists.
The September 2026 GPU jobs were canceled by the scheduler before any model finished its panel
(`CANCELED_PILOTS.md`, `PRE_OUTPUT_FIXED_BATCH_EXECUTION.md`). The author confirms, by committing this
file, that no response content, score, ranking or endpoint from any job of this study has been seen.

**Unchanged:** the frozen panel (1,000 items, SHA-256 `6f95c4ea…5be7`), the four pinned models and
revisions, the prompts, greedy decoding, seed 20260919, bfloat16, batch 8, the five evaluators E1–E5,
the primary endpoints P1–P3 and the 128-token arm, which stays the primary arm for P1–P3.
The Nature firewall (`../NATURE_FIREWALL.md`) is unchanged and still binding.

## A1.1 Target journal (not a scientific change)

Arabian Journal for Science and Engineering, Computer Engineering and Computer Science section,
instead of Journal of King Saud University – Computer and Information Sciences.

## A1.2 Added arm: generation budget

Every model also generates under **max_new_tokens = 1,024** (arm T1024), with byte-identical prompts,
the same batches and the same settings. Each record stores `output_tokens`, `ended_with_eos` and
`hit_token_cap` (cap reached without an end-of-sequence token) for both arms.

Reason, stated before outputs: in the author's earlier, separate study on four small models
(BBH, 256-token cap, not reused here), more than half of the responses of two models
ended mid-sentence, so evaluator disagreement there could not be separated from truncation.
A 128-token cap makes the same confound likely. The data of that earlier study are not used.

## A1.3 Added pre-declared hypotheses

**H1 — budget.** In arm T128, the share of items with evaluator disagreement whose response hit the
cap is reported per model; the evaluator score range (P3) is compared between T128 and T1024
per model × dataset (paired item bootstrap, 100,000 resamples).
Pre-declared reading: if truncated responses account for at least half of the disagreement items and
the range falls in T1024, the paper reports that evaluator sensitivity in this setting is mainly a
generation-budget artefact. If not, it reports that parser choice matters even for complete responses.
Both outcomes are reported.

**H2 — evaluator-robust order.** An evaluator is valid for a model pair when its unparsed rate is at
most 10% for both models (precondition fixed now). A pair is certified only when all valid evaluators
(at least two) give the same sign and each paired sign-flip test (20,000 permutations, equal dataset
weight) is significant after Holm correction across all pair × evaluator tests of that arm.
Reversals among valid evaluators and certified reversals are reported separately.
This replaces the lock's sentence "No family-wise error-control claim is made" for H2 only;
P1–P3 keep the lock's descriptive intervals.

## A1.4 Code

- Runner: `run_model_v2.py` (the locked runner plus the budget argument and the three record fields),
  SHA-256 `3f72029407135b4db38068336fd7335199ada777c106a173e390e29122bbc758`.
- Analysis: `analyze_v2.py`, SHA-256 `cc0a7ffd798681b251b9fda8e42e5a19245d15bc5b4d9d346cfa4832d1a64fdb`,
  tested on synthetic records only.

## A1.5 Relation to the author's other work (declared before outputs)

- *When Answer Extraction Reverses Model Comparisons* (co-authored, under review): archived biomedical outputs (MedQA, PubMedQA). This study uses none of those data,
  generates new outputs on general-domain benchmarks, and asks two questions that paper does not:
  whether the effect is caused by the generation budget (H1) and which comparisons survive every
  valid evaluator (H2). It will be cited and disclosed to the editor. "Reversals exist" is not
  claimed as a new finding.
- EDB / RIDI-Plus (drug-label staleness in DailyMed versus FDA labels): no shared data, models,
  endpoints or questions.
- Nature main (RIDI): excluded by the firewall.
