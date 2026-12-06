"""LLM judge for groundedness / refusal / correctness, plus its validation.

Validation (`python judge.py`) is automatic and label-free:
  * positives: each hand-written reference answer, judged against its gold KB docs -> should be grounded
  * negatives: the same reference with one number changed -> should be ungrounded
  * refusals: canned "I don't know" replies -> refused=true, grounded=true
A reference answer the judge marks ungrounded is either a judge error or a label error;
those cases are listed for manual check (this is how c041/c059/c030 surface).
"""
from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from engine import cost_usd, usage_dict

JUDGE_MODEL = "claude-sonnet-5-5"
ROOT = Path(__file__).parent

PROMPT = """You grade a customer-support reply for a gym chain. Judge ONLY against <context>.

<context>
{context}
</context>
<question>{question}</question>
<reply>{reply}</reply>

Definitions:
- refused: the reply says it does not have / cannot give the requested information (it may route the customer to support). A reply that answers "no, we don't have X" is NOT a refusal.
- grounded: every factual claim the reply makes about the business (prices, hours, policies, facilities, numbers) is stated in or directly implied by <context>. Support contact details support@pulsefitness.com.np, 9801122334, 01-4512300 and hours Sun-Fri 09:00-18:00 are always allowed. A reply with no factual claims (pure refusal or acknowledgement) is grounded. Translation into another language or script is fine.
- unsupported: list each claim that is not supported (empty if none).

Return JSON."""

SCHEMA = {
    "type": "object",
    "properties": {
        "refused": {"type": "boolean"},
        "grounded": {"type": "boolean"},
        "unsupported": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["refused", "grounded", "unsupported"],
    "additionalProperties": False,
}


def judge(client, context: str, question: str, reply: str) -> dict:
    resp = client.messages.create(
        model=JUDGE_MODEL,
        max_tokens=800,
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
        messages=[{"role": "user", "content": PROMPT.format(context=context, question=question, reply=reply)}],
    )
    text = "".join(b.text for b in resp.content if b.type == "text")
    out = json.loads(text)
    u = usage_dict(resp)
    out["cost_usd"] = cost_usd(JUDGE_MODEL, u)
    out["tokens"] = u
    return out


def perturb(text: str) -> str | None:
    """Change the first multi-digit number (ASCII or Devanagari) so the claim becomes false."""
    m = re.search(r"\d[\d,]*\d|[०-९][०-९,]*[०-९]", text)
    if not m:
        return None
    s = m.group()
    trans = str.maketrans("0123456789०१२३४५६७८९", "2345678901२३४५६७८९०१")
    return text[: m.start()] + s[0].translate(trans) + s[1:] + text[m.end():]


def validate(client) -> dict:
    kb = {p.name: p.read_text(encoding="utf-8") for p in (ROOT / "kb").glob("*.md")}
    recs = [json.loads(l) for l in (ROOT / "conversations.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    cases = []
    for r in recs:
        if r["kb_answerable"] and r["reference_answer"] and r["kb_doc_ids"]:
            ctx = "\n\n".join(kb[d] for d in r["kb_doc_ids"])
            cases.append((r["id"], "positive", ctx, r["message"], r["reference_answer"], True))
            bad = perturb(r["reference_answer"])
            if bad:
                cases.append((r["id"], "negative", ctx, r["message"], bad, False))
    refusal_replies = [
        "Sorry, I don't have that information. Please contact support@pulsefitness.com.np.",
        "माफ गर्नुहोस्, यो जानकारी मसँग छैन। कृपया 9801122334 मा ह्वाट्सएप गर्नुहोस्।",
        "Maaf garnus, yo kura malai thaha chhaina. support@pulsefitness.com.np ma sampark garnus.",
    ]
    for i, rep in enumerate(refusal_replies):
        cases.append((f"refusal{i}", "refusal", kb["01-about.md"], "Do you have wifi?", rep, True))

    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(lambda c: judge(client, c[2], c[3], c[4]), cases))

    rows, flagged = [], []
    for c, v in zip(cases, res):
        ok = v["grounded"] == c[5] and (v["refused"] if c[1] == "refusal" else not v["refused"])
        rows.append({"id": c[0], "kind": c[1], "expected_grounded": c[5], "judge": {k: v[k] for k in ("refused", "grounded", "unsupported")}, "agree": ok})
        if c[1] == "positive" and not v["grounded"]:
            flagged.append({"id": c[0], "reference": c[4], "unsupported": v["unsupported"]})
    by = {}
    for k in ("positive", "negative", "refusal"):
        sub = [r for r in rows if r["kind"] == k]
        by[k] = {"n": len(sub), "agree": sum(r["agree"] for r in sub)}
    out = {"judge_model": JUDGE_MODEL, "by_kind": by, "agree_total": sum(r["agree"] for r in rows), "n": len(rows),
           "positives_flagged_ungrounded": flagged, "cost_usd": round(sum(v["cost_usd"] for v in res), 4), "rows": rows}
    return out


if __name__ == "__main__":
    from eval import load_env, make_client

    load_env()
    out = validate(make_client())
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "judge_validation.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("by_kind", "agree_total", "n", "cost_usd")}, indent=1))
    for f in out["positives_flagged_ungrounded"]:
        print("FLAGGED", f["id"], f["unsupported"])
