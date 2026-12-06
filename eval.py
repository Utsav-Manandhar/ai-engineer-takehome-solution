#!/usr/bin/env python3
"""Eval harness: run an engine over conversations.jsonl, then score it.

    python eval.py --engine baseline            # the 5-call baseline (Sonnet 5.5), unmodified code
    python eval.py --engine new                 # one Haiku call, whole KB in a cached prefix
    python eval.py --engine new-bm25            # one Haiku call, BM25 top-6 docs
    python eval.py --engine new --rescore       # re-score saved outputs, no engine calls
    python eval.py --compare                    # results/comparison.md from all saved reports

Outputs: results/<engine>_eval_outputs.jsonl (raw), results/<engine>_report.json (metrics),
scored against both the original labels and conversations.corrected.jsonl.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import statistics
import threading
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import extract

ROOT = Path(__file__).parent
RESULTS = ROOT / "results"
LABEL_SETS = {"original": ROOT / "conversations.jsonl", "corrected": ROOT / "conversations.corrected.jsonl"}
KEY_TAGS = ["negative-fact", "kb-gap", "prompt-injection", "long-table", "echo-trap", "ambiguous-number",
            "phone-in-words", "devanagari-digits", "lead-capture", "no-question"]


def load_env() -> None:
    p = ROOT / ".env"
    if p.exists():
        for line in p.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                if v.strip():
                    os.environ.setdefault(k.strip(), v.strip().strip('"'))


def make_client():
    import anthropic

    return anthropic.Anthropic(max_retries=4)


def load(path: Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


# ---------------------------------------------------------------- engines

class _Recorder:
    """Wraps the SDK client the baseline uses: records per-call usage, attributed to a step
    by which baseline prompt template the call used. Drops `temperature`, which Sonnet 5.5
    rejects with a 400 (the only behavioural change to the baseline)."""

    STEPS = [("You are a data extraction", "extract"), ("What language", "detect_language"),
             ("You are a helpful customer", "reply"), ("Rewrite the reply", "shorten"), ("Translate the reply", "translate")]

    def __init__(self, client):
        self._client, self.local = client, threading.local()
        self.messages = self

    def create(self, **kw):
        from engine import cost_usd, usage_dict

        kw.pop("temperature", None)
        prompt = kw["messages"][0]["content"]
        step = next((s for p, s in self.STEPS if prompt.startswith(p)), "other")
        t = time.perf_counter()
        resp = self._client.messages.create(**kw)
        u = usage_dict(resp)
        self.local.calls.append({"step": step, "ms": round((time.perf_counter() - t) * 1000, 1), "tokens": u,
                                 "cost_usd": cost_usd(kw["model"], u)})
        return resp


def run_baseline(records, workers):
    import baseline

    provider = baseline.Provider()
    rec = _Recorder(provider._client)
    provider._client = rec
    kb = baseline.load_kb()

    def one(r):
        rec.local.calls = []
        conv = baseline.Conversation(history=list(r.get("history") or []))
        out = baseline.handle_message(provider, kb, conv, r["message"])
        steps = defaultdict(lambda: {"calls": 0, "ms": 0.0, "tokens": defaultdict(int), "cost_usd": 0.0})
        for c in rec.local.calls:
            s = steps[c["step"]]
            s["calls"] += 1
            s["ms"] += c["ms"]
            s["cost_usd"] += c["cost_usd"]
            for k, v in c["tokens"].items():
                s["tokens"][k] += v
        steps["retrieve"] = {"calls": 0}
        out["steps"] = json.loads(json.dumps(steps))
        out["context"] = "\n\n".join(baseline.retrieve(r["message"], kb)) or "(no documents matched)"
        out["retrieved"] = [h[1:].split("#")[0] for h in out["retrieved"]]
        out["model"] = provider.model
        return out

    return _run(records, one, workers)


def run_new(records, workers, mode):
    from engine import Engine

    eng = Engine(make_client(), mode=mode)
    if mode == "full":  # write the KB prefix to the cache once; its cost is one-off, not per message
        warm = eng.handle("hello", [])["steps"]["reply"]
        (RESULTS / "new_oneoff.json").write_text(json.dumps(warm, indent=1), encoding="utf-8")
    return _run(records, lambda r: eng.handle(r["message"], r.get("history") or []), workers)


def _run(records, fn, workers):
    def wrapped(r):
        out = fn(r)
        out["id"] = r["id"]
        print(f"  {r['id']} calls={out['provider_calls']} {out['latency_s']}s", flush=True)
        return out

    with ThreadPoolExecutor(workers) as ex:
        return list(ex.map(wrapped, records))


# ---------------------------------------------------------------- scoring

def _norm_phone(v):
    d = re.sub(r"\D", "", str(v or "").translate(str.maketrans("०१२३४५६७८९", "0123456789")))
    return d or None


def _norm(field, v):
    if v in (None, "", "null", "None"):
        return None
    if field == "phone":
        return _norm_phone(v)
    return " ".join(str(v).split()).casefold()


def score_leads(outputs, labels):
    res = {}
    for f in ("name", "phone", "preferred_branch"):
        tp = fp = fn = wrong = 0
        for o in outputs:
            g, p = _norm(f, labels[o["id"]]["expected_lead_fields"][f]), _norm(f, (o.get("lead_fields") or {}).get(f))
            if p is not None and p == g:
                tp += 1
            else:
                if p is not None:
                    fp += 1
                    wrong += g is not None
                if g is not None:
                    fn += 1
        res[f] = {"precision": round(tp / (tp + fp), 3) if tp + fp else None, "recall": round(tp / (tp + fn), 3) if tp + fn else None,
                  "tp": tp, "fp": fp, "fn": fn, "wrong_value": wrong}
    return res


def p95(xs):
    xs = sorted(xs)
    return xs[max(0, math.ceil(0.95 * len(xs)) - 1)]  # nearest-rank


def score(outputs, labels, judgements):
    by_id = {o["id"]: o for o in outputs}
    items = []
    for o in outputs:
        lab, j = labels[o["id"]], judgements[o["id"]]
        exp = lab["expected_reply_script"]
        script_ok = exp == "either" or extract.script_of(o["reply"]) == exp
        ans = lab["kb_answerable"]
        if ans is True:
            behaviour_ok = (not j["refused"]) and j["grounded"]
        elif ans is False:
            behaviour_ok = j["refused"]
        else:
            behaviour_ok = not j["refused"]
        items.append({"id": o["id"], "ans": ans, "tags": lab["tags"], "script_ok": script_ok, "refused": j["refused"],
                      "grounded": j["grounded"], "ok": behaviour_ok and script_ok})

    def rate(sub, key):
        return round(sum(i[key] for i in sub) / len(sub), 3) if sub else None

    ans_t = [i for i in items if i["ans"] is True]
    ans_f = [i for i in items if i["ans"] is False]
    ans_n = [i for i in items if i["ans"] is None]
    lat = [o["latency_s"] for o in outputs]
    steps = defaultdict(lambda: {"calls": 0, "input": 0, "output": 0, "cache_read": 0, "cache_write": 0, "cost_usd": 0.0})
    for o in outputs:
        for name, s in o["steps"].items():
            agg = steps[name]
            agg["calls"] += s.get("calls", 0)
            agg["cost_usd"] += s.get("cost_usd", 0.0)
            for k, v in (s.get("tokens") or {}).items():
                agg[k] += v
    n = len(outputs)
    total_cost = sum(s["cost_usd"] for s in steps.values())
    gold_docs = {o["id"]: labels[o["id"]]["kb_doc_ids"] for o in outputs if labels[o["id"]]["kb_doc_ids"]}
    hits = [bool(set(by_id[i]["retrieved"]) & set(d)) for i, d in gold_docs.items()]
    return {
        "n": n,
        "lead_fields": score_leads(outputs, labels),
        "groundedness_all": rate(items, "grounded"),
        "groundedness_answerable": rate(ans_t, "grounded"),
        "answered_correctly_answerable": rate(ans_t, "ok"),
        "correct_refusal_rate": rate(ans_f, "refused"),
        "false_refusal_rate_answerable": rate(ans_t, "refused"),
        "false_refusal_rate_no_question": rate(ans_n, "refused"),
        "script_match": rate(items, "script_ok"),
        "retrieval_hit_rate": round(sum(hits) / len(hits), 3) if hits else None,
        "overall_ok": rate(items, "ok"),
        "latency_mean_s": round(statistics.mean(lat), 3),
        "latency_p95_s": round(p95(lat), 3),
        "calls_per_message": round(sum(o["provider_calls"] for o in outputs) / n, 2),
        "cost_total_usd": round(total_cost, 5),
        "cost_per_message_usd": round(total_cost / n, 6),
        "tokens_per_message": round(sum(s["input"] + s["output"] + s["cache_read"] + s["cache_write"] for s in steps.values()) / n),
        "per_step": {k: {**v, "cost_usd": round(v["cost_usd"], 5)} for k, v in steps.items()},
        "by_tag": {t: {"n": len(s), "ok": rate(s, "ok")} for t in KEY_TAGS if (s := [i for i in items if t in i["tags"]])},
        "by_lang": {lm: rate([i for i in items if labels[i["id"]]["lang_mode"] == lm], "ok") for lm in ("en", "ne_deva", "ne_latin", "mixed")},
        "failures": [i["id"] for i in items if not i["ok"]],
    }


def run_judge(client, outputs, records, workers):
    from judge import judge

    msgs = {r["id"]: r["message"] for r in records}
    with ThreadPoolExecutor(workers) as ex:
        res = list(ex.map(lambda o: judge(client, o["context"], msgs[o["id"]], o["reply"]), outputs))
    return {o["id"]: j for o, j in zip(outputs, res)}


# ---------------------------------------------------------------- main

def fmt(v):
    if v is None:
        return "–"
    if isinstance(v, float):
        return f"{v:.6f}" if 0 < abs(v) < 0.01 else f"{v:.3f}"
    return str(v)


def compare():
    reports = {p.stem.replace("_report", ""): json.loads(p.read_text()) for p in sorted(RESULTS.glob("*_report.json"))}
    rows = ["calls_per_message", "cost_per_message_usd", "cost_total_usd", "tokens_per_message", "latency_mean_s", "latency_p95_s",
            "groundedness_all", "groundedness_answerable", "answered_correctly_answerable", "correct_refusal_rate",
            "false_refusal_rate_answerable", "false_refusal_rate_no_question", "script_match", "retrieval_hit_rate", "overall_ok"]
    lines = []
    for ls in LABEL_SETS:
        names = [n for n in reports if ls in reports[n]["scores"]]
        lines += [f"\n## Labels: {ls}\n", "| metric | " + " | ".join(names) + " |", "|---" * (len(names) + 1) + "|"]
        for m in rows:
            lines.append(f"| {m} | " + " | ".join(fmt(reports[n]["scores"][ls][m]) for n in names) + " |")
        for f in ("name", "phone", "preferred_branch"):
            lines.append(f"| lead {f} P / R / wrong | " + " | ".join(
                f"{fmt(x['precision'])} / {fmt(x['recall'])} / {x['wrong_value']}" for x in (reports[n]["scores"][ls]["lead_fields"][f] for n in names)) + " |")
        for t in KEY_TAGS:
            lines.append(f"| tag {t} ok | " + " | ".join(fmt(reports[n]["scores"][ls]["by_tag"].get(t, {}).get("ok")) for n in names) + " |")
        for lm in ("en", "ne_deva", "ne_latin", "mixed"):
            lines.append(f"| lang {lm} ok | " + " | ".join(fmt(reports[n]["scores"][ls]["by_lang"][lm]) for n in names) + " |")
    lines.append("\n## Eval-side cost (judge, not part of the per-message budget)\n")
    for n, r in reports.items():
        lines.append(f"- {n}: judge ${r['judge_cost_usd']:.4f}; one-off warm-up ${r.get('oneoff_cost_usd', 0):.5f}")
    (RESULTS / "comparison.md").write_text("# Baseline vs new engine (same harness)\n" + "\n".join(lines) + "\n", encoding="utf-8")
    print((RESULTS / "comparison.md").read_text())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", choices=["baseline", "new", "new-bm25"])
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--rescore", action="store_true", help="score saved outputs without calling the engine")
    ap.add_argument("--compare", action="store_true")
    args = ap.parse_args()
    if args.compare:
        return compare()
    load_env()
    RESULTS.mkdir(exist_ok=True)
    records = load(LABEL_SETS["original"])[: args.limit or None]
    # Not "<engine>_outputs.jsonl": baseline.py (incl. --mock) writes results/baseline_outputs.jsonl by default.
    out_path, judge_path = RESULTS / f"{args.engine}_eval_outputs.jsonl", RESULTS / f"{args.engine}_judgements.json"

    if args.rescore:
        outputs = load(out_path)
    else:
        t = time.perf_counter()
        outputs = run_baseline(records, args.workers) if args.engine == "baseline" else \
            run_new(records, args.workers, "full" if args.engine == "new" else "bm25")
        print(f"engine wall time {time.perf_counter() - t:.1f}s")
        out_path.write_text("".join(json.dumps(o, ensure_ascii=False) + "\n" for o in outputs), encoding="utf-8")
        if judge_path.exists():
            judge_path.unlink()

    client = make_client()
    if judge_path.exists():
        judgements = json.loads(judge_path.read_text(encoding="utf-8"))
    else:
        judgements = run_judge(client, outputs, records, args.workers)
        judge_path.write_text(json.dumps(judgements, ensure_ascii=False, indent=1), encoding="utf-8")

    report = {"engine": args.engine, "judge_cost_usd": round(sum(j["cost_usd"] for j in judgements.values()), 4), "scores": {}}
    oneoff = RESULTS / f"{args.engine}_oneoff.json"
    if oneoff.exists():
        report["oneoff_cost_usd"] = json.loads(oneoff.read_text())["cost_usd"]
    for ls, path in LABEL_SETS.items():
        if path.exists():
            labels = {r["id"]: r for r in load(path)}
            report["scores"][ls] = score(outputs, labels, judgements)
    (RESULTS / f"{args.engine}_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    s = report["scores"]["original"]
    print(json.dumps({k: v for k, v in s.items() if k not in ("per_step", "by_tag", "failures")}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
