# Changelog

## 0.2.0, 25 December 2026, not released

First version of reading on demand. AI tools wrote it, its tests and its pages on one day. No software professional has reviewed it, and no outside team has tried it.

- A case may now hold a document and a question and no answer. Its status is "no answer on file".
- `compare` and `run --against` list every moved answer that has none on file as "needs a person to read", and the check fails until someone has read it, whatever `--fail-on` says. Moved answers with a confirmed answer are judged as before. The two answers of an unread case are not printed unless you add `--show-answers`, so that the person can read first.
- `confirm` records what a person read: the answer, a quote, who, when, how, and whether they had seen another answer. It sets the status, looks the quote up if the document is there, and refuses to change a different answer without `--replace`.
- `sample` draws documents at random and records the seed and the draw in the case file.
- Each of these reports has a short line: readings used so far, moved answers judged automatically, and moved answers still needing a person.
- A moved answer judged by one that no person has confirmed, such as an AI tool's, is judged as before and is now also named as needing a person. Whether the check passes on it has not changed.
- A worked example on the 50 trials that starts with no answers. It replays answers already on file; no new person read anything.
- Files: a case file or a saved run that uses the new parts cannot be read by 0.1.0. Files made with 0.1.0 still work.

## 0.1.0, 25 December 2026

First working version.

- `run`: run a Python function or any command on every case and report right, wrong or "cannot read."
- `run --against` and `compare`: list every answer that moved since a saved run, mark each right answer that turned wrong, and fail an automated check.
- `freeze` and `verify`: give a case file a fingerprint, and check the file, its documents and the words quoted from them.
- A clinical trial example with 50 trials and two rule versions. An AI tool read its answers, and a second one from another company, working blind, gave the same answer on 49 of 50. One person, Khaled Alkurd, then made a quick check of all 50 on a page that showed none of the AI tool's answers. His first answers agreed on 45 of 50. He changed the other five after seeing the AI tool's answers, so 45 is the independent count.
- A status for an answer that a person confirmed only after seeing another one, "confirmed by one person after seeing another answer". Reports count it on a line of its own. The five trial answers above carry it.
- Every report prints the caution that "right" means only "equal to the answer in the case file", whatever the status.
- A made-up example that needs no download.
- Tests, and a workflow file for GitHub Actions. All seven jobs passed on 25 December 2026: Windows, Mac and Linux with Python 3.9 and 3.14, and the trial example on Linux. That run came just before the record of who read the answers was added to the case file, the pages and the tests, and before the new status, the caution on every report and the new default below.

Corrected before release, after a separate AI session installed it from the README and tried to break it:

- A Python function under test now runs in a process of its own with a time limit. Before, one that hung was never stopped, and one that ended its program with code 0 looked like a passed check.
- An answer given where the document states none now fails the check. The last line now says when answers got worse without failing the check, and such a run no longer replaces the saved run.
- `compare` fails when the later run leaves out a case.
- `--save` refuses to write over a file that is not a saved run, such as the case file.
- Case files with a field written twice, documents that are empty or in another encoding, commands that print nothing or text in another encoding, and quotes that begin or end inside a number are refused.
- Commands are found as the terminal finds them on Windows, and a command that takes too long is stopped with everything it started.
- The download script fetches again a file that was cut short.

Corrected before release, after a pilot of 24 more AI rewrites of the trial rule, on 25 December 2026:

- A right answer that becomes "cannot read" now fails the check by default, and those answers are named on a line of their own. The pilot found the fault: three rewrites turned 1, 14 and all 32 right answers into "cannot read", and the check passed all three.
- `--fail-on wrong-only` keeps the old behavior. The new default is called `right-lost`. The old name, `harmful`, is gone, so a command that uses it stops with a message instead of changing its meaning.

AI tools wrote this version. No software professional has reviewed it.
