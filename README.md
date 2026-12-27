# Record Check

Record Check tests programs that read a stated fact out of many documents, such as how many people a study enrolled. You give it documents, questions and answers that people have read. It runs your program on every case, reports each answer as right, wrong or "cannot read," and fails the check when a right answer turns wrong or becomes "cannot read."

You can also start with no answers. Then it compares two versions of your program and lists the documents whose answer moved. A person reads those, and each answer they record is used in every later comparison.

**Status: version 0.2.0, an early version.** AI tools wrote the code, the tests and these pages. A separate AI session, new to the project, followed this page for version 0.1.0, tried to break the package and corrected what it found. The parts added in 0.2.0, which are starting with no answers, `confirm` and `sample`, have not had even that. No outside team has tried them. No software professional has reviewed any of it.

**Who read the 50 answers in the clinical trial example.** An AI tool read them first. Then one person, Khaled Alkurd, made a quick check of all 50 abstracts: he looked for the number and read the words around it, on a page that showed none of the AI tool's answers. **His first answers agreed with the AI tool's on 45 of 50.** He then looked at the other five with both answers in front of him, and the AI tool's marked as recommended, and changed all five to the AI tool's. So the independent figure is 45, not 50. He had earlier read the pilot's report, which prints numbers for seven of the trials. This was not a full read, and no second person has checked the answers.

## A first result in five minutes

You need Python 3.9 or newer. Nothing else is installed with it. Open a terminal in this folder.

**1. Install.** On Windows, use the Command Prompt. If your window is PowerShell, type `cmd` first, because PowerShell often refuses to turn an environment on. On Mac or Linux, this first command may need `python3` in place of `python`.

```
python -m venv .venv
```

Then turn the environment on. On Windows, type `.venv\Scripts\activate`. On Mac or Linux, type `source .venv/bin/activate`. The line you type on now begins with `(.venv)`. If it does not, stop here, because the next command would install into your main copy of Python. Then:

```
pip install .
```

**2. See a rewrite lose a right answer.** An AI tool wrote a rule that reads enrollment from trial abstracts, then rewrote it. This compares their saved answers on 50 real trials. It needs no download.

```
record-check compare examples/clinical_trials/runs/version-1.json examples/clinical_trials/runs/version-2.json --cases examples/clinical_trials/cases.json
```

Part of what it prints:

```
Answers in the case file: 45 of 50 confirmed by one person.
Answers in the case file: 5 of 50 confirmed by one person after seeing another answer.
CAUTION: here "right" means only "equal to the answer in the case file".

Compared with the answers in the case file      before       now
  right                                             32        34
  wrong                                              6         5
  cannot read                                       12        11

5 answers moved.
  trial-26  2393 -> 1267  RIGHT ANSWER TURNED WRONG
      note: 2393 patients randomised; 1267 is the number of men
Readings used so far: 55. Moved answers judged automatically: 5. Moved answers still needing a person: 0.

CHECK FAILED: 1 right answer turned wrong. A person should look before this change goes in.
```

The five on a line of their own are the answers that he changed after seeing the AI tool's. The report also says that the case file changed since the runs were saved. That change is the record of who read the answers. No answer changed. The 55 readings are his 50, and a second look at five.

**3. See that the unit tests did not notice.** The same AI tool wrote 14 unit tests for both versions.

```
python examples/clinical_trials/unit_tests_by_ai_rev1.py
```

Both versions pass 13 of 14 and fail the same one. The total score also went up, from 32 to 34. Only the documents show the lost answer.

**4. Run a reader yourself.** This uses five made-up texts, so it needs no download. The second command fails on purpose.

```
record-check run examples/made_up/cases.json --reader examples/made_up/reader_before.py:read
record-check run examples/made_up/cases.json --reader examples/made_up/reader_after.py:read --against examples/made_up/runs/before.json
```

**5. Run the trial rules on the real abstracts, when you have time.** The download took one to three minutes on 25 December 2026; the public service can be faster or slower. The second command fails on purpose.

```
python examples/clinical_trials/download.py
record-check run examples/clinical_trials/cases.json --reader examples/clinical_trials/enrol_rule_v2.py:read --against examples/clinical_trials/runs/version-1.json
```

[examples/clinical_trials](examples/clinical_trials/README.md) explains the pilot and where each number comes from.

[examples/rewrite_pilot](examples/rewrite_pilot/README.md) holds 24 more AI rewrites of the same rule, with one command that recounts the results.

[An AI rewrite scored better and still broke a right answer](docs/what-an-ai-rewrite-broke.md) tells the story of both pilots in plain words.

## Test your own program

**Choose where to work.** Keep the environment on and go to the folder of your own project. If your program has an environment of its own, turn that one on instead, and install Record Check there with `pip install` and the path of this folder.

**Write a case file.** Each case names a document, a question, the answer, the page and words that support it, and who read it and how. [CASE-FILE.md](CASE-FILE.md) has a short example to copy, and says how to write numbers, dates and units. Put the documents, as plain text files, in a folder called `documents` beside it.

**Connect your program.** It can be fixed rules or a call to an AI model. Use either form:

- A Python function: `--reader my_reader.py:read`. It receives the text and returns a number, a text such as "yes", or `None` for "cannot read." If it has an argument called `question`, it receives that too. It may also return `(answer, reason, quoted words)`. [reader_before.py](examples/made_up/reader_before.py) is a short one to copy.
- Any command: `--command "node my_reader.js"`. The document arrives on standard input as UTF-8 text, and the question in the environment variable `RECORD_CHECK_QUESTION`. The command prints the answer, or `cannot read`, and nothing else, also as UTF-8. It is started directly, so for a chain of programs write `sh -c "..."`, or `cmd /c "..."` on Windows. Do not put a password or key in the command, because a saved run keeps it.

Record Check never passes the answer to your program. If your program crashes, ends early, or takes more than 120 seconds on a document, the check stops with exit code 2. None of these is counted as "cannot read." To change the limit, add `--timeout` and a number of seconds.

**If nobody has read the documents yet,** see [Start with no answers](#start-with-no-answers) below.

**Freeze the cases, then save a first run.** `verify` looks for each quote in its document. `freeze` writes a fingerprint of the case file and of every document into the case file, so that a later change shows.

```
record-check verify cases.json
record-check freeze cases.json
record-check run cases.json --reader my_reader.py:read --save saved-run.json
```

**Add the check to your project.** Commit the case file and the saved run. Your automated checks must install Record Check and have the documents. If you may not publish the documents, let the checks fetch them first. Then they need one line:

```
record-check run cases.json --reader my_reader.py:read --against saved-run.json
```

[.github/workflows/checks.yml](.github/workflows/checks.yml) shows this for GitHub Actions. To accept a change after a person has looked, save a new run without `--against`. With `--against`, a run in which any answer got worse does not replace the run it was compared with.

## Start with no answers

This part is new in 0.2.0 and has been tried only on this package's own examples.

**1. List the documents and the question,** each with the status "no answer on file". [CASE-FILE.md](CASE-FILE.md) shows one. You write this list yourself; no command makes it yet. Then freeze it and save a run of your program as it is today.

```
record-check freeze cases.json
record-check run cases.json --reader my_reader.py:read --save saved-run.json
```

**2. If you can, read a random sample first.** It looks for errors that your program makes today, which no comparison of two versions can show. The seed goes into the case file, so anyone can repeat the draw. Leave out `--seed` to have one made.

```
record-check sample cases.json --size 10 --seed 2027
```

**3. After a change, compare.** The report lists every document whose answer moved and that nobody has read. The check fails until someone has.

```
record-check run cases.json --reader my_reader.py:read --against saved-run.json
```

**4. Read each listed document and record what it says.** The report does not print the program's two answers, so that they do not influence the person. `--show-answers` prints them. The command asks which it was, and [CASE-FILE.md](CASE-FILE.md) says what status follows.

```
record-check confirm cases.json paper-01 --answer 120 --words "A total of 120 patients were enrolled" --who "Reader A" --how "read page 3" --saw-no-other-answer
```

If the document states no answer, write `--not-stated` in place of `--answer`.

**5. Compare again.** The answers just recorded are now used, in this comparison and in every later one. Each report has a line such as:

```
Readings used so far: 5. Moved answers judged automatically: 5. Moved answers still needing a person: 0.
```

The [clinical trial example](examples/clinical_trials/README.md#starting-with-no-answers) shows these steps on 50 trials. It replays answers that were already on file.

## What stops a change

| Exit code | Meaning |
|---|---|
| 0 | The check passed. Without a `documents` folder, `verify` looks only at the case file, and says so. |
| 1 | The check failed. A right answer turned wrong or became "cannot read", the program now gives an answer where the document states none, an answer moved and nobody has read that document yet, or an answer in the case file was changed or taken out since the saved run. `compare` also fails when the later run leaves out a case. `verify` fails when a document has changed or does not hold the words quoted from it. |
| 2 | The check could not be run, for example because a document is missing, the program crashed, or the case file no longer matches its fingerprint. |

`--fail-on` sets which moved answers fail the check. Every answer that moved is listed whatever you choose, and right answers that became "cannot read" are also named on a line of their own.

| Option | A right answer turned wrong, or an answer where the document states none | A right answer became "cannot read" | "Cannot read" became a wrong answer | Any other move |
|---|---|---|---|---|
| `--fail-on right-lost` (the default) | fails | fails | passes | passes |
| `--fail-on wrong-only` | fails | passes | passes | passes |
| `--fail-on worse` | fails | fails | fails | passes |
| `--fail-on any` | fails | fails | fails | fails |

A moved answer with none on file fails the check under every option, because nobody can say yet whether it did harm.

Choose `wrong-only` if your team accepts a program that reads less, as long as it does not read wrongly. When the check passes although answers got worse, its last line says so.

`--fail-on any` is a plain comparison of saved outputs, which needs no confirmed answers and would have caught this rewrite too. The answers add two things: they show which of the five moves did harm, and they show the four trials that both versions got wrong.

## Limits

- **The evidence is small.** The example here has 50 trials, one rewrite and one harmful change. It does not show that this check finds more than a plain comparison, or that confirming answers pays for itself.
- **A second pilot did not settle that either.** On 25 December 2026, AI tools made 24 more rewrites of version 1 and ran and counted the test on the same 50 trials. No person has checked its counts. Its plan, rewrites and saved answers are in [examples/rewrite_pilot](examples/rewrite_pilot/README.md), and `python examples/rewrite_pilot/tables.py` recounts them. Of the 23 rewrites that ran, four turned a right answer wrong. Three more only made right answers unreadable, so seven did harm if a lost answer counts as harm. One of them repeated the 2,393 to 1,267 error while passing all of its own tests. Record Check caught all four, but so did a plain comparison of outputs, which needs no confirmed answers. The plain comparison also gave five false warnings and left 169 answers to inspect, against none and 32 for Record Check. A narrower comparison, which looks only at numbers replaced by other numbers, caught all four too, with two false warnings and 40 answers to inspect, and nothing to confirm first. The answers on file also decided what counted as harm, which favors Record Check. Its figures were counted under the setting now called `wrong-only`, not today's default. Four harmful rewrites are too few to settle anything.
- **Reading on demand has not been shown to work better.** The commands work together on one example, with answers that were already known. That example does not show how people would do with real documents, and a wrong reading would be trusted in every later comparison.
- **A comparison cannot find what did not move.** Reading only flagged documents leaves errors that both versions share. The random sample is there for those, but a small one can miss them. In the trial example, 10 documents showed none of the four.
- **It believes what it is told about a reading.** `confirm` does not know what a person had seen, and it does not know a name is real. It does not keep the first answer of a second reader who disagrees; it only refuses it. Settling a difference is left to you.
- **One person at a time.** If two people run `confirm` on the same file at the same moment, one entry can be lost.
- **One kind of worse answer passes by default.** If the document states the answer, and the program used to say "cannot read" but now gives a wrong one, the check lists it and passes. To stop on these, use `--fail-on worse`.
- **The example answers had one quick check by one person.** The AI tool that first read them also wrote both rules, and it had seen the registry numbers. The person who checked them owns this project, and five of his first answers were different. Do not use them as a standard for other work.
- **"Right" means equal to the case file.** If the case file is wrong, so is the report. Every report says so, whoever confirmed the answers. It begins with how many were confirmed, by how many people, and how many only after the person had seen another answer. It does not say how carefully they read; `read_by` in the case file does.
- **The tool cannot tell whether a person really read a document.** It only refuses "confirmed by two people" unless the case names two different people.
- **It does not hide the answers.** They are in the case file, so a program that opens that file can copy them.
- **It runs your program as it is.** Nothing holds that program back, so do not run a reader that you do not trust.
- **A fingerprint shows that something changed. It is not a signature.** Someone who edits an answer can freeze the file again. The saved run still shows the old answer, unless that is replaced too, so review changes to both files.
- **Few cases miss things.** The first 20 trials alone would have missed this error.
- **Text only.** Documents must be plain UTF-8 text files, so convert PDFs first. It does not handle scanned images. Boxes work only if they appear in the text, such as `[X] Yes`.
- **One fact at a time.** Each answer is one number or one short text, and it must match exactly. The tool does not judge a study's reasoning.
- **Not tested widely.** On 25 December 2026 the tests of version 0.2.0 passed on GitHub's Windows, Mac and Linux machines, with Python 3.9 and 3.14 on each, and the trial example passed there on Linux. Two of the 136 tests need the downloaded abstracts and were skipped in that run; both passed on Windows 10 with Python 3.9. Earlier, 0.1.0 was run by hand on Windows 10 with Python 3.9, 3.11 and 3.12. No person new to it has timed the five minutes; the commands in steps 1 to 4 took less than one minute on the machine used.

To run the tests of the package, type `python -m unittest` in this folder. They need no download and took about half a minute.

## Not in this version

- Answers confirmed by two people. There are none yet.
- An example from a second field. The planned one is audit reports.
- A page for two people to read documents separately, or a way to settle their differences. `confirm` records one reading at a time.
- A command that makes the first list of documents, or that changes many cases at once.
- An estimate of the error rate from the random sample, with its margin. The report only counts.
- A tested rule for how much to read up front and how much on demand.
- Counts of false warnings by number of cases, and any test of an AI model used as the reader.
- A copy on the Python Package Index. Install it from this folder.

## License

The code and case files are under the [MIT license](LICENSE), copyright 2026 Khaled Alkurd, except for what comes from others:

- The abstracts belong to their publishers and are not here. The case file holds article numbers, answers and quotes of at most 12 words.
- The trial numbers and registry counts come from [ClinicalTrials.gov](https://clinicaltrials.gov), as they stood on 24 December 2026. They are unchanged, and no rights are claimed in them.
