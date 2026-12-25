"""Tests of the package itself. They need no network and nothing beyond Python: python -m unittest"""
import contextlib
import io
import json
import multiprocessing
import os
import subprocess
import shlex
import sys
import tempfile
import time
import unittest
from decimal import Decimal
from pathlib import Path
from unittest import mock

from record_check import cases, cli, judge, readers
from record_check.cases import NOT_CONFIRMED, RecordCheckError
from record_check.cli import main

MADE_UP = Path(__file__).resolve().parent.parent / "examples" / "made_up"


def run_cli(*args):
    """Exit code, standard output and standard error of one command."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main([str(a) for a in args])
    return code, out.getvalue(), err.getvalue()


def make_case(name="c1", answer=640, **changes):
    case = {
        "id": name,
        "document": {"id": "made-up", "file": f"{name}.txt"},
        "question": "How many people?",
        "answer": answer,
        "supporting_words": ["640 patients"],
        "status": NOT_CONFIRMED,
        "read_by": [{"who": "AI tool", "person": False, "how": "read it once"}],
    }
    case.update(changes)
    return case


def person(name):
    return {"who": name, "person": True, "how": "read the page without seeing the other answer"}


class Workspace(unittest.TestCase):
    """A temporary folder with a case file and its documents."""

    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.folder = Path(holder.name)
        (self.folder / "documents").mkdir()
        self.file = self.folder / "cases.json"

    def write(self, *made, text="We studied 640 patients, 338 of them men."):
        for case in made:
            (self.folder / "documents" / case["document"]["file"]).write_text(text, encoding="utf-8")
        cases.write_json(self.file, {"format": cases.FORMAT, "name": "test", "cases": list(made)})

    def reader(self, name, body):
        path = self.folder / f"{name}.py"
        path.write_text(f"def read(text):\n    {body}\n", encoding="utf-8")
        return f"{path}:read"

    def edit(self, change):
        data = json.loads(self.file.read_text(encoding="utf-8"))
        change(data)
        cases.write_json(self.file, data)


class CaseFile(Workspace):
    def refused(self, case, words):
        self.write(case)
        with self.assertRaises(RecordCheckError) as caught:
            cases.load_cases(self.file)
        self.assertIn(words, str(caught.exception))

    def test_a_good_case_is_accepted(self):
        self.write(make_case())
        self.assertEqual(len(cases.load_cases(self.file)["cases"]), 1)

    def test_the_example_in_case_file_md_is_a_good_case(self):
        page = (MADE_UP.parent.parent / "CASE-FILE.md").read_text(encoding="utf-8")
        shown = json.loads(page.split("```json")[1].split("```")[0])
        cases.write_json(self.file, shown)
        self.assertEqual(len(cases.load_cases(self.file)["cases"]), 1)

    def test_missing_parts_are_named(self):
        self.refused(make_case(question=""), "question is missing")
        self.refused(make_case(supporting_words=[]), "supporting_words must quote")
        self.refused(make_case(read_by=[]), "read_by must list")
        self.refused(make_case(status="confirmed"), "status must be one of")
        self.refused(make_case(answer=True), "answer must be")
        self.refused(make_case(other_record={"source": "registry"}), "other_record needs")
        case = make_case()
        del case["answer"]
        self.refused(case, "answer is missing")

    def test_an_answer_cannot_be_called_confirmed_without_people(self):
        two = "confirmed by two people"
        self.refused(make_case(status="confirmed by one person"), "names 0 different people")
        self.refused(make_case(status=two, read_by=[person("A")]), "names 1 different people")
        self.refused(make_case(status=two, read_by=[person("A"), person("a ")]), "names 1 different people")
        self.write(make_case(status=two, read_by=[person("A"), person("B")]))
        cases.load_cases(self.file)

    def test_confirmed_after_seeing_another_answer_needs_a_person_and_is_counted_apart(self):
        after = "confirmed by one person after seeing another answer"
        self.refused(make_case(status=after), "names 0 different people")
        self.write(make_case("c1", status="confirmed by one person", read_by=[person("A")]),
                   make_case("c2", status=after, read_by=[person("A")]))
        code, out, _ = run_cli("verify", self.file)
        self.assertEqual(code, 0)
        lines = out.splitlines()
        self.assertIn("Answers in the case file: 1 of 2 confirmed by one person.", lines)
        self.assertIn(f"Answers in the case file: 1 of 2 {after}.", lines)

    def test_the_caution_is_printed_whatever_the_status(self):
        caution = 'CAUTION: here "right" means only "equal to the answer in the case file".'
        reader = self.folder / "reader.py"
        reader.write_text("def read(text):\n    return 640\n", encoding="utf-8")
        for n, status in enumerate(cases.PEOPLE_NEEDED):
            saved = self.folder / f"run{n}.json"
            self.write(make_case(status=status, read_by=[person("A"), person("B")]))
            for command in (("verify", self.file), ("run", self.file, "--reader", f"{reader}:read", "--save", saved),
                            ("compare", saved, saved, "--cases", self.file)):
                code, out, err = run_cli(*command)
                self.assertEqual(code, 0, err)
                self.assertEqual(out.splitlines().count(caution), 1, (status, command[0]))

    def test_an_id_used_twice_is_refused(self):
        self.write(make_case("x"), make_case("x"))
        with self.assertRaisesRegex(RecordCheckError, "used twice"):
            cases.load_cases(self.file)

    def test_a_document_outside_the_folder_is_refused(self):
        for name in ("../secret.txt", "C:\\secret.txt", "/etc/passwd", "a\\..\\..\\b.txt"):
            case = make_case(document={"id": "d", "file": name})
            self.assertTrue(any("inside the documents folder" in b for b in cases.case_problems(case)), name)

    def test_a_changed_answer_breaks_the_fingerprint(self):
        self.write(make_case())
        self.assertEqual(run_cli("freeze", self.file)[0], 0)
        self.edit(lambda d: d["cases"][0].update(answer=641))
        code, _, err = run_cli("verify", self.file)
        self.assertEqual(code, 2)
        self.assertIn("changed since it was frozen", err)

    def test_a_changed_status_breaks_the_fingerprint(self):
        self.write(make_case(status="confirmed by one person", read_by=[person("A")]))
        run_cli("freeze", self.file)
        self.edit(lambda d: d["cases"][0].update(status=NOT_CONFIRMED))
        self.assertEqual(run_cli("verify", self.file)[0], 2)

    def test_layout_and_field_order_do_not_matter(self):
        self.write(make_case())
        run_cli("freeze", self.file)
        data = json.loads(self.file.read_text(encoding="utf-8"))
        self.file.write_text(json.dumps(dict(reversed(list(data.items())))), encoding="utf-8")
        self.assertEqual(run_cli("verify", self.file)[0], 0)

    def test_verify_finds_words_that_are_not_in_the_document(self):
        self.write(make_case(supporting_words=["641 patients"]))
        code, out, _ = run_cli("verify", self.file)
        self.assertEqual(code, 1)
        self.assertIn("not in the document", out)

    def test_page_markup_is_ignored_when_words_are_looked_up(self):
        self.assertTrue(cases.words_in_document("640 patients", "<h4>Results</h4>640&nbsp;<i>patients</i>"))
        self.assertTrue(cases.words_in_document("CO2 was measured", "CO<sub>2</sub> was measured"))

    def test_a_less_than_sign_is_not_page_markup(self):
        text = "at p<0.05 for 12 people and n>5 of 640"
        self.assertTrue(cases.words_in_document("0.05 for 12 people", text))
        self.assertFalse(cases.words_in_document("at p 5 of 640", text))

    def test_a_quote_may_not_cut_a_number_in_two(self):
        for quote, text in (("40 patients", "640 patients"), ("640 patients", "1,640 patients"), ("n = 64", "n = 640"),
                            ("n = 1", "n = 1.5")):
            self.assertFalse(cases.words_in_document(quote, text), (quote, text))
        for quote, text in (("640", "In all, 640."), ("n = 64", "(n = 64, 65)"), ("7,398", "n=7,398;")):
            self.assertTrue(cases.words_in_document(quote, text), (quote, text))

    def refused_text(self, old, new, words):
        """The case file with one piece of its text replaced, which json.dumps would not write."""
        self.write(make_case(note="x"))
        self.file.write_text(self.file.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")
        code, _, err = run_cli("verify", self.file)
        self.assertEqual(code, 2)
        self.assertIn(words, err)

    def test_a_field_written_twice_is_refused(self):
        self.refused_text('"answer": 640', '"answer": 338, "answer": 640', '"answer" is written twice')

    def test_infinity_and_not_a_number_are_refused(self):
        self.refused_text('"answer": 640', '"answer": NaN', "NaN is not a number")
        self.refused_text('"answer": 640', '"answer": 1e999', "answer must be a number")

    def test_half_a_character_is_refused(self):
        self.refused_text('"note": "x"', '"note": "\\ud83d"', "cannot read")

    def test_a_case_file_in_another_encoding_is_refused(self):
        self.write(make_case())
        self.file.write_text(self.file.read_text(encoding="utf-8"), encoding="utf-16")
        code, _, err = run_cli("verify", self.file)
        self.assertEqual(code, 2)
        self.assertIn("is not UTF-8 text", err)

    def test_a_status_or_id_of_the_wrong_kind_is_refused(self):
        self.refused(make_case(status=["confirmed"]), "status must be one of")
        self.write(make_case())
        self.edit(lambda d: d["cases"][0].update(id="c1\nCHECK PASSED."))
        self.assertEqual(run_cli("verify", self.file)[0], 2)

    def test_one_person_spelled_in_two_ways_is_one_person(self):
        for a, b in (("Ann Lee", "Ann  Lee"), ("Jos\u00e9", "Jose\u0301")):
            made = make_case(status="confirmed by two people", read_by=[person(a), person(b)])
            self.refused(made, "names 1 different people")

    def test_verify_does_not_call_a_document_unchanged_before_it_has_a_fingerprint(self):
        self.write(make_case())
        code, out, _ = run_cli("verify", self.file)
        self.assertEqual(code, 0)
        self.assertNotIn("unchanged", out)
        self.assertIn("1 of 1 documents have no fingerprint yet", out)
        run_cli("freeze", self.file)
        self.assertIn("every document is unchanged", run_cli("verify", self.file)[1])

    def test_a_document_fingerprint_may_be_in_capitals_but_must_be_whole(self):
        self.write(make_case())
        run_cli("freeze", self.file)
        mark = json.loads(self.file.read_text(encoding="utf-8"))["cases"][0]["document"]["sha256"]
        document = {"id": "made-up", "file": "c1.txt"}
        self.write(make_case(document=dict(document, sha256=mark.upper())))
        self.assertEqual(run_cli("verify", self.file)[0], 0)
        for damaged in ("abc", int("1" * 64)):
            self.refused(make_case(document=dict(document, sha256=damaged)), "sha256 must be")


class Documents(Workspace):
    def test_a_missing_document_stops_the_run(self):
        self.write(make_case())
        (self.folder / "documents" / "c1.txt").unlink()
        code, _, err = run_cli("run", self.file, "--reader", self.reader("r", "return 640"))
        self.assertEqual(code, 2)
        self.assertIn("1 of 1 documents are not in", err)

    def test_a_changed_document_stops_the_run_unless_allowed(self):
        self.write(make_case())
        run_cli("freeze", self.file)
        (self.folder / "documents" / "c1.txt").write_text("Other text.", encoding="utf-8")
        args = ("run", self.file, "--reader", self.reader("r", "return 640"))
        self.assertEqual(run_cli(*args)[0], 2)
        self.assertEqual(run_cli(*args, "--allow-changed-documents")[0], 0)
        self.assertEqual(run_cli("freeze", self.file)[0], 2)

    def test_a_file_in_a_subfolder_is_found_with_either_slash(self):
        for name in ("sub/a.txt", "sub\\a.txt"):
            made = make_case(document={"id": "made-up", "file": name})
            self.assertEqual(cases.case_problems(made), [])
            self.assertEqual(cases.document_path("documents", made), Path("documents", "sub", "a.txt"))

    def test_a_mark_before_the_text_is_not_part_of_the_document(self):
        self.write(make_case())
        run_cli("freeze", self.file)
        (self.folder / "documents" / "c1.txt").write_bytes(b"\xef\xbb\xbfWe studied 640 patients, 338 of them men.")
        self.assertEqual(run_cli("verify", self.file)[0], 0)
        self.assertTrue(cases.document_text(self.folder / "documents" / "c1.txt").startswith("We"))

    def test_an_empty_or_garbled_document_stops_the_run(self):
        self.write(make_case())
        for raw, words in ((b"", "is empty"), (b" \n\x0c", "is empty"),
                           ("640 patients".encode("utf-16"), "not plain UTF-8"),
                           ("640 patients".encode("utf-16-le"), "not plain UTF-8")):
            (self.folder / "documents" / "c1.txt").write_bytes(raw)
            code, _, err = run_cli("run", self.file, "--reader", self.reader("r", "return None"))
            self.assertEqual(code, 2, raw)
            self.assertIn(words, err)

    def test_windows_line_endings_are_not_a_change(self):
        self.write(make_case(), text="one\ntwo 640 patients\n")
        run_cli("freeze", self.file)
        (self.folder / "documents" / "c1.txt").write_bytes(b"one\r\ntwo 640 patients\r\n")
        self.assertEqual(run_cli("verify", self.file)[0], 0)


class Readers(Workspace):
    def test_what_a_function_may_return(self):
        for given, wanted in ((5, 5), ("5", "5"), (True, "yes"), (None, None), ("", None), ("Cannot read", None),
                              ("cannot read.", None), (float("nan"), None), (Decimal("5.5"), 5.5)):
            self.assertEqual(readers.tidy_answer(given), wanted)
        for given in ([5], float("inf")):
            with self.assertRaises(RecordCheckError):
                readers.tidy_answer(given)

    def test_reason_and_quote_are_kept_and_the_quote_is_short(self):
        result = readers._tidy((5, "why", "word " * 40))
        self.assertEqual((result["answer"], result["reason"]), (5, "why"))
        self.assertEqual(len(result["words"].replace(" ...", "").split()), readers.MAX_QUOTE_WORDS)

    def test_a_function_that_asks_for_the_question_gets_it(self):
        path = self.folder / "q.py"
        path.write_text("def read(text, question):\n    return question\n", encoding="utf-8")
        with readers.function_reader(f"{path}:read") as read:
            self.assertEqual(read("text", "Q?")["answer"], "Q?")

    def test_a_reader_file_named_like_a_python_module_does_no_harm(self):
        readers.load_function(self.reader("json", "return 1"))
        self.assertTrue(hasattr(sys.modules["json"], "loads"))

    def test_a_crash_is_not_counted_as_cannot_read(self):
        self.write(make_case())
        code, out, err = run_cli("run", self.file, "--reader", self.reader("r", "return 1 / 0"))
        self.assertEqual(code, 2)
        self.assertIn("stopped on c1: ZeroDivisionError", err)
        self.assertNotIn("cannot read", out)

    def test_a_reader_that_ends_its_program_never_passes(self):
        self.write(make_case())
        early = self.folder / "early.py"
        early.write_text("import sys\ndef read(text):\n    return 640\nsys.exit(0)\n", encoding="utf-8")
        code, _, err = run_cli("run", self.file, "--reader", f"{early}:read")
        self.assertEqual(code, 2)
        self.assertIn("SystemExit: 0 (early.py, line 4)", err)
        code, _, err = run_cli("run", self.file, "--reader", self.reader("r", "import os; os._exit(0)"))
        self.assertEqual(code, 2)
        self.assertIn("ended its own process, with code 0", err)

    def test_a_function_that_never_answers_is_stopped(self):
        self.write(make_case())
        for body in ("import time; time.sleep(60)", "import re; re.match('(a+)+$', 'a' * 60 + 'b')"):
            code, _, err = run_cli("run", self.file, "--reader", self.reader("r", body), "--timeout", "3")
            self.assertEqual(code, 2)
            self.assertIn("in 3 seconds", err)
            self.assertEqual(multiprocessing.active_children(), [])

    def test_a_reader_may_start_processes_of_its_own(self):
        self.write(make_case())
        path = self.folder / "many.py"
        path.write_text("import multiprocessing\ndef read(text):\n"
                        "    with multiprocessing.get_context('spawn').Pool(1) as pool:\n"
                        "        return pool.map(abs, [-640])[0]\n", encoding="utf-8")
        code, out, err = run_cli("run", self.file, "--reader", f"{path}:read", "--all", "--timeout", "60")
        self.assertEqual(code, 0, err)
        self.assertIn("c1           right        640", out)

    def test_an_error_while_loading_names_the_line(self):
        with self.assertRaisesRegex(RecordCheckError, r"KeyError: 'a' \(bad.py, line 2\)"):
            path = self.folder / "bad.py"
            path.write_text("WORDS = {}\nWORDS['a']\n", encoding="utf-8")
            readers.load_function(f"{path}:read")

    def test_a_reader_cannot_change_where_the_run_is_saved(self):
        self.write(make_case())
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.folder)  # A relative path cannot cross drives, and on GitHub the temporary folder is on another one
        code, _, _ = run_cli("run", self.file, "--save", "run.json", "--reader",
                             self.reader("r", f"import os; os.chdir({str(self.folder / 'documents')!r}); return 640"))
        self.assertEqual(code, 0)
        self.assertTrue((self.folder / "run.json").is_file())

    def test_the_answer_is_never_passed_to_the_reader(self):
        self.write(make_case(answer=987654, supporting_words=["patients"]))
        path = self.folder / "spy.py"
        path.write_text(
            "import os, sys\n"
            "seen = sys.stdin.read() + repr(sys.argv) + repr(dict(os.environ))\n"
            "print('leaked' if '987654' in seen else 'clean')\n", encoding="utf-8")
        saved = self.folder / "run.json"
        self.assertEqual(run_cli("run", self.file, "--command", f'"{sys.executable}" "{path}"', "--save", saved)[0], 0)
        self.assertEqual(json.loads(saved.read_text(encoding="utf-8"))["results"][0]["answer"], "clean")

    def command(self, code):
        path = self.folder / "command.py"
        path.write_text(code, encoding="utf-8")
        return readers.command_reader(f'"{sys.executable}" "{path}"', timeout=20)

    def test_a_command_gets_the_document_and_the_question(self):
        read = self.command("import os, sys\nprint(len(sys.stdin.read()), os.environ['RECORD_CHECK_QUESTION'])")
        self.assertEqual(read("caf\u00e9 \u2265 5", "Q?")["answer"], "8 Q?")

    def test_a_command_that_fails_or_says_too_much_stops_the_run(self):
        with self.assertRaisesRegex(RecordCheckError, "ended with code 3"):
            self.command("import sys\nsys.exit(3)")("text", "Q?")
        with self.assertRaisesRegex(RecordCheckError, "printed 2 lines"):
            self.command("print(1)\nprint(2)")("text", "Q?")
        with self.assertRaisesRegex(RecordCheckError, "printed nothing"):
            self.command("pass")("text", "Q?")

    def test_an_answer_in_another_encoding_stops_the_run(self):
        for encoding in ("cp1252", "utf-16", "utf-16-le"):
            with self.assertRaisesRegex(RecordCheckError, "did not print plain UTF-8"):
                self.command(f"import sys\nsys.stdout.buffer.write('caf\\xe9'.encode('{encoding}'))")("text", "Q?")

    def test_a_mark_before_an_answer_is_ignored(self):
        read = self.command("import sys\nsys.stdout.buffer.write(b'\\xef\\xbb\\xbf640')")
        self.assertEqual(read("text", "Q?")["answer"], "640")

    def test_a_command_that_never_answers_is_stopped(self):
        path = self.folder / "slow.py"
        path.write_text("import time\ntime.sleep(30)", encoding="utf-8")
        slow = f'"{sys.executable}" "{path}"'
        behind = f'cmd /c "{slow}"' if os.name == "nt" else f"sh -c {shlex.quote(slow + '; true')}"
        for command in (slow, behind):  # the second one starts the slow program as a child of its own
            start = time.monotonic()
            with self.assertRaisesRegex(RecordCheckError, "no answer in"):
                readers.command_reader(command, timeout=1)("text " * 200_000, "Q?")  # longer than a pipe holds
            self.assertLess(time.monotonic() - start, 20)

    def test_how_a_command_is_split(self):
        self.assertEqual(readers.split_command('node "my reader.js"', windows=False), ["node", "my reader.js"])
        with mock.patch("shutil.which", return_value="C:\\Program Files\\nodejs\\npx.CMD"):
            for typed in ("npx tool --x", '"npx" tool --x'):
                self.assertEqual(readers.split_command(typed, windows=True),
                                 '"C:\\Program Files\\nodejs\\npx.CMD" tool --x')
        for command, windows in (("", True), ("  ", False), ('node "x', False)):
            with self.assertRaises(RecordCheckError):
                readers.split_command(command, windows)
        self.write(make_case())
        self.assertEqual(run_cli("run", self.file, "--command", "")[0], 2)


class Judging(unittest.TestCase):
    def test_right_wrong_cannot_read(self):
        self.assertEqual(judge.judge(2393, 2393), "right")
        self.assertEqual(judge.judge(1267, 2393), "wrong")
        self.assertEqual(judge.judge(None, 2393), "cannot read")
        self.assertEqual(judge.judge(24, None), "wrong")
        self.assertEqual(judge.judge(None, None), "cannot read")

    def test_how_a_number_is_written_does_not_matter(self):
        for answer in ("2,393", "2393", " 2393 ", 2393.0, "2393.0"):
            self.assertEqual(judge.judge(answer, 2393), "right", answer)
        for answer in ("2,39", "about 2393", "2393 patients", "23,93", "9" * 5000):
            self.assertEqual(judge.judge(answer, 2393), "wrong", answer)

    def test_text_ignores_capitals_and_spaces_only(self):
        self.assertEqual(judge.judge("YES ", "yes"), "right")
        self.assertEqual(judge.judge("7", "007"), "wrong")
        self.assertEqual(judge.judge("Jose\u0301", "Jos\u00e9"), "right")  # the same letter, stored in two ways

    def test_every_kind_of_move(self):
        made = {"cases": [{"id": str(i), "answer": 5} for i in range(7)]}
        pairs = [(5, 6), (5, None), (None, 6), (6, 7), (6, 5), (None, 5), (6, None)]
        run = lambda side: {"results": [{"id": str(i), "answer": p[side]} for i, p in enumerate(pairs)]}
        found = [(m["case"]["id"], m["kind"]) for m in judge.moves(made, run(0), run(1))]
        self.assertEqual(found, [("0", judge.HARMFUL), ("1", judge.LOST), ("2", judge.NEW_WRONG),
                                 ("3", judge.STILL_WRONG), ("4", judge.BETTER), ("5", judge.BETTER),
                                 ("6", judge.BETTER)])

    def test_an_answer_given_where_the_document_states_none(self):
        made = {"cases": [{"id": "a", "answer": None}]}
        before, now = ({"results": [{"id": "a", "answer": x}]} for x in (None, 400))
        self.assertEqual([m["kind"] for m in judge.moves(made, before, now)], [judge.UNFOUNDED])
        self.assertEqual([m["kind"] for m in judge.moves(made, now, before)], [judge.BETTER])

    def test_what_is_printed_stays_on_one_line(self):
        self.assertEqual(judge.show("x\n\nCHECK PASSED.\x1b[2J"), "x CHECK PASSED. [2J")
        self.assertLess(len(judge.show("9" * 5000)), 250)


class Checks(Workspace):
    """The exit code is what fails an automated check, so each path to it is tested."""

    def setUp(self):
        super().setUp()
        self.write(make_case("c1"), make_case("c2"))
        self.saved = self.folder / "saved.json"
        self.args = ("run", self.file, "--save", self.saved, "--reader")
        self.assertEqual(run_cli(*self.args, self.reader("good", "return 640"))[0], 0)

    def check(self, body, *more):
        return run_cli("run", self.file, "--against", self.saved, "--reader", self.reader("now", body), *more)

    def test_no_change_passes(self):
        code, out, _ = self.check("return '640'")
        self.assertEqual(code, 0)
        self.assertIn("No answer moved.", out)

    def test_right_turned_wrong_fails(self):
        code, out, _ = self.check("return 338")
        self.assertEqual(code, 1)
        self.assertIn("RIGHT ANSWER TURNED WRONG", out)

    def test_a_right_answer_that_becomes_cannot_read_fails_and_is_named(self):
        code, out, _ = self.check("return None")
        self.assertEqual(code, 1)
        self.assertIn("  c1  640 -> no answer  RIGHT ANSWER LOST\n", out)
        self.assertIn('Right answers that became "cannot read": c1, c2\n', out)
        self.assertIn("CHECK FAILED: 2 right answers lost.", out)
        self.assertEqual(self.check("return None", "--fail-on", "right-lost")[0], 1)

    def test_one_lost_answer_is_enough_to_fail(self):
        (self.folder / "documents" / "c2.txt").write_text("In all, 640 patients.", encoding="utf-8")
        code, out, _ = self.check("return None if '338' in text else 640")
        self.assertEqual(code, 1)
        self.assertIn('Right answers that became "cannot read": c1\n', out)
        self.assertIn("CHECK FAILED: 1 right answer lost.", out)

    def test_a_lost_answer_passes_only_with_wrong_only(self):
        code, out, _ = self.check("return None", "--fail-on", "wrong-only")
        self.assertEqual(code, 0)
        self.assertIn('Right answers that became "cannot read": c1, c2\n', out)
        self.assertIn("CHECK PASSED, but some answers got worse: 2 right answers lost.", out)
        self.assertEqual(self.check("return 338", "--fail-on", "wrong-only")[0], 1)
        self.assertEqual(self.check("return None", "--fail-on", "worse")[0], 1)
        self.assertEqual(self.check("return None", "--fail-on", "any")[0], 1)

    def test_an_improvement_fails_only_with_any(self):
        run_cli(*self.args, self.reader("bad", "return 338"))
        self.assertEqual(self.check("return 640", "--fail-on", "worse")[0], 0)
        self.assertEqual(self.check("return 640", "--fail-on", "any")[0], 1)

    def test_a_failed_check_does_not_replace_the_saved_run(self):
        before = self.saved.read_bytes()
        code, out, _ = self.check("return 338", "--save", self.saved)
        self.assertEqual((code, self.saved.read_bytes()), (1, before))
        self.assertIn("Not saved", out)

    def test_a_run_with_lost_answers_does_not_replace_the_saved_run(self):
        before = self.saved.read_bytes()
        code, out, _ = self.check("return None", "--save", self.saved)
        self.assertEqual((code, self.saved.read_bytes()), (1, before))
        self.assertIn("Not saved: a failed check", out)
        code, out, _ = self.check("return None", "--fail-on", "wrong-only", "--save", self.saved)
        self.assertEqual((code, self.saved.read_bytes()), (0, before))
        self.assertIn("Not saved: some answers got worse", out)

    def test_an_answer_given_where_the_document_states_none_fails(self):
        self.write(make_case("c1", None, supporting_words=[]), make_case("c2"))
        run_cli(*self.args, self.reader("good", "return None"))
        code, out, _ = self.check("return 640")
        self.assertEqual(code, 1)
        self.assertIn("CHECK FAILED: 1 answer given where the document states none.", out)
        self.assertIn('In 1 case the document states no answer, so "cannot read" is the right response there '
                      "(before: 1, now: 0).", out)

    def test_a_later_run_that_leaves_out_a_case_fails(self):
        run = json.loads(self.saved.read_text(encoding="utf-8"))
        run["results"].pop()
        cases.write_json(self.folder / "short.json", run)
        code, out, _ = run_cli("compare", self.saved, self.folder / "short.json", "--cases", self.file)
        self.assertEqual(code, 1)
        self.assertIn("1 case of the earlier run missing from the later one", out)

    def test_saving_never_replaces_another_file_or_loses_a_run(self):
        case_file = self.file.read_bytes()
        code, _, err = run_cli("run", self.file, "--reader", self.reader("r", "return 640"), "--save", self.file)
        self.assertEqual((code, self.file.read_bytes()), (2, case_file))
        self.assertIn("is not a saved run", err)
        missing = self.folder / "no" / "x.json"
        code, _, err = run_cli("run", self.file, "--reader", "no_such_reader:read", "--save", missing)
        self.assertEqual(code, 2)
        self.assertIn("there is no folder", err)  # said before the reader is even loaded

    def test_text_that_cannot_be_saved_does_not_damage_the_saved_run(self):
        run_cli(*self.args, self.reader("cut", r"return 'cut emoji \ud83d'"))
        self.assertEqual(json.loads(self.saved.read_text(encoding="utf-8"))["results"][0]["answer"], "cut emoji ?")
        before = self.saved.read_bytes()
        with self.assertRaises(RecordCheckError):
            cases.write_json(self.saved, {"answer": "\ud83d"})
        self.assertEqual(self.saved.read_bytes(), before)

    def test_a_fault_or_ctrl_c_is_not_reported_as_a_failed_check(self):
        for error, words in ((KeyError("x"), "a fault in Record Check"), (KeyboardInterrupt, "from the keyboard")):
            with mock.patch.object(cases, "load_cases", side_effect=error):
                code, _, err = run_cli("verify", self.file)
            self.assertEqual(code, 2)  # Python itself would give 1 for a fault, which means that the check failed
            self.assertIn(words, err)

    def test_an_answer_changed_to_fit_the_reader_fails(self):
        self.edit(lambda d: d["cases"][0].update(answer=338))
        code, out, _ = self.check("return 640")
        self.assertEqual(code, 1)
        self.assertIn("c1: the case file said 640, now says 338", out)

    def test_a_case_taken_out_fails(self):
        self.edit(lambda d: d["cases"].pop())
        code, out, _ = self.check("return 640")
        self.assertEqual(code, 1)
        self.assertIn("c2: taken out of the case file", out)

    def test_a_new_case_passes_and_is_named(self):
        (self.folder / "documents" / "c3.txt").write_text("640 patients", encoding="utf-8")
        self.edit(lambda d: d["cases"].append(make_case("c3")))
        code, out, _ = self.check("return 640")
        self.assertEqual(code, 0)
        self.assertIn("nothing to compare: c3", out)

    def test_a_damaged_or_foreign_saved_run_is_refused(self):
        self.saved.write_text("{}", encoding="utf-8")
        self.assertEqual(self.check("return 640")[0], 2)
        for results in ([{"id": "c1"}], [{"id": ["c1"], "answer": 640, "expected": 640}]):
            cases.write_json(self.saved, {"format": judge.RUN_FORMAT, "cases": "test", "results": results})
            self.assertEqual(self.check("return 640")[0], 2)


class Guide(unittest.TestCase):
    """The pages must not drift away from the program."""

    def test_every_command_in_the_pages_is_one_the_program_accepts(self):
        root = MADE_UP.parent.parent
        found = 0
        for page in ("README.md", "CASE-FILE.md", "examples/clinical_trials/README.md"):
            for line in (root / page).read_text(encoding="utf-8").splitlines():
                if line.startswith("record-check "):
                    cli.build_parser().parse_args(shlex.split(line)[1:])  # would raise SystemExit
                    found += 1
        self.assertGreaterEqual(found, 9)

    def test_the_output_shown_in_the_readme_is_what_the_program_prints(self):
        root = MADE_UP.parent.parent
        page = (root / "README.md").read_text(encoding="utf-8")
        shown = page.split("Part of what it prints:\n\n```\n")[1].split("\n```")[0].splitlines()
        trials = root / "examples" / "clinical_trials"
        printed = run_cli("compare", trials / "runs" / "version-1.json", trials / "runs" / "version-2.json",
                          "--cases", trials / "cases.json")[1].splitlines()
        places = [printed.index(line) for line in shown if line]  # stops here if a line is not printed
        self.assertEqual(places, sorted(places))


class MadeUpExample(unittest.TestCase):
    """The first commands in the README, run as a separate program."""

    def test_readme_commands(self):
        env = dict(os.environ, PYTHONIOENCODING="ascii")  # a console that cannot show every character
        base = [sys.executable, "-m", "record_check", "run", str(MADE_UP / "cases.json"),
                "--against", str(MADE_UP / "runs" / "before.json"), "--reader"]
        root = MADE_UP.parent.parent
        same = subprocess.run(base + [f"{MADE_UP / 'reader_before.py'}:read"], capture_output=True, env=env, cwd=root)
        self.assertEqual(same.returncode, 0, same.stderr)
        moved = subprocess.run(base + [f"{MADE_UP / 'reader_after.py'}:read"], capture_output=True, env=env, cwd=root)
        self.assertEqual(moved.returncode, 1, moved.stderr)
        self.assertIn(b"made-up-a  640 -> 338  RIGHT ANSWER TURNED WRONG", moved.stdout)

    def test_the_answers_hold_the_words_quoted(self):
        self.assertEqual(run_cli("verify", MADE_UP / "cases.json")[0], 0)


if __name__ == "__main__":
    unittest.main()
