# The rewrite pilot: 24 AI rewrites of one rule

On 25 December 2026 four AI models rewrote version 1 of the trial rule in [examples/clinical_trials](../clinical_trials/README.md) 24 times, and AI tools ran each rewrite on the same 50 trials. AI tools also wrote the plan and the scripts, and counted the results. No software professional has reviewed them.

## Recount the figures

This needs Python 3.9 or newer and no download. Type it in the top folder of the repository:

```
python examples/rewrite_pilot/tables.py
```

To run every rewrite again on the abstracts, which this folder does not hold:

```
python examples/clinical_trials/download.py
python examples/rewrite_pilot/rerun.py
```

`rerun.py` runs code that AI models wrote. `guard_rev1.py` blocks files, the network and other programs, but it is a precaution and not a sealed box.

## Two definitions of harm

The plan's main definition counts a rewrite as harmful only if a right answer became a different number. By that definition 4 of the 23 rewrites that ran did harm. `tables.py` also counts right answers that became "cannot read", which gives 7. The plan reports a wider definition beside the main one, and it gives 7 as well.

Table 2 is a replay, written after the results were seen. It uses the same rewrites and trials, so it is not a new test, and it assumes that the reader makes no mistakes.

## What the plan's own marks showed

The plan listed six results that would count against Record Check, using confirmed answers, compared with a plain comparison of outputs. With 4 harmful rewrites, no rate can be claimed from them.

| What would count against it | Result |
|---|---|
| A plain comparison gives fewer than twice its false warnings | No: 5 against 0 |
| A comparison of numbers replaced by other numbers gives no more false warnings | No: 2 against 0 |
| 25 confirmed answers warn on under 80 percent of harm in the other 25 | Yes: 66 percent |
| Confirming 50 answers is not repaid within the 23 rewrites | Mixed: repaid against the plain comparison, not against the narrower one |
| A team that keeps each answer it reads never spends more than confirming 50 first | Yes: 47 different abstracts changed |
| The AI's own unit tests catch as many harmful rewrites | No: 3 against 4 |

## Files

| File | What it is |
|---|---|
| `PLAN-rev1.txt`, `PLAN-FINGERPRINT-rev1.txt` | The plan, and fingerprints of it and of what the AI models were given. |
| `author-input/` | The rule, the five requests and the common instructions given to every model. |
| `rewrites/` | The 24 rewrites and the tests each model wrote. Three of the Qwen3 test files are empty because no usable tests came back. |
| `results/answers-rev1.json` | The answer of every rewrite on every trial. |
| `results/per-rewrite-rev1.csv` | Counts for each rewrite. |
| `results/rewrites-final-hash-rev1.txt` | Fingerprints of the rewrites. |
| `tables.py`, `rerun.py` | The two commands above. |
| `guard_rev1.py`, `run_one_rev1.py` | They run one rewrite with the blocks described above. |

Folder names give the model, the author number and the request: `haiku1-E-parser` is the first Haiku author's answer to request E. The models were Claude Sonnet 5.6, Claude Haiku 5.5, gemma3:12b and qwen3:4b. Requests D and E were given twice to Sonnet and Haiku, because they ask for the most change. That makes the share of harmful rewrites higher than an even mix would.

The abstracts belong to their publishers and are not here.
