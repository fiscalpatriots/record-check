"""Mark answers right, wrong or "cannot read", and list the answers that moved between two runs."""
import re
from collections import Counter

from .cases import NO_ANSWER, RecordCheckError, fingerprint, flat, has_answer, is_number, is_text, one_line, read_json
from .readers import CANNOT_READ

RUN_FORMAT = "record-check run 1"
RIGHT, WRONG = "right", "wrong"
RESULTS = (RIGHT, WRONG, CANNOT_READ)

# What a moved answer means, most serious first.
HARMFUL = "right answer turned wrong"
UNFOUNDED = "answer given where the document states none"
LOST = "right answer lost"
NEW_WRONG = "new wrong answer"
STILL_WRONG = "wrong before and after"
BETTER = "better"
UNREAD = "needs a person to read"  # the answer moved, and the case file has no answer to judge it by
KINDS = {
    (RIGHT, WRONG): HARMFUL,
    (RIGHT, CANNOT_READ): LOST,
    (CANNOT_READ, WRONG): NEW_WRONG,
    (WRONG, WRONG): STILL_WRONG,
    (WRONG, RIGHT): BETTER,
    (CANNOT_READ, RIGHT): BETTER,
    (WRONG, CANNOT_READ): BETTER,
}
ORDER = [HARMFUL, UNFOUNDED, LOST, NEW_WRONG, UNREAD, STILL_WRONG, BETTER]

# --fail-on: which moves make the check fail. A move that nobody can judge yet fails it always.
FAIL_ON = {
    "wrong-only": {HARMFUL, UNFOUNDED, UNREAD},
    "right-lost": {HARMFUL, UNFOUNDED, LOST, UNREAD},
    "worse": {HARMFUL, UNFOUNDED, LOST, NEW_WRONG, UNREAD},
    "any": set(ORDER),
}
DEFAULT_FAIL_ON = "right-lost"


def _form(answer, key):
    """The form in which two answers are compared. If the case file holds a number, "2,393" and 2393 are the same."""
    if is_number(key):
        if is_number(answer):
            return answer
        text = str(answer).strip()
        if re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", text):
            text = text.replace(",", "")
        if re.fullmatch(r"-?\d{1,300}", text):  # Python may refuse to convert thousands of digits
            return int(text)
        if re.fullmatch(r"-?\d{1,300}\.\d+", text):
            return float(text)
    return flat(str(answer))


def same(a, b, key):
    if a is None or b is None:
        return a is b
    return _form(a, key) == _form(b, key)


def moved(a, b, case):
    """Whether two answers differ. With no answer on file, they are the same only if they would be so whichever is right.

    So "2,393" and "2393" count as moved until a person has read the document. A needless flag costs one reading; a
    move that is not shown could cost more."""
    if has_answer(case):
        return not same(a, b, case["answer"])
    return not (same(a, b, a) and same(a, b, b))


def judge(answer, key):
    """key is the answer in the case file. None means the document does not state it, so any answer is wrong."""
    if answer is None:
        return CANNOT_READ
    return RIGHT if same(answer, key, key) else WRONG


def make_run(data, results, reader, made_with):
    keys = {c["id"]: c["answer"] for c in data["cases"] if has_answer(c)}

    def judged(r):  # "expected" is left out when there is no answer on file; null would mean "not stated"
        if r["id"] not in keys:
            return {**r, "result": NO_ANSWER}
        return {**r, "expected": keys[r["id"]], "result": judge(r["answer"], keys[r["id"]])}

    return {
        "format": RUN_FORMAT,
        "made_with": made_with,
        "reader": reader,
        "cases": data["name"],
        "cases_fingerprint": fingerprint(data),
        "results": [judged(r) for r in results],
    }


def usable(answer):
    return answer is None or is_number(answer) or is_text(answer)


def load_run(path, data):
    run = read_json(path)
    if not isinstance(run, dict) or run.get("format") != RUN_FORMAT:
        raise RecordCheckError(f'{path} is not a saved run (expected "format": "{RUN_FORMAT}")')
    if run.get("cases") != data["name"]:
        raise RecordCheckError(
            f"{path} was made with the cases \"{one_line(run.get('cases'))}\", not \"{one_line(data['name'])}\"")
    try:
        ids = [r["id"] for r in run["results"]]
        complete = all(is_text(r["id"]) and r["id"].isprintable() and usable(r["answer"])
                       and ("expected" in r or r.get("result") == NO_ANSWER)
                       for r in run["results"])
    except (KeyError, TypeError):
        ids, complete = [], False
    if not complete or len(set(ids)) != len(ids):
        raise RecordCheckError(f"{path} is damaged: every result needs one id, an answer and the expected answer")
    return run


def count(data, run):
    """How many answers are right, wrong and "cannot read", using the answers now in the case file."""
    got = {r["id"]: r["answer"] for r in run["results"]}
    return Counter(judge(got[c["id"]], c["answer"]) if has_answer(c) else NO_ANSWER
                   for c in data["cases"] if c["id"] in got)


def count_other(data, run):
    """How many answers equal the other record named in the case. This compares; it does not judge."""
    got = {r["id"]: r["answer"] for r in run["results"]}
    tally = Counter()
    for c in data["cases"]:
        if c.get("other_record") and c["id"] in got:
            answer, other = got[c["id"]], c["other_record"]["answer"]
            tally[CANNOT_READ if answer is None else "equal" if same(answer, other, other) else "different"] += 1
    return tally


def moves(data, before, now):
    """Every answer that differs between two runs, most serious first."""
    old = {r["id"]: r for r in before["results"]}
    new = {r["id"]: r for r in now["results"]}
    found = []
    for c in data["cases"]:
        a, b = old.get(c["id"]), new.get(c["id"])
        if a is None or b is None or not moved(a["answer"], b["answer"], c):
            continue
        if not has_answer(c):
            kind = UNREAD
        else:
            kind = KINDS[judge(a["answer"], c["answer"]), judge(b["answer"], c["answer"])]
            if kind == NEW_WRONG and c["answer"] is None:  # "cannot read" was the right response here
                kind = UNFOUNDED
        found.append({"kind": kind, "case": c, "before": a, "now": b})
    return sorted(found, key=lambda m: ORDER.index(m["kind"]))


def wrong_in_both(data, before, now):
    """Ids of cases that both runs got wrong. A plain comparison of saved outputs cannot show these."""
    old, new = ({r["id"]: r["answer"] for r in run["results"]} for run in (before, now))
    return [c["id"] for c in data["cases"] if has_answer(c) and c["id"] in old and c["id"] in new
            and judge(old[c["id"]], c["answer"]) == judge(new[c["id"]], c["answer"]) == WRONG]


def left_out(data, before, now):
    """Ids of cases that are in the case file and in the earlier run, but not in the later run."""
    old, new = ({r["id"] for r in run["results"]} for run in (before, now))
    return [c["id"] for c in data["cases"] if c["id"] in old and c["id"] not in new]


def key_changes(data, run):
    """Cases whose answer was changed or taken out of the case file since this run was saved."""
    keys = {c["id"]: show(c["answer"]) if has_answer(c) else NO_ANSWER for c in data["cases"]}
    answers = {c["id"]: c["answer"] for c in data["cases"] if has_answer(c)}
    out = []
    for r in run["results"]:
        if r["id"] not in keys:
            out.append(f"{r['id']}: taken out of the case file")
        elif "expected" not in r:  # no answer was on file then, so one added since is not a change
            continue
        elif r["id"] not in answers or r["expected"] != answers[r["id"]]:
            out.append(f"{r['id']}: the case file said {show(r['expected'])}, now says {keys[r['id']]}")
    return out


def show(answer):
    return "no answer" if answer is None else one_line(answer)
