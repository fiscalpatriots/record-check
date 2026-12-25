# Example: how many people did a trial enroll?

**No person has confirmed the answers in this example.** An AI tool read each abstract once, on 24 December 2026, after both rules had run and after it had seen the registry numbers. The same AI tool wrote the plan, both rules and the unit tests. Every case in `cases.json` carries the status "not confirmed by a person."

A second AI tool from another company, Google's Gemini, then read the same 50 abstracts on 25 December 2026. It saw code numbers in place of the trials' names, in a shuffled order, and none of the earlier answers. It gave the same answer on 49. In trial 12, whose abstract says "24 subjects/condition", it added the two conditions and answered 48, where the first reading said no total is stated. None of the counts below changes with either answer. Both answers for every trial are in `pilot-record/second-reading-rev1.csv`.

## What was done

A fixed rule reads the number of people from a trial's published abstract. Fifty completed randomized trials with a primary completion date in 2019 were drawn at random from ClinicalTrials.gov, following a plan written first. The rule was frozen, the AI tool rewrote it, and both versions then ran on all 50 abstracts.

| 50 trials | Version 1 | Version 2 |
|---|---|---|
| **Compared with what the abstract says** | | |
| Right | 32 | 34 |
| Wrong | 6 | 5 |
| Cannot read | 12 | 11 |
| **Compared with the trial registry** | | |
| Equal | 17 | 20 |
| Different | 21 | 19 |
| Cannot read | 12 | 11 |
| **Unit tests passed, of 14** | 13 | 13 |

Version 1 was right on 32 of the 38 numbers it read, or 84 percent. The mark set in advance was 95 percent, so it missed.

Not every "cannot read" is a failure. Five abstracts state no total, so there "cannot read" is the right response. Version 1 gave it for three of them (2, 10 and 19) and version 2 for four (these and 12).

Five answers moved. Four got better: trials 12, 29, 47 and 48. In trial 26, a correct 2,393 patients became 1,267, the number of men. Both versions fail the same unit test, so the unit tests show no difference.

The registry alone would not have shown the error. It lists 2,400 people for trial 26, so both answers differ from it. The first 20 trials, the set frozen for this comparison, would have missed it too.

## Files

| File | What it is |
|---|---|
| `cases.json` | The 50 cases: article number, answer, supporting words, status, and the registry's number. |
| `enrol_rule_v1.py`, `enrol_rule_v2.py` | The two rules, unchanged since they were frozen. |
| `unit_tests_by_ai_rev1.py` | The AI tool's 14 unit tests, unchanged. |
| `runs/` | The saved answers of both versions. The rules' own quotes are cut to 12 words. |
| `download.py` | Fetches the abstracts from Europe PMC and checks each one. |
| `pilot-record/` | The plan, the written behavior of the rules, the script that drew the trials, and a log of all 132 trials looked at. The second AI reading is there too. |

The tests of this package check that the rules, unit tests, plan and drawing script still match the fingerprints saved on 24 December 2026, and that the 50 cases are the 50 trials kept in the log.

## Where each number comes from

`python -m unittest` recomputes every count above from `cases.json` and `runs/`. To make the runs again from the abstracts:

```
python examples/clinical_trials/download.py
record-check run examples/clinical_trials/cases.json --reader examples/clinical_trials/enrol_rule_v1.py:read --against examples/clinical_trials/runs/version-1.json --fail-on any
```

This passes only if version 1 gives all 50 saved answers.

## Limits of this example

It covers fifty trials from one year, with English abstracts and one linked publication each. For four trials (6, 9, 44 and 46) the abstract gives only the parts, and the answer is their sum. For five (2, 10, 12, 19 and 43) it states no total, so the answer is `null`. A difference from the registry is not always an error, because enrolled, randomized and analyzed counts can differ for good reasons.

The abstracts belong to their publishers. Do not republish the `documents` folder that `download.py` makes. The trial numbers and the registry's counts come from [ClinicalTrials.gov](https://clinicaltrials.gov), as they stood on 24 December 2026, and are unchanged.
