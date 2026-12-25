"""Reading on demand, shown on the 50 trials from a case file that starts with no answers.

THIS REPLAYS KNOWN ANSWERS. No new person reads anything here. Each "confirm" copies an answer and its reader from
cases.json, where they have been since 25 December 2026. The example shows how the commands work together. It is not
evidence that people would have found the same answers this way.

It works in a new folder and changes no file of the package:

    python examples/clinical_trials/worked_example.py my-folder
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent))

from record_check import cases, cli, judge, on_demand  # noqa: E402

SEED, SIZE = "20261225", 10  # set before the draw was first looked at, and not changed since
REPLAY = "REPLAY of the reading recorded in the full case file; no person read the document again"


def empty_copy(data):
    """The same documents and questions, with every answer, quote, note, reader and registry number left out."""
    made = [{"id": c["id"], "document": c["document"], "question": c["question"], "status": cases.NO_ANSWER}
            for c in data["cases"]]
    return cases.freeze({"format": data["format"], "name": data["name"], "cases": made})


def run_without_answers(run, empty):
    """A saved run as it would have been made with the empty case file: what the rule said, and no judgment."""
    results = [{k: v for k, v in r.items() if k not in ("expected", "result")} for r in run["results"]]
    return judge.make_run(empty, results, run["reader"], run["made_with"])


def command(*args):
    """Print a command, run it in this process, print its exit code and return it."""
    shown = [a.as_posix() if isinstance(a, Path) else str(a) for a in args]
    print("\n> record-check " + " ".join(f'"{a}"' if " " in a else a for a in shown))
    code = cli.main([str(a) for a in args])
    print(f"(exit code {code})")
    return code


def replay(case_file, case):
    """Record the answer now in cases.json with the last reading a person gave it there."""
    last = [r for r in case["read_by"] if r["person"]][-1]
    given = ["--not-stated"] if case["answer"] is None else ["--answer", case["answer"]]
    for words in case["supporting_words"]:
        given += ["--words", words]
    seen = "--saw-another-answer" if case["status"] == cases.AFTER_SEEING else "--saw-no-other-answer"
    return command("confirm", case_file, case["id"], *given, "--who", last["who"], "--date", last["date"], seen,
                   "--how", REPLAY)


def main(folder):
    folder = Path(folder)
    if folder.exists():
        print(f"{folder} is already there. Name a new folder.", file=sys.stderr)
        return 2
    folder.mkdir(parents=True)
    full = cases.load_cases(HERE / "cases.json")
    known = {c["id"]: c for c in full["cases"]}
    empty = empty_copy(full)
    case_file, before, now = (folder / n for n in ("cases.json", "version-1.json", "version-2.json"))
    cases.write_json(case_file, empty)
    for path in (before, now):
        run = judge.load_run(HERE / "runs" / path.name, full)
        cases.write_json(path, run_without_answers(run, empty))
    print("REPLAY OF KNOWN ANSWERS. No new person reads anything here.")
    compare = ("compare", before, now, "--cases", case_file)

    print("\n1. READING ON DEMAND. The case file has 50 questions and no answers.")
    command(*compare)
    data = cases.load_cases(case_file)
    flagged = [m["case"]["id"] for m in judge.moves(data, *(judge.load_run(p, data) for p in (before, now)))]
    caught = None
    for name in flagged:
        replay(case_file, known[name])
        data = cases.load_cases(case_file)
        kinds = [m["kind"] for m in judge.moves(data, *(judge.load_run(p, data) for p in (before, now)))]
        if caught is None and judge.HARMFUL in kinds:
            caught = on_demand.readings(data)
            print(f"\nThe harmful change is caught at reading {caught} of {len(flagged)}. The same comparison again:")
            command(*compare)
    print("\nEvery flagged trial now has an answer. The same comparison again:")
    command(*compare)

    print("\n2. A RANDOM SAMPLE. In real use it is drawn and read first. Here it comes second, to show what it adds.")
    command("sample", case_file, "--size", SIZE, "--seed", SEED)
    data = cases.load_cases(case_file)
    drawn = set(data["samples"][0]["documents"])
    for case in data["cases"]:
        if on_demand.document_name(case) in drawn and not cases.confirmed(case):
            replay(case_file, known[case["id"]])
    print("\nThe same comparison again:")
    command(*compare)
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Name a new folder: python examples/clinical_trials/worked_example.py my-folder")
    sys.exit(main(sys.argv[1]))
