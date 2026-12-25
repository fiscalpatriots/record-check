"""Load, check and fingerprint a case file. The format is described in CASE-FILE.md."""
import hashlib
import html
import json
import math
import re
import unicodedata
from pathlib import Path, PureWindowsPath

FORMAT = "record-check cases 1"

# Each status, and how many different people must be listed under read_by before a case may claim it.
NOT_CONFIRMED = "not confirmed by a person"
AFTER_SEEING = "confirmed by one person after seeing another answer"  # reported apart: it is not independent
PEOPLE_NEEDED = {NOT_CONFIRMED: 0, AFTER_SEEING: 1, "confirmed by one person": 1, "confirmed by two people": 2}
NO_ANSWER = "no answer on file"  # nobody has read the document yet, so the case holds a question and no answer


class RecordCheckError(Exception):
    """A problem that stops the check from giving a result. The command line exits with code 2."""


def one_line(text, limit=200):
    """Text from a file or a reader, made safe to print: one line, no control characters, not too long."""
    line = " ".join("".join(c if c.isprintable() else " " for c in str(text)).split())
    return line if len(line) <= limit else line[:limit] + " ..."


def _each_field_once(pairs):
    """Refuse a field written twice. A person would read the first one, and Python keeps the last without a word."""
    fields = {}
    for name, value in pairs:
        if name in fields:
            raise ValueError(f'"{one_line(name)}" is written twice in the same place')
        fields[name] = value
    return fields


def _refuse(word):
    raise ValueError(f"{word} is not a number")


def read_json(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            data = json.load(f, object_pairs_hook=_each_field_once, parse_constant=_refuse)
        json.dumps(data, ensure_ascii=False).encode("utf-8")  # fails on half a character, such as "\ud83d" alone
        return data
    except FileNotFoundError:
        raise RecordCheckError(f"file not found: {path}") from None
    except UnicodeDecodeError:
        raise RecordCheckError(f"{path} is not UTF-8 text. Open it in a text editor and save it as UTF-8.") from None
    except (ValueError, OSError, RecursionError) as e:  # ValueError covers bad JSON
        raise RecordCheckError(f"cannot read {path}: {e}") from None


def write_json(path, data):
    """The old file is touched only when the new text is ready, so text that cannot be saved does no harm to it."""
    try:
        ready = (json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")
        Path(path).write_bytes(ready)
    except (ValueError, OSError) as e:
        raise RecordCheckError(f"cannot write {path}: {e}") from None


def is_number(value):
    """A whole or decimal number. Infinity and "not a number" are not answers."""
    return math.isfinite(value) if isinstance(value, float) else isinstance(value, int) and not isinstance(value, bool)


def is_text(value):
    return isinstance(value, str) and value.strip() != ""


def flat(text):
    """The form in which texts are compared. Capitals, extra spaces and the way an accent is stored do not matter."""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text)).strip().casefold()


def has_answer(case):
    """False if nobody has read the document yet. An answer of null is an answer: the document does not state it."""
    return "answer" in case


def confirmed(case):
    """True if at least one person has read the answer."""
    return PEOPLE_NEEDED.get(case.get("status"), 0) > 0


def unread_problems(case):
    """A case that says "no answer on file" must not hold parts of one, or a slip would hide an answer."""
    extra = [name for name in ("answer", "supporting_words", "read_by")
             if (name in case if name == "answer" else case.get(name))]
    return [f'status says "{NO_ANSWER}" but the case has {" and ".join(extra)}'] if extra else []


def case_problems(case):
    """Everything wrong with one case, as a list of sentences."""
    bad = []
    doc = case.get("document")
    if not isinstance(doc, dict) or not is_text(doc.get("id")) or not is_text(doc.get("file")):
        bad.append("document needs an id and a file")
    else:
        parts = PureWindowsPath(doc["file"])  # understands both kinds of slash
        if parts.drive or parts.root or ".." in parts.parts or not parts.parts:
            bad.append("document file must be a plain name inside the documents folder")
        mark = doc.get("sha256")
        if mark and not (isinstance(mark, str) and re.fullmatch(r"[0-9a-fA-F]{64}", mark)):
            bad.append("sha256 must be the 64 characters that freeze writes (delete that line and freeze again)")
    if not is_text(case.get("question")):
        bad.append("question is missing")
    if case.get("status") == NO_ANSWER:
        return bad + unread_problems(case)
    if "answer" not in case:
        bad.append("answer is missing (write null if the document does not state it)")
    answer = case.get("answer")
    if not (answer is None or is_number(answer) or is_text(answer)):
        bad.append('answer must be a number, text such as "yes", or null')
    words = case.get("supporting_words", [])
    if not isinstance(words, list) or not all(is_text(w) for w in words):
        bad.append("supporting_words must be a list of quotes")
    elif answer is not None and not words:
        bad.append("supporting_words must quote the document when there is an answer")
    readers = case.get("read_by")
    if not isinstance(readers, list) or not readers or not all(
        isinstance(r, dict) and is_text(r.get("who")) and is_text(r.get("how")) and isinstance(r.get("person"), bool)
        for r in readers
    ):
        bad.append("read_by must list who read the document, how, and whether that is a person (true or false)")
        readers = []
    if any(not isinstance(r.get("saw_another_answer", False), bool) or
           ("replaced_status" in r and "replaced_answer" not in r) for r in readers):
        bad.append("saw_another_answer must be true or false, and replaced_status needs a replaced_answer")
    status = case.get("status")
    if not isinstance(status, str) or status not in PEOPLE_NEEDED:
        bad.append("status must be one of: " + "; ".join([*PEOPLE_NEEDED, NO_ANSWER]))
    else:
        people = {flat(r["who"]) for r in readers if r["person"]}
        if len(people) < PEOPLE_NEEDED[status]:
            bad.append(f'status says "{status}" but read_by names {len(people)} different people')
    other = case.get("other_record")
    if other is not None and not (isinstance(other, dict) and is_text(other.get("source")) and "answer" in other):
        bad.append("other_record needs a source and an answer")
    return bad


def sample_problems(samples):
    """Everything wrong with the recorded random draws, as a list of sentences."""
    good = isinstance(samples, list) and all(
        isinstance(s, dict) and is_text(s.get("seed")) and isinstance(s.get("documents"), list)
        and all(is_text(d) for d in s["documents"]) and s.get("size") == len(s["documents"])
        and is_number(s.get("drawn_from")) for s in samples)
    return [] if good else ["samples must be the list that record-check sample writes (delete it and draw again)"]


def fingerprint(data):
    """SHA-256 of everything in the file except the fingerprint itself. Layout and field order do not matter."""
    rest = {k: v for k, v in data.items() if k != "fingerprint"}
    text = json.dumps(rest, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_cases(path, check_fingerprint=True):
    data = read_json(path)
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise RecordCheckError(f'{path} is not a case file (expected "format": "{FORMAT}")')
    cases = data.get("cases")
    if not is_text(data.get("name")) or not isinstance(cases, list) or not cases:
        raise RecordCheckError(f"{path} needs a name and at least one case")
    bad, seen = [], set()
    for n, case in enumerate(cases, 1):
        name = case.get("id") if isinstance(case, dict) else None
        if not is_text(name) or not name.isprintable():
            bad.append(f"case number {n}: id is missing, or is not one line of ordinary characters")
            continue
        if name in seen:
            bad.append(f"{name}: this id is used twice")
        seen.add(name)
        bad += [f"{name}: {b}" for b in case_problems(case)]
    bad += sample_problems(data.get("samples", []))
    if bad:
        raise RecordCheckError(f"{path} has {len(bad)} problem(s):\n  " + "\n  ".join(bad))
    if check_fingerprint and "fingerprint" in data and data["fingerprint"] != fingerprint(data):
        raise RecordCheckError(
            f"{path} has changed since it was frozen.\n"
            "  Look at what changed (git diff shows it). If the change is right, run: record-check freeze"
        )
    return data


def document_path(folder, case):
    """Both kinds of slash work on every system, so a case file written on Windows also runs on Mac and Linux."""
    return Path(folder, *PureWindowsPath(case["document"]["file"]).parts)


def document_text(path):
    """The document as text. Line endings are made the same, so a copy gives one result on every system.

    A file that is empty or not plain text stops the run, so that it never looks like "cannot read"."""
    try:
        with open(path, encoding="utf-8-sig") as f:  # drops the invisible mark that some Windows programs put first
            text = f.read()
    except UnicodeDecodeError:
        text = None
    except OSError as e:
        raise RecordCheckError(f"cannot read {path}: {e}") from None
    if text is None or "\0" in text:  # text saved as UTF-16 can hold "\0" and still pass for UTF-8
        raise RecordCheckError(f"{path} is not plain UTF-8 text. This version reads text files only.")
    if not text.strip():
        raise RecordCheckError(f"{path} is empty. If it was converted from a PDF, the conversion found no text.")
    return text


def document_fingerprint(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_documents(data, folder):
    """{case id: text}. Stops if a document is missing, so that a missing file never looks like "cannot read"."""
    missing = [c for c in data["cases"] if not document_path(folder, c).is_file()]
    if missing:
        first, how = one_line(missing[0]["document"]["file"]), data.get("how_to_get_documents")
        raise RecordCheckError(
            f"{len(missing)} of {len(data['cases'])} documents are not in {folder} (first: {first})."
            + (f"\n  To get them: {one_line(how)}" if how else "")
        )
    return {c["id"]: document_text(document_path(folder, c)) for c in data["cases"]}


def changed_documents(data, texts):
    """Ids of cases whose document is not the text the answer was read from."""
    return [c["id"] for c in data["cases"] if c["document"].get("sha256")
            and c["document"]["sha256"].lower() != document_fingerprint(texts[c["id"]])]


def words_in_document(words, text):
    """True if the quoted words are in the document. Page markup such as <h4> or <sub> is ignored.

    A quote may not begin or end inside a number: "40 patients" is not in "640 patients"."""
    quote = flat(words)
    pattern = (r"(?<!\d)(?<!\d[.,])" if quote[0].isdigit() else "") + re.escape(quote)
    pattern += r"(?!\d|[.,]\d)" if quote[-1].isdigit() else ""
    without = [html.unescape(re.sub(r"</?[A-Za-z][^<>]*>", gap, text)) for gap in (" ", "")]
    return any(re.search(pattern, flat(form)) for form in [text] + without)


def freeze(data, texts=None):
    """A copy of the case file that carries its fingerprint, and one for each document that had none."""
    data = json.loads(json.dumps(data))
    for case in data["cases"]:
        if texts and not case["document"].get("sha256"):
            case["document"]["sha256"] = document_fingerprint(texts[case["id"]])
    data.pop("fingerprint", None)
    mark = fingerprint(data)
    cases = data.pop("cases")
    return {**data, "fingerprint": mark, "cases": cases}
