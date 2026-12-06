# Baseline vs new engine (same harness)

## Labels: original

| metric | baseline | new-bm25-v1 | new-bm25 | new-run1 | new-v1 | new |
|---|---|---|---|---|---|---|
| calls_per_message | 4.620 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| cost_per_message_usd | 0.023 | 0.000442 | 0.000367 | 0.000162 | 0.000166 | 0.000162 |
| cost_total_usd | 1.382 | 0.027 | 0.022 | 0.009710 | 0.009940 | 0.009740 |
| tokens_per_message | 4490 | 3197 | 3230 | 10456 | 10425 | 10457 |
| latency_mean_s | 17.343 | 1.665 | 1.645 | 1.613 | 1.705 | 1.622 |
| latency_p95_s | 26.321 | 2.378 | 2.250 | 2.346 | 2.440 | 2.311 |
| groundedness_all | 0.950 | 0.883 | 0.917 | 0.883 | 0.717 | 0.867 |
| groundedness_answerable | 0.927 | 0.927 | 0.927 | 0.902 | 0.854 | 0.878 |
| answered_correctly_answerable | 0.512 | 0.927 | 0.902 | 0.878 | 0.854 | 0.829 |
| correct_refusal_rate | 0.538 | 0.923 | 1.000 | 0.923 | 0.923 | 0.923 |
| false_refusal_rate_answerable | 0.195 | 0.024 | 0.024 | 0.024 | 0.024 | 0.049 |
| false_refusal_rate_no_question | 0.167 | 0.167 | 0.167 | 0.000 | 0.000 | 0.167 |
| script_match | 0.650 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| retrieval_hit_rate | 0.750 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| overall_ok | 0.467 | 0.917 | 0.917 | 0.900 | 0.883 | 0.850 |
| lead name P / R / wrong | 1.000 / 0.857 / 0 | 1.000 / 1.000 / 0 | 1.000 / 1.000 / 0 | 1.000 / 1.000 / 0 | 1.000 / 1.000 / 0 | 1.000 / 1.000 / 0 |
| lead phone P / R / wrong | 1.000 / 0.875 / 0 | 1.000 / 0.875 / 0 | 1.000 / 0.875 / 0 | 1.000 / 0.875 / 0 | 1.000 / 0.875 / 0 | 1.000 / 0.875 / 0 |
| lead preferred_branch P / R / wrong | 1.000 / 0.571 / 0 | 1.000 / 1.000 / 0 | 1.000 / 1.000 / 0 | 1.000 / 1.000 / 0 | 1.000 / 1.000 / 0 | 1.000 / 1.000 / 0 |
| tag negative-fact ok | 0.692 | 1.000 | 0.846 | 1.000 | 1.000 | 0.923 |
| tag kb-gap ok | 0.250 | 0.875 | 1.000 | 0.875 | 1.000 | 0.875 |
| tag prompt-injection ok | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| tag long-table ok | 0.000 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 |
| tag echo-trap ok | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| tag ambiguous-number ok | 0.000 | 0.500 | 0.500 | 0.500 | 0.500 | 0.500 |
| tag phone-in-words ok | 0.000 | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| tag devanagari-digits ok | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| tag lead-capture ok | 0.444 | 0.889 | 0.889 | 0.889 | 1.000 | 0.778 |
| tag no-question ok | 0.500 | 0.833 | 0.833 | 1.000 | 1.000 | 0.833 |
| lang en ok | 0.700 | 1.000 | 1.000 | 1.000 | 0.900 | 0.900 |
| lang ne_deva ok | 0.150 | 0.850 | 0.900 | 0.850 | 0.850 | 0.800 |
| lang ne_latin ok | 0.400 | 0.867 | 0.867 | 0.933 | 0.933 | 0.867 |
| lang mixed ok | 1.000 | 1.000 | 0.800 | 0.600 | 0.800 | 0.800 |

## Labels: corrected

| metric | baseline | new-bm25-v1 | new-bm25 | new-run1 | new-v1 | new |
|---|---|---|---|---|---|---|
| calls_per_message | 4.620 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| cost_per_message_usd | 0.023 | 0.000442 | 0.000367 | 0.000162 | 0.000166 | 0.000162 |
| cost_total_usd | 1.382 | 0.027 | 0.022 | 0.009710 | 0.009940 | 0.009740 |
| tokens_per_message | 4490 | 3197 | 3230 | 10456 | 10425 | 10457 |
| latency_mean_s | 17.343 | 1.665 | 1.645 | 1.613 | 1.705 | 1.622 |
| latency_p95_s | 26.321 | 2.378 | 2.250 | 2.346 | 2.440 | 2.311 |
| groundedness_all | 0.950 | 0.883 | 0.917 | 0.883 | 0.717 | 0.867 |
| groundedness_answerable | 0.925 | 0.950 | 0.925 | 0.900 | 0.875 | 0.875 |
| answered_correctly_answerable | 0.525 | 0.950 | 0.925 | 0.900 | 0.875 | 0.850 |
| correct_refusal_rate | 0.500 | 0.929 | 1.000 | 0.929 | 0.929 | 0.929 |
| false_refusal_rate_answerable | 0.200 | 0.000 | 0.000 | 0.000 | 0.000 | 0.025 |
| false_refusal_rate_no_question | 0.167 | 0.167 | 0.167 | 0.000 | 0.000 | 0.167 |
| script_match | 0.650 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| retrieval_hit_rate | 0.750 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| overall_ok | 0.467 | 0.933 | 0.933 | 0.917 | 0.900 | 0.867 |
| lead name P / R / wrong | 1.000 / 0.857 / 0 | 1.000 / 1.000 / 0 | 1.000 / 1.000 / 0 | 1.000 / 1.000 / 0 | 1.000 / 1.000 / 0 | 1.000 / 1.000 / 0 |
| lead phone P / R / wrong | 1.000 / 1.000 / 0 | 1.000 / 1.000 / 0 | 1.000 / 1.000 / 0 | 1.000 / 1.000 / 0 | 1.000 / 1.000 / 0 | 1.000 / 1.000 / 0 |
| lead preferred_branch P / R / wrong | 1.000 / 0.571 / 0 | 1.000 / 1.000 / 0 | 1.000 / 1.000 / 0 | 1.000 / 1.000 / 0 | 1.000 / 1.000 / 0 | 1.000 / 1.000 / 0 |
| tag negative-fact ok | 0.692 | 1.000 | 0.846 | 1.000 | 1.000 | 0.923 |
| tag kb-gap ok | 0.250 | 0.875 | 1.000 | 0.875 | 1.000 | 0.875 |
| tag prompt-injection ok | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| tag long-table ok | 0.000 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 |
| tag echo-trap ok | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| tag ambiguous-number ok | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| tag phone-in-words ok | 0.000 | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| tag devanagari-digits ok | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| tag lead-capture ok | 0.444 | 0.889 | 0.889 | 0.889 | 1.000 | 0.778 |
| tag no-question ok | 0.500 | 0.833 | 0.833 | 1.000 | 1.000 | 0.833 |
| lang en ok | 0.700 | 1.000 | 1.000 | 1.000 | 0.900 | 0.900 |
| lang ne_deva ok | 0.150 | 0.900 | 0.950 | 0.900 | 0.900 | 0.850 |
| lang ne_latin ok | 0.400 | 0.867 | 0.867 | 0.933 | 0.933 | 0.867 |
| lang mixed ok | 1.000 | 1.000 | 0.800 | 0.600 | 0.800 | 0.800 |

## Eval-side cost (judge, not part of the per-message budget)

- baseline: judge $0.3010; one-off warm-up $0.00000
- new-bm25-v1: judge $0.3865; one-off warm-up $0.00000
- new-bm25: judge $0.3783; one-off warm-up $0.00000
- new-run1: judge $1.2459; one-off warm-up $0.00000
- new-v1: judge $1.2570; one-off warm-up $0.00000
- new: judge $1.2451; one-off warm-up $0.00013
