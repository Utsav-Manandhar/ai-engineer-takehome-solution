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
| correct refusals (14 unanswerable) | 0.50 | **0.93** |
| false refusals (answerable / no-question) | 0.20 / 0.17 | **0.00 / 0.00** |
| script match | 0.65 | **1.00** |
| lead P / R (name · phone · branch) | 1/0.86 · 1/1 · 1/0.57 | **1/1 on all three, 0 wrong values** |

Baseline groundedness is high (0.95) only because refusals make no claims, so the headline is "answered
**and** grounded". Two runs of an earlier version differed by 3 messages; read ±5 pp as noise.

## Design

```
message ─┬─ extract_lead()   rules: phone / name / branch           0 calls
         ├─ script_of()      Devanagari vs Latin character count    0 calls
         ├─ whole KB (10.2k tokens) as a cached system prefix        0 calls
         ├─ Haiku 5.5 → {"status": answered|unknown|no_question, "reply"}   1 call
         └─ ungrounded(): every figure in the reply must be in KB / message   0 calls
              fail → 1 retry with the exact error → still failing, bad JSON or
              stop_reason ≠ end_turn → fixed refusal in the customer's script
```

"Never invent prices" is a hard requirement and a prompt alone has a non-zero failure rate, so **code checks
every figure**. A figure (2+ digits, or a time) passes if it's in the KB, the message or the profile, or is a
sum/difference of grounded figures (8,500 + 500 = 9,000), a KB time ± a KB minute count (21:30 − 45 = 20:45),
or the customer's own phone. Replayed over 240 saved replies it raised **0 false alarms**, and it catches an
invented "4,500". A retry fixes figure errors but can't create facts the KB lacks, so it's capped at one. It
never fired in the final runs: a safety net, not a quality lever.

## What I did not use a model for, and the numbers

- **Lead capture: 0 calls instead of 60.** The rules match every field on all 60 corrected labels with 0 wrong
  values; the baseline's model extractor misses 1/7 names and 6/14 branches. Phones must be 97/98 mobiles or 01
  landlines; the business's own numbers and bot turns are excluded (c040 echo trap); Devanagari digits,
  separators and emoji are handled; digit words count only in runs of 7+ ("chha", "ek", "do" are also ordinary words).
- **Script: 0 calls instead of 60 detect + 40 translate.** A character count gets all 55 single-script messages
  right, and the reply call is told the script. Match is 1.00 against the baseline's 0.65.
- **Shortening: 0 calls instead of 57.** Length goes in the prompt. It was the baseline's costliest step ($0.57 of $1.38).
- **Retrieval: none.** Gold-doc hit rate: baseline keyword chunks 30/40 (6/12 Devanagari), BM25 30/40, BM25 plus a
  romanized/Devanagari gloss 40/40 at k=6. But I built the gloss while looking at these messages. The whole KB
  is only 25.7k chars: cached it costs $0.00016 per message against $0.00037 for BM25 (whose context changes
  every message, so it can't be cached), at equal quality within noise. Recall is 1.0 by construction, with
  nothing tuned to the eval. Past about 50 docs, switch to the `new-bm25` engine.

## How the numbers are measured

- **Lead P/R** per field, exact match after normalisation (digits only, Devanagari digits converted). A wrong
  value counts as a false positive and a miss, and is reported as `wrong`.
- **Groundedness / refusal:** a Sonnet 5.5 judge sees the context the engine actually received; the same judge
  scores both engines. **Label-free validation, 66/69:** 26/26 corrupted-number references caught, 3/3
  refusals recognised, 37/40 correct references passed. The 3 that failed are label errors c041 and c059, plus
  c016, whose gold docs omit the NPR 1,000 figure. **Limit:** this only proves it catches number errors, and it
  is sometimes too harsh (c003, c019).
- **Script match measures script, not language.** It checks Devanagari vs Latin only. Reading the 15
  romanized-Nepali replies in the final run by hand: 10 answered in romanized Nepali and 5 in English (c041,
  c048 and three refusals, which follow the English refusal wording). **Language match for romanized input is
  about 0.67**, not the 1.00 that script match suggests.
- **Cost** per step from each call's token usage. The baseline's code is unchanged, wrapped at the SDK client;
  only `temperature` is dropped, because Sonnet 5.5 rejects it. Latency is per message, nearest-rank p95.
- **Outside the per-message budget:** cache write $0.0013 (re-paid after each KB change or 5 idle minutes); judge
  $0.30 per baseline run and $1.25 per new run.

## Label errors (found by checking each reference against the KB; the judge flagged them again)

| id | label | KB | fix in `conversations.corrected.jsonl` |
|---|---|---|---|
| c041 | Plus NPR **4,500** | 5,200 (docs 04, 05). Likely the planted error | price corrected |
| c059 | all five Dashain days closed | first day only | reference rewritten |
| c030 | answerable, "42 days left" | account data: rewards a made-up answer | `kb_answerable` → false |
| c009 | phone `7781920334` | an order ID; fails the 97/98 rule | phone → null |

**A requirement I'd push back on:** "normalise phones to 10 digits" contradicts the profile's own landline format
(01 + 7 = 9 digits). **A KB defect:** "close on the first day of Dashain (Ghatasthapana is a normal day)", but
Ghatasthapana *is* the first day.

## Where it breaks

- **"No" when the KB is silent (c024, "no weight-loss package").** The most dangerous failure, and the figure
  check can't see it. Few-shot examples from outside the eval set didn't fix it.
- **Misreading a table row (c044):** "Thamel closed Sunday", then Thamel's Sunday hours in the same reply.
- **Rules developed on this eval set.** Name patterns miss "Sabina here"; the held-out tests are few.
  Prompt iterations are kept in `results/` (`new-v1`, `new-v2`).
- **One turn only:** no lead store across turns.

## With another week

1. Hand-label ~100 real replies to measure judge precision, using a judge from another model family.
2. A held-out set of real romanized queries; transliteration plus local embeddings in place of the hand gloss.
3. Check "no" claims in code: the model quotes the KB sentence, and code verifies it exists.
4. Template replies for pure lead messages (6/60) to get below 1.0 calls; a stateful lead store.
5. Five runs per engine with confidence intervals.
6. Measure romanized-Nepali vs English replies automatically, and give refusals a romanized-Nepali template.

## Submission notes

**AI tools:** I used Claude Code (Anthropic) as a pair programmer to read the brief, draft code and tests, and
run the evals; I reviewed the decisions and numbers and can explain every part. **No UI:** TASK.md says "a
library plus a harness is exactly right".
