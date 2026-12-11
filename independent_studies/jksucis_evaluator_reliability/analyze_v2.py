#!/usr/bin/env python3
"""LLM-EVAL-RELIABILITY-v1-A1 analysis (written and hashed before any output exists).

Input: a folder with <model>_t<128|1024>_records.jsonl from run_model_v2.py.
Output: results_A1.json and a short text report.

Analyses, all fixed in PRE_OUTPUT_AMENDMENT_A1.md:
  P1-P3  the original locked endpoints (strict reversal, conclusion instability, score range),
         reported per dataset and per arm, bootstrap 100,000, seed 20260919.
  H1     token budget: share of evaluator disagreement explained by truncated responses
         (hit_token_cap) and change of the evaluator range from the 128 to the 1,024 arm.
  H2     evaluator-robust order: a model pair is certified only when every evaluator that passes
         the validity precondition (unparsed <= 10% for both models) gives the same sign and the
         paired sign-flip test is significant after Holm control across all pair x evaluator tests
         of that arm; reversals among valid evaluators are reported separately.
Nothing is dropped after outputs are seen; every cell is reported.
"""
import json, sys, itertools, glob, os
import numpy as np

SEED = 20260919
NBOOT = 100_000
NPERM = 20_000
MAX_UNPARSED = 0.10
ALPHA = 0.05
EVALS = ["E1", "E2", "E3", "E4", "E5"]
DATASETS = ["arc_challenge", "openbookqa", "commonsenseqa", "bbh"]


def load(folder):
    recs = {}
    for p in sorted(glob.glob(os.path.join(folder, "*_t*_records.jsonl"))):
        model, arm = os.path.basename(p).rsplit("_records.jsonl", 1)[0].rsplit("_t", 1)
        rows = [json.loads(x) for x in open(p, encoding="utf-8") if x.strip()]
        assert len(rows) == 1000, (p, len(rows))
        recs[(model, int(arm))] = {(r["dataset"], r["item_id"]): r for r in rows}
    return recs


def mat(recs, model, arm, ev, ds=None, what="correct"):
    rr = recs[(model, arm)]
    keys = sorted(k for k in rr if ds is None or k[0] == ds)
    if what == "correct":
        return keys, np.array([float(rr[k]["correct"][ev]) for k in keys])
    return keys, np.array([float(rr[k]["parsed"][ev] is None) for k in keys])


def equal_weight_diff(recs, a, b, arm, ev):
    """item-level difference vectors per dataset (equal dataset weight)."""
    out = []
    for ds in DATASETS:
        _, xa = mat(recs, a, arm, ev, ds)
        _, xb = mat(recs, b, arm, ev, ds)
        out.append(xa - xb)
    return out


def boot_ci(arrs, rng):
    est = np.mean([x.mean() for x in arrs])
    bs = np.zeros(NBOOT)
    for x in arrs:
        for s in range(0, NBOOT, 10_000):
            idx = rng.integers(0, len(x), size=(min(10_000, NBOOT - s), len(x)))
            bs[s:s + idx.shape[0]] += x[idx].mean(1) / len(arrs)
    lo, hi = np.quantile(bs, [0.025, 0.975])
    return float(est), float(lo), float(hi)


def signflip_p(arrs, rng):
    obs = np.mean([x.mean() for x in arrs])
    perm = np.zeros(NPERM)
    for x in arrs:
        perm += (rng.choice([-1.0, 1.0], size=(NPERM, len(x))) * x).mean(1) / len(arrs)
    return float((1 + np.sum(np.abs(perm) >= abs(obs) - 1e-12)) / (NPERM + 1))


def holm(ps):
    order = np.argsort(ps)
    m = len(ps)
    adj = np.empty(m)
    run = 0.0
    for rank, i in enumerate(order):
        run = max(run, (m - rank) * ps[i])
        adj[i] = min(run, 1.0)
    return adj


def analyse_arm(recs, arm, rng):
    models = sorted({m for m, a in recs if a == arm})
    res = {"arm": arm, "models": models}
    # validity and accuracy
    unp = {m: {e: float(mat(recs, m, arm, e, what="unparsed")[1].mean()) for e in EVALS} for m in models}
    acc = {m: {e: float(np.mean([mat(recs, m, arm, e, ds)[1].mean() for ds in DATASETS])) for e in EVALS} for m in models}
    cap = {m: float(np.mean([recs[(m, arm)][k]["hit_token_cap"] for k in recs[(m, arm)]])) for m in models}
    res.update(unparsed=unp, accuracy_equal_weight=acc, hit_cap_rate=cap)
    res["score_range"] = {m: max(acc[m].values()) - min(acc[m].values()) for m in models}
    # P1/P2 per pair and evaluator
    tests, pairs = [], []
    for a, b in itertools.combinations(models, 2):
        row = {"a": a, "b": b, "by_eval": {}}
        for e in EVALS:
            arrs = equal_weight_diff(recs, a, b, arm, e)
            est, lo, hi = boot_ci(arrs, rng)
            p = signflip_p(arrs, rng)
            valid = unp[a][e] <= MAX_UNPARSED and unp[b][e] <= MAX_UNPARSED
            row["by_eval"][e] = {"diff": est, "lo": lo, "hi": hi, "p": p, "valid": valid}
            tests.append((a, b, e, p))
        signs = {np.sign(v["diff"]) for v in row["by_eval"].values()} - {0}
        excl = {e: (v["lo"] > 0 or v["hi"] < 0) for e, v in row["by_eval"].items()}
        row["P1_strict_reversal_any"] = len(signs) == 2
        row["P2_conclusion_instability"] = len(set(excl.values())) == 2 or row["P1_strict_reversal_any"] and any(excl.values())
        pairs.append(row)
    adj = holm(np.array([t[3] for t in tests]))
    for (a, b, e, _), q in zip(tests, adj):
        next(r for r in pairs if r["a"] == a and r["b"] == b)["by_eval"][e]["p_holm"] = float(q)
    for r in pairs:
        valid = {e: v for e, v in r["by_eval"].items() if v["valid"]}
        vs = {np.sign(v["diff"]) for v in valid.values()} - {0}
        r["valid_evaluators"] = sorted(valid)
        r["H2_certified"] = bool(len(valid) >= 2 and len(vs) == 1 and all(v["p_holm"] < ALPHA for v in valid.values()))
        r["H2_reversal_among_valid"] = len(vs) == 2
        r["H2_certified_reversal"] = bool(
            any(v["diff"] > 0 and v["p_holm"] < ALPHA for v in valid.values())
            and any(v["diff"] < 0 and v["p_holm"] < ALPHA for v in valid.values()))
    res["pairs"] = pairs
    res["summary"] = {k: int(sum(r[k] for r in pairs)) for k in
                      ["P1_strict_reversal_any", "P2_conclusion_instability", "H2_certified",
                       "H2_reversal_among_valid", "H2_certified_reversal"]}
    res["summary"]["n_pairs"] = len(pairs)
    res["summary"]["pairs_with_fewer_than_2_valid_evaluators"] = int(sum(len(r["valid_evaluators"]) < 2 for r in pairs))
    return res


def budget(recs):
    """H1: is evaluator disagreement mainly a truncation artefact?"""
    out = {}
    for m in sorted({m for m, _ in recs}):
        if (m, 128) not in recs or (m, 1024) not in recs:
            continue
        r = recs[(m, 128)]
        dis = [k for k in r if len({r[k]["correct"][e] for e in EVALS}) > 1]
        capped = [k for k in dis if r[k]["hit_token_cap"]]
        out[m] = {"items_with_evaluator_disagreement_t128": len(dis),
                  "of_which_truncated_t128": len(capped),
                  "share_truncated": (len(capped) / len(dis)) if dis else None}
        r2 = recs[(m, 1024)]
        dis2 = [k for k in r2 if len({r2[k]["correct"][e] for e in EVALS}) > 1]
        out[m]["items_with_evaluator_disagreement_t1024"] = len(dis2)
        out[m]["hit_cap_t1024"] = int(sum(r2[k]["hit_token_cap"] for k in r2))
    return out


def main():
    folder, out = sys.argv[1], sys.argv[2]
    recs = load(folder)
    rng = np.random.default_rng(SEED)
    res = {"study": "LLM-EVAL-RELIABILITY-v1-A1", "settings": {"seed": SEED, "n_boot": NBOOT, "n_perm": NPERM,
           "max_unparsed": MAX_UNPARSED, "alpha": ALPHA},
           "arms": {str(a): analyse_arm(recs, a, rng) for a in sorted({a for _, a in recs})},
           "H1_budget": budget(recs)}
    json.dump(res, open(out, "w"), indent=1)
    for a, r in res["arms"].items():
        print(f"arm {a}: {r['summary']}")
        for m in r["models"]:
            print(f"  {m}: cap {r['hit_cap_rate'][m]:.3f} range {r['score_range'][m]:.3f} unparsed {r['unparsed'][m]}")
    print("H1", json.dumps(res["H1_budget"]))


if __name__ == "__main__":
    main()
