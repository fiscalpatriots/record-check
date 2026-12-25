# Example: how many people did a trial enroll?

**One person has made a quick check of the answers in this example. His first answers agreed with them on 45 of 50.**

## Who read the answers

**First, an AI tool.** It read each abstract once, on 24 December 2026, after both rules had run and after it had seen the registry numbers. The same AI tool wrote the plan, both rules and the unit tests. Its answers are the ones on file.

**Then a second AI tool from another company.** Google's Gemini read the same 50 abstracts on 25 December 2026. It saw code numbers in place of the trials' names, in a shuffled order, and none of the earlier answers. It gave the same answer on 49. In trial 12, whose abstract says "24 subjects/condition", it added the two conditions and answered 48, where the first reading said no total is stated. None of the counts below changes with either answer. Both answers for every trial are in `pilot-record/second-reading-rev1.csv`.

**Then one person.** On 25 December 2026 Khaled Alkurd, who owns this project, checked all 50 abstracts on a page that showed none of the AI tools' answers. It was a quick check: he looked for the number and read the words around it. It was not a full read. His first answers agreed with those on file on 45 of 50. The other five:

| Trial | His first answer | Answer on file | Why they differ |
|---|---|---|---|
| 6 | 87 | 173 | 87 is one of two groups; the other has 86 |
| 12 | 24 | not stated | 24 for each of two conditions, and no total |
| 31 | not stated | 24 | the total is written as a word |
| 38 | 604 | 72 | 604 were screened and 72 randomized |
| 43 | 68 | not stated | 34 completed each of two parts, and no total enrolled |

He then looked at these five again. He was shown both answers, a reason, and the AI tool's answer marked as recommended, and he changed all five to the AI tool's. That second look was not independent, so **the independent figure is 45 of 50**.

He had also read the pilot's report, which prints numbers for seven of the trials (3, 4, 12, 26, 29, 47 and 48). Without those seven, his first answers agreed on 39 of 43.

In `cases.json`, 45 cases carry the status "confirmed by one person". The five in the table carry "confirmed by one person after seeing another answer", and their `read_by` gives his first answer. Every report counts the two groups separately. All his answers are in `pilot-record/person-check-rev1.csv`. No second person has checked them.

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

These counts use the answers on file. With the person's first answers instead, version 1 would be right on 35 of the 38, or 92 percent, which still misses the mark, and version 2 on 36 of 39. Trial 26 is a right answer turned wrong either way. Trial 12 would then be a right answer lost, not an improvement, and trials 6 and 38 would count as right in both versions.

Not every "cannot read" is a failure. Five abstracts state no total, so there "cannot read" is the right response. Version 1 gave it for three of them (2, 10 and 19) and version 2 for four (these and 12).

Five answers moved. Four got better: trials 12, 29, 47 and 48. In trial 26, a correct 2,393 patients became 1,267, the number of men. Both versions fail the same unit test, so the unit tests show no difference.

The check of version 2 fails for one reason, trial 26. No right answer became "cannot read"; that would also fail it, unless you add `--fail-on wrong-only`. Trial 12 did become "cannot read", but there the abstract states no total, so that is the right response.

The registry alone would not have shown the error. It lists 2,400 people for trial 26, so both answers differ from it. The first 20 trials, the set frozen for this comparison, would have missed it too.

## Files

| File | What it is |
|---|---|
| `cases.json` | The 50 cases: article number, answer, supporting words, status, and the registry's number. |
| `enrol_rule_v1.py`, `enrol_rule_v2.py` | The two rules, unchanged since they were frozen. |
| `unit_tests_by_ai_rev1.py` | The AI tool's 14 unit tests, unchanged. |
| `runs/` | The saved answers of both versions. The rules' own quotes are cut to 12 words. |
| `download.py` | Fetches the abstracts from Europe PMC and checks each one. |
| `pilot-record/` | The plan, the written behavior of the rules, the script that drew the trials, and a log of all 132 trials looked at. The second AI reading and the person's check are there too. |

The tests of this package check that the rules, unit tests, plan and drawing script still match the fingerprints saved on 24 December 2026, and that the 50 cases are the 50 trials kept in the log.

## Where each number comes from

`python -m unittest` recomputes the counts above from `cases.json`, `runs/` and `pilot-record/`. To make the runs again from the abstracts:

```
python examples/clinical_trials/download.py
record-check run examples/clinical_trials/cases.json --reader examples/clinical_trials/enrol_rule_v1.py:read --against examples/clinical_trials/runs/version-1.json --fail-on any
```

This passes only if version 1 gives all 50 saved answers. It also says that the case file changed since the run was saved. That change is the record of the person's check; no answer changed.

## Limits of this example

It covers fifty trials from one year, with English abstracts and one linked publication each. For four trials (6, 9, 44 and 46) the abstract gives only the parts, and the answer is their sum. For five (2, 10, 12, 19 and 43) it states no total, so the answer is `null`. A difference from the registry is not always an error, because enrolled, randomized and analyzed counts can differ for good reasons.

The abstracts belong to their publishers. Do not republish the `documents` folder that `download.py` makes. The trial numbers and the registry's counts come from [ClinicalTrials.gov](https://clinicaltrials.gov), as they stood on 24 December 2026, and are unchanged.
