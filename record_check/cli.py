"""The command line. Exit codes: 0 the check passed, 1 the check failed, 2 the check could not be run."""
import argparse
import contextlib
import secrets
import sys
import traceback
from collections import Counter
from pathlib import Path

from . import __version__, cases, judge, on_demand, readers
from .cases import NO_ANSWER, RecordCheckError, confirmed, has_answer, one_line

PASSED, FAILED, NOT_RUN = 0, 1, 2


def some(n, thing):
    return f"{n} {thing}" + ("" if n == 1 else "s")


def tally(kinds):
    """"2 right answers lost; 1 new wrong answer"."""
    return "; ".join(f"{n} " + (kind if n == 1 else kind.replace("answer", "answers", 1)) for kind, n in kinds.items())


def table(title, rows, tallies, heads):
    """A small table: one row for each result, one column for each run."""
    print(f"{title:<44}" + "".join(f"{h:>10}" for h in heads))
    for row in rows:
        print(f"  {row:<42}" + "".join(f"{t[row]:>10}" for t in tallies))
    print()


def print_answers_from(data):
    """Say first who confirmed the answers, so that "right" is never read as more than it is."""
    total = len(data["cases"])
    mark = "matches the file" if "fingerprint" in data else "none yet (run: record-check freeze)"
    print(f"Cases: {one_line(data['name'])}, {some(total, 'case')}. Fingerprint: {mark}.")
    for status, n in Counter(c["status"] for c in data["cases"]).items():
        print(f"No answer on file yet: {n} of {total}." if status == NO_ANSWER else
              f"Answers in the case file: {n} of {total} {status}.")
    for name, old, new in on_demand.replaced(data):
        print(f"A confirmed answer was replaced later: {name}, {judge.show(old)} -> {judge.show(new)}.")
    print('CAUTION: here "right" means only "equal to the answer in the case file".')
    print()


def print_used(data, found=None):
    """The short report line: what people have read so far, and what is left for them."""
    used = f"Readings used so far: {on_demand.readings(data)}."
    if found is None:
        done = sum(confirmed(c) for c in data["cases"])
        print(f"{used} Cases with a confirmed answer: {done} of {len(data['cases'])}.")
    else:
        done = sum(confirmed(m["case"]) for m in found)
        print(f"{used} Moved answers judged automatically: {done}. "
              f"Moved answers still needing a person: {len(found) - done}.")


def print_sample(data, run):
    """Where each recorded random sample stands, and what it shows about the later run."""
    got = {r["id"]: r["answer"] for r in run["results"]}
    groups = on_demand.documents(data)
    for s in data.get("samples", []):
        members = [groups[d] for d in s["documents"] if d in groups]
        left = [one_line(group[0]["id"]) for group in members if not all(confirmed(c) for c in group)]
        line = f"Random sample (seed {one_line(s['seed'])}): {len(members) - len(left)} of {s['size']} documents confirmed."
        if len(members) < s["size"]:
            line += f" {s['size'] - len(members)} no longer in the case file."
        read = [c for group in members for c in group if confirmed(c) and c["id"] in got]
        wrong = [c["id"] for c in read if judge.judge(got[c["id"]], c["answer"]) == judge.WRONG]
        print(line + (f" The later run is wrong on {len(wrong)} of {some(len(read), 'case')} read in it"
                      + (f": {', '.join(wrong)}." if wrong else ".") if read else ""))
        if left:
            print(f"  Still to read: {', '.join(left)}")


def print_unread(found, show_answers):
    """The moved answers that nobody can judge yet. The two answers stay hidden, so that the person can read first."""
    unread = [m for m in found if m["kind"] == judge.UNREAD]
    if not unread:
        return
    print(f"{judge.UNREAD.capitalize()}, because the case file has no answer:")
    for m in unread:
        case, doc = m["case"], m["case"]["document"]
        values = f"  {judge.show(m['before']['answer'])} -> {judge.show(m['now']['answer'])}" if show_answers else ""
        print(f"  {case['id']}{values}  {one_line(doc['id'])}  {one_line(doc.get('url') or doc['file'])}".rstrip())
    if show_answers:
        print("Whoever reads these after seeing the answers above should record it with --saw-another-answer.")
    else:
        print("The two answers are not shown, so that the person can read first (--show-answers prints them).")
    print("To record what the document says: record-check confirm (record-check confirm --help lists the parts)")


def print_counts(data, runs, heads):
    counts = [judge.count(data, r) for r in runs]
    rows = judge.RESULTS + ((NO_ANSWER,) if any(c[NO_ANSWER] for c in counts) else ())
    table("Compared with the answers in the case file", rows, counts, heads)
    silent = {c["id"] for c in data["cases"] if has_answer(c) and c["answer"] is None}
    if silent:
        kept = [sum(r["id"] in silent and r["answer"] is None for r in run["results"]) for run in runs]
        print(f'In {some(len(silent), "case")} the document states no answer, so "cannot read" is the right response '
              f"there ({', '.join(f'{h}: {n}' for h, n in zip(heads, kept))}).\n")
    if any(c.get("other_record") for c in data["cases"]):
        others = [judge.count_other(data, r) for r in runs]
        table("Compared with the other record in each case", ("equal", "different", readers.CANNOT_READ), others, heads)


def print_case(case, result):
    doc = case["document"]
    print(f"      document: {one_line(doc['id'])}  {one_line(doc.get('url', ''))}".rstrip())
    where = f", page {one_line(case['page'])}" if case.get("page") else ""
    quotes = "; ".join(f'"{one_line(w)}"' for w in case.get("supporting_words", []))
    says = "the document does not state it" if case["answer"] is None else judge.show(case["answer"])
    print(f"      case file: {says}{where}{', from ' + quotes if quotes else ''}")
    if case.get("note"):
        print(f"      note: {one_line(case['note'])}")
    if result.get("words"):
        print(f"      the reader quoted: \"{one_line(result['words'])}\"")


def print_wrong(data, run):
    got = {r["id"]: r for r in run["results"]}
    wrong = [c for c in data["cases"] if has_answer(c) and judge.judge(got[c["id"]]["answer"], c["answer"]) == judge.WRONG]
    if wrong:
        print(f"{len(wrong)} wrong:")
    for c in wrong:
        print(f"  {c['id']}  the reader said {judge.show(got[c['id']]['answer'])}")
        print_case(c, got[c["id"]])
    if wrong:
        print()


def print_every(data, run):
    got = {r["id"]: r for r in run["results"]}
    print("Every case:")
    for c in data["cases"]:
        r = got[c["id"]]
        result = judge.judge(r["answer"], c["answer"]) if has_answer(c) else NO_ANSWER
        why = f"  ({one_line(r['reason'])})" if r["answer"] is None and r.get("reason") else ""
        print(f"  {c['id']:<12} {result:<12} {'' if r['answer'] is None else judge.show(r['answer'])}{why}".rstrip())
    print()


def report_moves(data, before, now, fail_on, runs_with_keys, show_answers=False):
    """List every answer that moved and say whether the check passed."""
    found = judge.moves(data, before, now)
    print(f"{some(len(found), 'answer')} moved." if found else "No answer moved.")
    for m in found:
        if m["kind"] == judge.UNREAD:
            continue
        label = m["kind"].upper() if m["kind"] in judge.FAIL_ON[judge.DEFAULT_FAIL_ON] else m["kind"]
        print(f"  {m['case']['id']}  {judge.show(m['before']['answer'])} -> {judge.show(m['now']['answer'])}  {label}")
        if m["kind"] != judge.BETTER:
            print_case(m["case"], m["now"])
    print_unread(found, show_answers)
    guessed = [m["case"]["id"] for m in found if m["kind"] != judge.UNREAD and not confirmed(m["case"])]
    if guessed:
        print(f"Judged by an answer that no person has confirmed, so a person should read: {', '.join(guessed)}")
    print_used(data, found)
    print_sample(data, now)
    lost = [m["case"]["id"] for m in found if m["kind"] == judge.LOST]
    if lost:
        print(f'Right answers that became "cannot read": {", ".join(lost)}')
    both = judge.wrong_in_both(data, before, now)
    if both:
        print(f"Wrong in both runs, which a plain comparison of outputs cannot show: {', '.join(both)}")
    fresh = {r["id"] for r in now["results"]} - {r["id"] for r in before["results"]}
    if fresh:
        print(f"New since the earlier run, so nothing to compare: {', '.join(sorted(fresh))}")
    gone = {r["id"] for r in before["results"]} - {r["id"] for r in now["results"]}
    if gone:
        print(f"In the earlier run only: {', '.join(sorted(gone))}")
    never = [c["id"] for c in data["cases"] if not any(c["id"] == r["id"] for r in before["results"] + now["results"])]
    if never:
        print(f"In the case file, but in neither run: {', '.join(never)}")
    print()

    reasons = []
    absent = judge.left_out(data, before, now)
    if absent:
        reasons.append(f"{some(len(absent), 'case')} of the earlier run missing from the later one")
    changed = sorted({line for run in runs_with_keys for line in judge.key_changes(data, run)})
    if changed:
        print("The answers in the case file changed since a run was saved:")
        print("  " + "\n  ".join(changed) + "\n")
        reasons.append(f"{some(len(changed), 'case')} changed or taken out of the case file")
    elif any(run.get("cases_fingerprint") != cases.fingerprint(data) for run in runs_with_keys):
        print("The case file changed since a run was saved, but none of the answers in that run did.\n")
    stop = Counter(m["kind"] for m in found if m["kind"] in judge.FAIL_ON[fail_on])
    unread = stop.pop(judge.UNREAD, 0)
    if stop:
        reasons.append(tally(stop))
    if unread:
        reasons.append(f"{some(unread, 'moved answer')} {'needs' if unread == 1 else 'need'} a person to read")
    if reasons:
        print("CHECK FAILED: " + "; ".join(reasons) + ". A person should look before this change goes in.")
        return FAILED
    worse = Counter(m["kind"] for m in found if m["kind"] in judge.FAIL_ON["worse"])
    if worse:
        print(f"CHECK PASSED, but some answers got worse: {tally(worse)}. To stop on these, use --fail-on worse.")
    else:
        print("CHECK PASSED.")
    return PASSED


def check_save_path(path):
    """Look before any case is run, so that a slip in --save costs neither a long run nor a file that is not a run."""
    path = Path(path)
    if not path.parent.is_dir():
        raise RecordCheckError(f"cannot save to {path}: there is no folder {path.parent}")
    if path.exists():
        try:
            old = cases.read_json(path)
        except RecordCheckError:
            old = None
        if not isinstance(old, dict) or old.get("format") != judge.RUN_FORMAT:
            raise RecordCheckError(f"{path} is not a saved run, so --save will not replace it")


def docs_folder(args):
    return Path(args.docs) if args.docs else Path(args.cases).parent / "documents"


def cmd_run(args):
    if args.save:
        check_save_path(args.save)
    data = cases.load_cases(args.cases)
    texts = cases.load_documents(data, docs_folder(args))
    changed = cases.changed_documents(data, texts)
    if changed:
        message = f"the document is not the text the answer was read from: {', '.join(changed)}."
        if not args.allow_changed_documents:
            raise RecordCheckError(message + "\n  Read them again, or add --allow-changed-documents to go on.")
        print("CAUTION: " + message + "\n")
    before = judge.load_run(args.against, data) if args.against else None
    if args.command is not None:
        reader, opened = args.command, contextlib.nullcontext(readers.command_reader(args.command, args.timeout))
    else:
        reader, opened = args.reader, readers.function_reader(args.reader, args.timeout)
    with opened as read:
        results = readers.run_reader(read, data, texts)
    now = judge.make_run(data, results, reader, f"record-check {__version__}")

    print_answers_from(data)
    print_counts(data, [before, now] if before else [now], ["before", "now"] if before else ["now"])
    if args.all:
        print_every(data, now)
    code = PASSED
    if before:
        code = report_moves(data, before, now, args.fail_on, [before], args.show_answers)
    else:
        print_wrong(data, now)
        print_used(data)
        print_sample(data, now)
    if args.save:
        same_file = args.against and Path(args.save).resolve() == Path(args.against).resolve()
        if same_file and code == FAILED:
            print(f"Not saved: a failed check does not replace {args.against}.")
        elif same_file and any(m["kind"] in judge.FAIL_ON["worse"] for m in judge.moves(data, before, now)):
            print(f"Not saved: some answers got worse, so {args.against} stays. To accept them, leave out --against.")
        else:
            cases.write_json(args.save, now)
            print(f"Saved to {args.save}")
    return code


def cmd_compare(args):
    data = cases.load_cases(args.cases)
    before, now = judge.load_run(args.before, data), judge.load_run(args.now, data)
    print_answers_from(data)
    print_counts(data, [before, now], ["before", "now"])
    return report_moves(data, before, now, args.fail_on, [before, now], args.show_answers)


def cmd_confirm(args):
    data = cases.load_cases(args.cases)
    answer = None if args.not_stated else on_demand.typed_answer(args.answer)
    path = cases.document_path(docs_folder(args), on_demand.find(data, args.case))
    text = cases.document_text(path) if args.docs or path.is_file() else None
    data, case = on_demand.confirm(
        data, args.case, answer, args.who.strip(), args.how.strip(), on_demand.typed_date(args.date),
        args.saw_another_answer, args.words, args.page, args.note, args.replace, text)
    cases.write_json(args.cases, data)
    says = "the document does not state it" if case["answer"] is None else judge.show(case["answer"])
    print(f"Recorded for {case['id']}: {says}.\nStatus: {case['status']}.")
    if text is None:
        print("The document is not here, so the quoted words were not looked up.")
    print_used(data)
    return PASSED


def cmd_sample(args):
    data = cases.load_cases(args.cases)
    seed = args.seed.strip() if args.seed is not None else str(secrets.randbelow(10 ** 9))
    if not seed or not seed.isprintable():
        raise RecordCheckError("the seed must be one line of ordinary characters")
    data, sample, new = on_demand.add_sample(data, args.size, seed, on_demand.typed_date(None))
    if new:
        cases.write_json(args.cases, data)
    print(f"Random sample of {sample['size']} of {sample['drawn_from']} documents, seed {seed}, "
          + ("recorded in the case file." if new else "was already in the case file. Nothing was added."))
    groups = on_demand.documents(data)
    for name in sample["documents"]:
        group = groups.get(name, [])
        state = "confirmed" if group and all(confirmed(c) for c in group) else "to read"
        print(f"  {', '.join(c['id'] for c in group)}  {one_line(name)}  {state}")
    if len(data["samples"]) > 1:
        print(f"CAUTION: the case file now records {len(data['samples'])} draws. Report them all, not the best one.")
    print_used(data)
    return PASSED


def cmd_freeze(args):
    data = cases.load_cases(args.cases, check_fingerprint=False)
    texts = None
    if args.docs or docs_folder(args).is_dir():
        texts = cases.load_documents(data, docs_folder(args))
        changed = cases.changed_documents(data, texts)
        if changed:
            raise RecordCheckError(
                f"not frozen: the document changed for {', '.join(changed)}.\n"
                "  Read each one again, correct the case, and delete its old sha256 line. Then freeze."
            )
    frozen = cases.freeze(data, texts)
    cases.write_json(args.cases, frozen)
    print(f"Frozen: {args.cases}\nFingerprint: {frozen['fingerprint']}")
    if any(not c["document"].get("sha256") for c in frozen["cases"]):
        print("Some documents were not there, so they have no fingerprint of their own yet.")
    return PASSED


def cmd_verify(args):
    data = cases.load_cases(args.cases)
    print_answers_from(data)
    if not args.docs and not docs_folder(args).is_dir():
        print("The case file is well formed. The documents are not here, so they were not looked at.")
        return PASSED
    texts = cases.load_documents(data, docs_folder(args))
    bad = [f"{i}: the document is not the text the answer was read from" for i in cases.changed_documents(data, texts)]
    for c in data["cases"]:
        for words in c.get("supporting_words", []):
            if not cases.words_in_document(words, texts[c["id"]]):
                bad.append(f'{c["id"]}: these words are not in the document: "{one_line(words)}"')
    if bad:
        print("CHECK FAILED:\n  " + "\n  ".join(bad))
        return FAILED
    bare = sum(not c["document"].get("sha256") for c in data["cases"])
    if bare:
        print("CHECK PASSED: every document holds the words quoted from it.")
        print(f"{bare} of {len(data['cases'])} documents have no fingerprint yet, so a change in them would not show. "
              "Run: record-check freeze")
    else:
        print("CHECK PASSED: every document is unchanged and holds the words quoted from it.")
    print("This does not show that the answers are right. Only a person reading the document can.")
    return PASSED


def seconds(text):
    value = float(text)
    if not 0 < value <= 1_000_000:
        raise argparse.ArgumentTypeError("give a number of seconds above 0")
    return value


def whole(text):
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("give a whole number above 0")
    return value


def build_parser():
    parser = argparse.ArgumentParser(
        prog="record-check",
        description="Test a program that reads facts from documents against answers read from those documents.",
        epilog="Exit codes: 0 passed, 1 failed, 2 could not be run.",
    )
    parser.add_argument("--version", action="version", version=f"record-check {__version__}")
    sub = parser.add_subparsers(dest="action", required=True)

    def add(name, function, text):
        p = sub.add_parser(name, help=text, description=text)
        p.set_defaults(function=function)
        return p

    def add_docs(p):
        p.add_argument("--docs", help='folder with the documents (default: "documents" beside the case file)')

    def add_fail_on(p):
        p.add_argument("--fail-on", choices=list(judge.FAIL_ON), default=judge.DEFAULT_FAIL_ON,
                       help="right-lost (default): a right answer turned wrong or became cannot read, or an answer is "
                            "given where the document states none. wrong-only: the same, but a right answer that became "
                            "cannot read passes. worse: also a new wrong answer. any: any answer that moved.")

    def add_show_answers(p):
        p.add_argument("--show-answers", action="store_true",
                       help="also print the two answers of a moved case that still needs a person to read it")

    p = add("run", cmd_run, "Run a reader on every case and report right, wrong or cannot read.")
    p.add_argument("cases", help="the case file")
    which = p.add_mutually_exclusive_group(required=True)
    which.add_argument("--reader", help="a Python function: path/to/file.py:function or module:function")
    which.add_argument("--command", help="any command: document on standard input, answer on standard output")
    add_docs(p)
    p.add_argument("--against", metavar="RUN", help="a saved run; list every answer that moved since then")
    add_fail_on(p)
    add_show_answers(p)
    p.add_argument("--save", metavar="RUN", help="save this run to a file")
    p.add_argument("--all", action="store_true", help="also print the result of every case")
    p.add_argument("--timeout", type=seconds, default=readers.TIME_LIMIT, metavar="SECONDS",
                   help=f"seconds allowed for each document ({readers.TIME_LIMIT})")
    p.add_argument("--allow-changed-documents", action="store_true", help="go on if a document's text has changed")

    p = add("compare", cmd_compare, "Compare two saved runs. Needs no documents.")
    p.add_argument("before")
    p.add_argument("now")
    p.add_argument("--cases", required=True, help="the case file")
    add_fail_on(p)
    add_show_answers(p)

    p = add("confirm", cmd_confirm, "Record the answer that a person read in one document.")
    p.add_argument("cases", help="the case file")
    p.add_argument("case", help="the id of the case")
    which = p.add_mutually_exclusive_group(required=True)
    which.add_argument("--answer", help='what the document states: a number, or text such as "yes"')
    which.add_argument("--not-stated", action="store_true", help="the document does not state it")
    p.add_argument("--words", action="append", default=[], metavar="QUOTE",
                   help="short words from the document that hold the answer (may be given more than once)")
    p.add_argument("--who", required=True, help="who read it: a name or a short code")
    p.add_argument("--how", required=True, help="how it was read, such as \"read page 3\"")
    p.add_argument("--date", metavar="YYYY-MM-DD", help="when it was read (default: today)")
    saw = p.add_mutually_exclusive_group(required=True)
    saw.add_argument("--saw-no-other-answer", dest="saw_another_answer", action="store_false",
                     help="the person read the document before seeing any answer to this question")
    saw.add_argument("--saw-another-answer", dest="saw_another_answer", action="store_true",
                     help="the person had seen another answer first, such as the program's or an AI tool's")
    p.add_argument("--page", help="the page that holds the answer")
    p.add_argument("--note", help="anything a later reader should know")
    p.add_argument("--replace", action="store_true", help="replace a different answer that is on file")
    add_docs(p)

    p = add("sample", cmd_sample, "Draw a random sample of documents to read up front, and record it.")
    p.add_argument("cases", help="the case file")
    p.add_argument("--size", type=whole, required=True, metavar="N", help="how many documents")
    p.add_argument("--seed", help="any text or number; the same one gives the same draw (default: a random number)")

    p = add("freeze", cmd_freeze, "Write the fingerprint into a case file, so that a changed answer shows.")
    p.add_argument("cases", help="the case file")
    add_docs(p)

    p = add("verify", cmd_verify, "Check a case file, its fingerprint, its documents and the words quoted from them.")
    p.add_argument("cases", help="the case file")
    add_docs(p)
    return parser


def main(argv=None):
    readers.show_every_character()
    args = build_parser().parse_args(argv)
    try:
        return args.function(args)
    except RecordCheckError as e:
        print(f"NOT RUN: {e}", file=sys.stderr)
    except KeyboardInterrupt:
        print("NOT RUN: stopped from the keyboard", file=sys.stderr)
    except Exception:  # Python would end with code 1 here, and that code means that the check failed
        traceback.print_exc()
        print("NOT RUN: a fault in Record Check itself; the lines above show where", file=sys.stderr)
    return NOT_RUN
