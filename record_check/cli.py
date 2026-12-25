"""The command line. Exit codes: 0 the check passed, 1 the check failed, 2 the check could not be run."""
import argparse
import contextlib
import sys
import traceback
from collections import Counter
from pathlib import Path

from . import __version__, cases, judge, readers
from .cases import RecordCheckError, one_line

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
        print(f"Answers in the case file: {n} of {total} {status}.")
    print('CAUTION: here "right" means only "equal to the answer in the case file".')
    print()


def print_counts(data, runs, heads):
    table("Compared with the answers in the case file", judge.RESULTS, [judge.count(data, r) for r in runs], heads)
    silent = {c["id"] for c in data["cases"] if c["answer"] is None}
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
    wrong = [c for c in data["cases"] if judge.judge(got[c["id"]]["answer"], c["answer"]) == judge.WRONG]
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
        result = judge.judge(r["answer"], c["answer"])
        why = f"  ({one_line(r['reason'])})" if r["answer"] is None and r.get("reason") else ""
        print(f"  {c['id']:<12} {result:<12} {'' if r['answer'] is None else judge.show(r['answer'])}{why}".rstrip())
    print()


def report_moves(data, before, now, fail_on, runs_with_keys):
    """List every answer that moved and say whether the check passed."""
    found = judge.moves(data, before, now)
    print(f"{some(len(found), 'answer')} moved." if found else "No answer moved.")
    for m in found:
        label = m["kind"].upper() if m["kind"] in judge.FAIL_ON[judge.DEFAULT_FAIL_ON] else m["kind"]
        print(f"  {m['case']['id']}  {judge.show(m['before']['answer'])} -> {judge.show(m['now']['answer'])}  {label}")
        if m["kind"] != judge.BETTER:
            print_case(m["case"], m["now"])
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
    if stop:
        reasons.append(tally(stop))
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
        code = report_moves(data, before, now, args.fail_on, [before])
    else:
        print_wrong(data, now)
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
    return report_moves(data, before, now, args.fail_on, [before, now])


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

    p = add("run", cmd_run, "Run a reader on every case and report right, wrong or cannot read.")
    p.add_argument("cases", help="the case file")
    which = p.add_mutually_exclusive_group(required=True)
    which.add_argument("--reader", help="a Python function: path/to/file.py:function or module:function")
    which.add_argument("--command", help="any command: document on standard input, answer on standard output")
    add_docs(p)
    p.add_argument("--against", metavar="RUN", help="a saved run; list every answer that moved since then")
    add_fail_on(p)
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
