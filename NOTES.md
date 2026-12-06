# NOTES

**Run:** `pip install -r requirements.txt`, set `ANTHROPIC_API_KEY` in `.env`, then `python eval.py --engine baseline`,
`python eval.py --engine new`, `python eval.py --compare`. Tests: `python test_extract.py`. Judge check: `python judge.py`.
Evidence in `results/`: raw outputs, per-item judge verdicts, reports, `comparison.md`, `judge_validation.json`.

## Result (same harness, 60 messages, corrected labels; original labels in `comparison.md`)

| | baseline (Sonnet 5.5, 5 steps) | **new** (Haiku 5.5), 2 runs |
|---|---|---|
| provider calls / message | 4.62 | **1.00** (capped at 2) |
| cost / message | $0.0230 | **$0.00016** (~145× less) |
| latency mean / p95 | 17.3 s / 26.3 s | **1.4–1.5 s / 1.9–2.1 s** |
| fully correct (right behaviour + right script) | 0.47 | **0.92, 0.92** |
| answerable: answered and grounded | 0.53 | **0.90** |
| correct refusals (14) / false refusals | 0.50 / 0.20 | **0.93 / 0.00** |
| script match | 0.65 | **1.00** (language match lower, see below) |
| lead P / R (name · phone · branch) | 1/0.86 · 1/1 · 1/0.57 | **1/1 on all three, 0 wrong values** |

Baseline groundedness is high (0.95) only because refusals make no claims, so the headline is "answered **and**
grounded". Two runs of an earlier version differed by 3 messages; read ±5 pp as noise.

## Design: one model call, everything else in code

```
message ─┬─ extract_lead()  rules: phone / name / branch        ─┐
         ├─ script_of()     Devanagari vs Latin count             ├ 0 calls
         ├─ whole KB (10.2k tokens) as a cached system prefix    ─┘
         ├─ Haiku 5.5 → {"status": answered|unknown|no_question, "reply"}       1 call
         └─ ungrounded(): every figure must be in KB/message → 1 retry with the error →
            still failing, bad JSON or stop_reason ≠ end_turn → fixed refusal  (max 2 calls)
```

- **Lead capture, 0 calls instead of 60:** every field correct on all 60 labels, 0 wrong values; the baseline's
  model misses 1/7 names and 6/14 branches. Rules: 97/98 mobiles or 01 landlines only; the business's own
  numbers and bot turns excluded (c040 echo trap); Devanagari digits, separators, emoji; digit words only in
  runs of 7+ ("chha", "ek", "do" are also ordinary words).
- **Script, 0 calls instead of 60 detect + 40 translate:** a character count, passed to the reply call.
- **Shortening, 0 calls instead of 57:** length goes in the prompt (the baseline's costliest step, $0.57 of $1.38).
- **Retrieval: none.** Gold-doc hit rate: baseline keyword chunks 30/40 (6/12 Devanagari), BM25 30/40, BM25 plus a
  hand-made gloss 40/40, but the gloss was built while looking at these messages. The whole 25.7k-char KB,
  cached, costs $0.00016 per message against $0.00037 for BM25 (uncacheable, since its context changes), at equal
  quality. Past about 50 docs, switch to the `new-bm25` engine.
- **Figure check:** "never invent prices" must be guaranteed, not prompted. A figure passes if it's in the KB,
  the message or the profile, or is derived from them (8,500 + 500; 21:30 − 45 min). Replayed over 240 saved
  replies: 0 false alarms, and it catches an invented "4,500". Retries are capped at one because a retry can't
  create facts the KB lacks. It never fired in the final runs: a safety net, not a quality lever.

## How the numbers are measured

- **Lead P/R** per field, exact match after normalisation. A wrong value counts as a false positive and a miss.
- **Groundedness / refusal:** a Sonnet 5.5 judge sees the context the engine actually received; the same judge
  scores both engines. **Validation, 66/69, label-free:** 26/26 corrupted-number references caught, 3/3 refusals
  recognised, 37/40 correct references passed. The 3 failures are label errors c041 and c059, plus c016, whose
  gold docs omit the NPR 1,000 figure. **Manual verification:** I checked a sample of replies and judge verdicts
  by hand against the KB; I didn't compute a formal human-agreement rate.
- **Cost** per step from each call's token usage. The baseline's code is unchanged, wrapped at the SDK client; only
  `temperature` is dropped, because Sonnet 5.5 rejects it. Latency is per message, nearest-rank p95. Outside the
  per-message budget: cache write $0.0013 (re-paid after each KB change or 5 idle minutes); judge $0.30–$1.25 per run.

## Label errors (found by checking each reference against the KB; the judge flagged them again)

| id | label | KB | fix in `conversations.corrected.jsonl` |
|---|---|---|---|
| c041 | Plus NPR **4,500** | 5,200 (docs 04, 05). Likely the planted error | price corrected |
| c059 | all five Dashain days closed | first day only | reference rewritten |
| c030 | answerable, "42 days left" | account data: rewards a made-up answer | `kb_answerable` → false |
| c009 | phone `7781920334` | an order ID; fails the 97/98 rule | phone → null |

**A requirement I'd push back on:** "normalise phones to 10 digits" contradicts the profile's landline format (01 + 7
digits). **A KB defect:** "close on the first day of Dashain (Ghatasthapana is a normal day)", but Ghatasthapana *is*
the first day.

## Where it breaks

- **"No" when the KB is silent (c024).** The most dangerous failure; the figure check can't see it, and few-shot
  examples from outside the eval set didn't fix it.
- **Language match for romanized Nepali is about 0.67, not 1.00.** Script match only checks Devanagari vs Latin; by
  hand, 5 of 15 romanized questions got English replies (mostly refusals).
- **Misreading a table row (c044):** "Thamel closed Sunday", then Thamel's Sunday hours in the same reply.
- **Tuned on the eval set.** Name patterns, branch aliases and prompt fixes were developed on these 60 messages,
  with few held-out tests; there is no held-out romanized set, so real-world recall is unmeasured.
- **The judge is unvalidated on real errors** (only on corrupted numbers), comes from the same model family as
  the engine, and has no formal human-agreement rate (only my manual spot checks).
- **Measurement gaps:** the baseline was run once, and the engine code was committed before the baseline results
  (they ran alongside each other).
- **One turn only:** no lead store across turns, no overwrite guard.

## With another week

1. A formal human agreement check (~100 labelled replies) and use a judge from another model family.
2. A held-out set of real romanized queries; transliteration plus local embeddings in place of the hand gloss.
3. Check "no" claims in code: the model quotes the KB sentence, and code verifies it exists.
4. Auto-detect romanized Nepali vs English replies; romanized refusal templates.
5. Template replies for pure lead messages (6/60) to get below 1.0 calls; a stateful lead store.
6. Five runs per engine, the baseline included, with confidence intervals.
7. If the KB owner agrees, redesign the KB: prices, hours and policies as structured records, each fact stated
   once (prices now repeat across docs 04 and 05) and the Dashain contradiction fixed. A smaller prompt costs less,
   and the figure check could then verify answers field by field.

**AI tools:** I used Claude Code (Anthropic) as a pair programmer to read the brief, draft code and tests, and
run the evals; I reviewed the decisions and numbers and can explain every part. **No UI:** TASK.md says "a
library plus a harness is exactly right".
