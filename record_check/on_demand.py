"""Reading on demand: record the answer a person read, and draw a random sample of documents to read up front."""
import datetime
import hashlib
import json
import re
from pathlib import PureWindowsPath

from .cases import (AFTER_SEEING, NO_ANSWER, NOT_CONFIRMED, RecordCheckError, case_problems, confirmed, document_fingerprint,
                    flat, freeze, has_answer, one_line, words_in_document)
from .judge import same
from .readers import CANNOT_READ

ONE_PERSON, TWO_PEOPLE = "confirmed by one person", "confirmed by two people"
BY_INDEPENDENT_READERS = {0: AFTER_SEEING, 1: ONE_PERSON, 2: TWO_PEOPLE}
SAMPLE_METHOD = "documents in the order of SHA-256(seed, line feed, file name), first ones taken"


def typed_answer(text):
    """What a person typed, as a number if it is written as one. "2,393" is 2393; "007" and "5 kg" stay text."""
    text = text.strip()
    if flat(text).rstrip(".") in ("", CANNOT_READ):
        raise RecordCheckError("give the answer the document states, or use --not-stated if it states none")
    plain = text.replace(",", "") if re.fullmatch(r"-?[1-9]\d{0,2}(,\d{3})+(\.\d+)?", text) else text
    if re.fullmatch(r"-?(0|[1-9]\d{0,299})", plain):
        return int(plain)
    if re.fullmatch(r"-?(0|[1-9]\d{0,299})\.\d+", plain):
        return float(plain)
    return text


def typed_date(text):
    if text is None:
        return datetime.date.today().isoformat()
    try:
        return datetime.datetime.strptime(text, "%Y-%m-%d").date().isoformat()
    except ValueError:
        raise RecordCheckError(f'"{one_line(text)}" is not a date such as 2027-01-15') from None


def find(data, case_id):
    for case in data["cases"]:
        if case["id"] == case_id:
            return case
    raise RecordCheckError(f'the case file has no case "{one_line(case_id)}"')


def _refrozen(data):
    """The changed case file. One that had a fingerprint gets a new one; one that had none stays without."""
    return freeze(data) if "fingerprint" in data else data


def confirm(data, case_id, answer, who, how, date, saw_another, words=(), page=None, note=None, replace=False,
            text=None):
    """A copy of the case file with one more reading by a person. Returns (copy, the case in it).

    The status follows the readings. An answer read without seeing another one counts as independent, once for each
    person. If a person gives an answer different from the one on file, nothing is written unless replace is set.
    With the text of the document, the quoted words are looked up in it and it gets a fingerprint if it had none."""
    data = json.loads(json.dumps(data))
    case = find(data, case_id)
    entry = {"who": who, "person": True, "how": how, "date": date, "saw_another_answer": saw_another}
    readers = case.get("read_by", [])
    known = any(r["person"] and flat(r["who"]) == flat(who) for r in readers)
    agrees = has_answer(case) and same(answer, case["answer"], case["answer"])
    if has_answer(case) and not agrees:
        if not replace:
            raise RecordCheckError(
                f"nothing written: the case file already holds a different answer for {case_id} ({case['status']}).\n"
                "  Settle which one the document supports. If it is yours, repeat the command with --replace.")
        entry["replaced_answer"], entry["replaced_status"] = case["answer"], case["status"]
        for old in ("supporting_words", "page", "note"):  # they belong to the answer that goes
            case.pop(old, None)
    before = 0
    if agrees:
        before = {ONE_PERSON: 1, TWO_PEOPLE: 2}.get(case["status"], 0)
    # Someone who has read this document before is not a new independent reader, whatever they say they saw.
    status = BY_INDEPENDENT_READERS[min(2, before + (not saw_another and not known))]
    if not agrees:
        case["answer"] = answer
    held = case.get("supporting_words", [])
    case["supporting_words"] = held + [w for w in words if w not in held]
    if page is not None:
        case["page"] = page
    if note is not None:
        case["note"] = note
    case["status"], case["read_by"] = status, readers + [entry]
    bad = case_problems(case)
    if not bad and text is not None:
        mark = document_fingerprint(text)
        if case["document"].setdefault("sha256", mark).lower() != mark:
            bad.append("the document is not the text that the case file was frozen with")
        bad += [f'these words are not in the document: "{one_line(w)}"' for w in case["supporting_words"]
                if not words_in_document(w, text)]
    if bad:
        raise RecordCheckError(f"nothing written for {case_id}: " + "; ".join(bad))
    return _refrozen(data), case


def document_name(case):
    """The document's file name, the same for both kinds of slash."""
    return "/".join(PureWindowsPath(case["document"]["file"]).parts)


def documents(data):
    """{document file: its cases}, in the order of the case file."""
    found = {}
    for case in data["cases"]:
        found.setdefault(document_name(case), []).append(case)
    return found


def draw(names, size, seed):
    """The same names, size and seed give the same draw on every system and in every version of Python.

    A larger size with the same seed keeps the smaller draw and adds to it."""
    return sorted(names, key=lambda n: hashlib.sha256(f"{seed}\n{n}".encode("utf-8")).hexdigest())[:size]


def add_sample(data, size, seed, date):
    """A copy of the case file with one more recorded draw. Returns (copy, the draw, whether it is new)."""
    data = json.loads(json.dumps(data))
    names = documents(data)
    if size > len(names):
        raise RecordCheckError(f"cannot draw {size} documents: the case file has {len(names)}. Nothing was written.")
    for old in data.get("samples", []):
        if old["seed"] == seed and old["size"] == size and old["drawn_from"] == len(names):
            return data, old, False
    chosen = draw(names, size, seed)
    sample = {
        "seed": seed, "size": size, "drawn_from": len(names), "date": date, "method": SAMPLE_METHOD,
        "already_confirmed": sum(all(confirmed(c) for c in names[n]) for n in chosen), "documents": chosen,
    }
    made, samples = data.pop("cases"), data.pop("samples", []) + [sample]
    return _refrozen({**data, "samples": samples, "cases": made}), sample, True  # the cases stay last in the file


def readings(data):
    """How many times a person read a document. Several cases answered in one reading of a document count once."""
    total = 0
    for group in documents(data).values():
        times = {}
        for case in group:
            for who in {flat(r["who"]) for r in case.get("read_by", []) if r["person"]}:
                n = sum(r["person"] and flat(r["who"]) == who for r in case["read_by"])
                times[who] = max(times.get(who, 0), n)
        total += sum(times.values())
    return total


def replaced(data):
    """[(case id, earlier answer, answer now)] for each confirmed answer that a person later replaced."""
    out = []
    for case in data["cases"]:
        for r in case.get("read_by", []):
            if r.get("replaced_status", NOT_CONFIRMED) != NOT_CONFIRMED:
                out.append((case["id"], r["replaced_answer"], case["answer"]))
    return out
