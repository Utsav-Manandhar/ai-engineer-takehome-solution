# NOTES

**Run it:** `pip install -r requirements.txt`, put `ANTHROPIC_API_KEY` in `.env`, then
`python eval.py --engine baseline` · `python eval.py --engine new` · `python eval.py --compare`.
Tests: `python test_extract.py`. Judge validation: `python judge.py`. `--rescore` re-scores saved outputs for free.
Committed evidence in `results/`: raw outputs, per-item judge verdicts, reports, `comparison.md`, `judge_validation.json`.

## Result (same harness, 60 messages, corrected labels; original labels in `comparison.md`)

| | baseline (Sonnet 5.5, 5-step) | **new** (Haiku 5.5, 1 call), 2 runs |
|---|---|---|
| provider calls / message | 4.62 | **1.00** |
| cost / message | $0.0230 | **$0.00016** (~140× less) |
| latency mean / p95 | 17.3 s / 26.3 s | **1.6 s / 2.3 s** |
| fully correct (right behaviour + right script) | 0.47 | **0.87 – 0.92** |
| answerable: answered and grounded | 0.53 | **0.85 – 0.90** |
| correct-refusal rate (14 unanswerable) | 0.50 | **0.93** |
| false refusals on answerable | 0.20 | 0.00 – 0.03 |
| script match | 0.65 | **1.00** |
| retrieval hit rate (gold doc in context) | 0.75 | 1.00 |
| lead P / R: name · phone · branch | 1/0.86 · 1/1 · 1/0.57 | **1/1 · 1/1 · 1/1**, 0 wrong values |

The two runs of the identical engine differ by 3 messages, so differences of ±5 pp are noise; I report a
range, not a best run. Baseline groundedness looks high (0.95) only because its many refusals and off-topic
replies make no claims. That's why the headline is "answered **and** grounded", which needs both.

## What runs where

```
message ─┬─ extract_lead()  rules: phone / name / branch       0 calls   (extract.py)
         ├─ script_of()     Devanagari vs Latin char count     0 calls
         ├─ whole KB (10.2k tokens) in a cached system prefix   0 calls   (BM25 variant: retrieval.py)
         └─ Haiku 5.5, one call → {"status": answered|unknown|no_question, "reply"}   (engine.py)
```

## What I deliberately did not use a model for, and the numbers

- **Lead capture (all three fields), 0 calls instead of 60.** The rules match every field on all 60 corrected
  labels with 0 wrong values. The baseline's model extractor costs $0.00064 per message and misses 1 of 7
  names and 6 of 14 branches. The phone rules accept only a 97/98 mobile or an 01 landline. They exclude the
  business's own numbers and read the customer's message only (c040 echo trap). Digit words count only in
  runs of 7 or more, because "chha", "ek" and "do" are ordinary words. They handle Devanagari digits,
  separators and emoji, and there are held-out unit tests.
- **Language/script, 0 calls instead of 60 detect calls plus 40 translate calls.** The character count gives
  the expected script on all 55 single-script messages. The reply call is told which script to use, so there's
  no translate pass. Script match is 1.00 against the baseline's 0.65 (it answered romanized Nepali in
  Devanagari or English).
- **Shortening, 0 calls instead of 57.** Length goes in the prompt. This was the baseline's most expensive step
  ($0.57 of $1.38).
- **Retrieval: no embeddings, and in the end no retrieval at all.** Hit rate on the 40 messages with gold docs:
  baseline keyword chunks 30/40 (6/12 Devanagari); BM25 30/40; BM25 + romanized/Devanagari gloss 39/40 at
  k=4 and 40/40 at k=6. But I wrote the gloss while looking at these messages, so that number is optimistic.
  The whole KB is only 25.7k chars. Cached, it costs **$0.00016** per message against **$0.00037** for BM25
  top-6, which can't be cached because its context changes every message. Quality was equal within noise
  (BM25 0.93 against whole-KB 0.87–0.92). So the default sends everything: recall is 1.0 by construction and
  nothing is tuned to the eval. This stops working at roughly 50+ docs; switch to `new-bm25` then.

## Measurement: how far you can trust each number

- **Lead P/R:** exact match after normalising (digits only, Devanagari digits converted, case folded). A wrong
  value counts as both a false positive and a miss, and is also reported as `wrong`. The baseline gets the same
  normalisation.
- **Groundedness / refusal:** a Sonnet 5.5 judge sees the context the engine actually received and the reply.
  It returns `refused`, `grounded`, and the list of unsupported claims. The same judge scores both engines.
  **Validation** (`judge.py`, label-free): it agreed with the expected verdict on **66/69** cases:
  - 26/26 references with one number corrupted were caught;
  - 3/3 refusals were recognised;
  - 37/40 correct references passed. The 3 that failed are 2 real label errors (c041, c059) and c016, whose
    gold docs omit the doc holding the NPR 1,000 figure.
  **Limit:** this validates the judge on number errors only. Reading the failures, it is sometimes too harsh
  (c003, c019, c043). I'd hand-label replies to measure its precision next (see below).
- **Latency:** wall clock per message, nearest-rank p95. Both engines ran 8 at a time.
- **Cost per step:** every call's input, output, cache-read and cache-write tokens, priced from a table
  (`engine.py`). The baseline's code is unchanged; it's wrapped at the SDK client, with each call attributed by
  prompt template. Its only change: `temperature` is dropped, because Sonnet 5.5 returns a 400 on non-default values.
- **One-off and eval-side costs**, outside the per-message budget:
  - **Cache write:** 10,244 tokens, $0.0013. It recurs on every KB change and after 5 idle minutes, so at low
    traffic a cold message costs about $0.0013, still 17× below the baseline.
  - **Judge:** $0.30 per baseline run and $1.25 per new run, which is higher because the judge reads the whole KB.
  - **Judge validation:** $0.23.

## Label errors: found by checking references against the KB; the judge validation found them again

| id | label | KB | fix in `conversations.corrected.jsonl` |
|---|---|---|---|
| c041 | Plus NPR **4,500** | 5,200 (docs 04, 05). Likely the planted error | price corrected |
| c059 | all five Dashain days closed | first day only; other holidays run Sunday hours | reference rewritten |
| c030 | answerable, "42 days left" | account data: rewards a fabricated answer | `kb_answerable` → false |
| c009 | phone `7781920334` | customer calls it an order ID; fails the 97/98 rule | phone → null |

Every metric is reported on both label sets. **A requirement I'd push back on:** "normalise phones to 10 digits"
contradicts the profile's own landline format (01 + 7 = 9 digits), so I keep landlines at 9. **A KB defect:**
03-opening-hours says "close on the first day of Dashain (Ghatasthapana is a normal day)", but Ghatasthapana *is*
the first day. Both engines stumble on c059.

## Where it breaks (from the failure lists in the reports)

- **Saying "no" when the KB is silent (c024).** "No weight-loss package" is an unsupported claim dressed as a
  negative fact. It's the most dangerous failure mode, and it varies between runs.
- **Misreading one branch or day in the table (c044).** It answers "Thamel closed Sunday", then lists Thamel's
  Sunday hours in the same reply.
- **Name rules are patterns.** "Sabina here" or "यो सुमन" are missed: recall traded for precision, and untested.
  The aliases, gloss and prompt fixes were developed on this eval set; the held-out unit tests are few.
  v1 → v2 prompt change: I removed "desk will call back" promises and copied escalation hours. That lifted
  groundedness from 0.72 to 0.87–0.88. The v1 results are kept (`new-v1`, `new-bm25-v1`).
- The engine handles one turn. It passes the last 4 history turns, but there's no lead store across turns and
  no overwrite guard.

## With another week

1. Hand-label about 100 real replies, measure the judge's precision and recall on natural errors (kappa), and
   use a judge from another model family.
2. Add a held-out set of real romanized and code-switched queries. Replace the hand gloss with transliteration
   plus small local multilingual embeddings, measured on that set rather than this one.
3. Add a post-check that every number in a reply appears in the KB (deterministic, catches invented prices),
   and a rule that "no" requires an explicit negative line in the KB.
4. Template replies for pure lead messages (`no_question`, 6/60) to get below 1.0 calls, and a stateful lead
   store with confidence and no silent overwrites.
5. Five runs per engine with confidence intervals; run the baseline twice too.
