"""Reading on demand: cases with no answer on file, answers recorded one at a time, and random samples."""
import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

from record_check import cases, judge, on_demand
from record_check.cases import AFTER_SEEING, NO_ANSWER, NOT_CONFIRMED, RecordCheckError

from .test_package import Workspace, make_case, person, run_cli
from .test_trial_example import TRIALS

ONE, TWO = "confirmed by one person", "confirmed by two people"


def unread(name="c1", **changes):
    """A case that nobody has read: a document and a question."""
    case = {"id": name, "document": {"id": "made-up", "file": f"{name}.txt"}, "question": "How many people?",
            "status": NO_ANSWER}
    case.update(changes)
    return case


class OnDemand(Workspace):
    def load(self):
        return json.loads(self.file.read_text(encoding="utf-8"))

    def case(self, name="c1"):
        return next(c for c in self.load()["cases"] if c["id"] == name)

    def save_run(self, name, **answers):
        """A saved run in which the reader gave these answers, made with the case file as it is now."""
        path = self.folder / f"{name}.json"
        results = [{"id": k, "answer": v, "reason": "", "words": ""} for k, v in answers.items()]
        cases.write_json(path, judge.make_run(self.load(), results, "r.py:read", "test"))
        return path

    def compare(self, before, now, *more):
        return run_cli("compare", before, now, "--cases", self.file, *more)

    def confirm(self, name="c1", *more, answer="640", who="Reader A", saw="--saw-no-other-answer"):
        given = ["--not-stated"] if answer is None else ["--answer", answer, "--words", "640 patients"]
        return run_cli("confirm", self.file, name, *given, "--who", who, "--how", "read it", saw, *more)


class Unread(OnDemand):
    """Part a: comparing two runs when some or all documents have no answer on file."""

    def test_a_case_with_no_answer_is_accepted_and_counted_apart(self):
        self.write(unread("c1"), make_case("c2"))
        code, out, _ = run_cli("verify", self.file)
        self.assertEqual(code, 0)
        self.assertIn("No answer on file yet: 1 of 2.\n", out)

    def test_a_case_that_says_no_answer_may_not_hold_one(self):
        for extra in ({"answer": 640}, {"answer": None}, {"supporting_words": ["640"]}, {"read_by": [person("A")]}):
            self.write(unread(**extra))
            code, _, err = run_cli("verify", self.file)
            self.assertEqual(code, 2, extra)
            self.assertIn(f'status says "{NO_ANSWER}" but the case has', err)

    def test_leaving_out_the_answer_without_saying_so_is_still_refused(self):
        for status in cases.PEOPLE_NEEDED:
            case = make_case(status=status, read_by=[person("A"), person("B")])
            del case["answer"]
            self.assertTrue(any("answer is missing" in b for b in cases.case_problems(case)), status)

    def test_a_case_file_with_no_cases_is_refused(self):
        self.write()
        for command in (("verify", self.file), ("sample", self.file, "--size", "1"),
                        ("confirm", self.file, "c1", "--answer", "1", "--words", "1", "--who", "A", "--how", "x",
                         "--saw-no-other-answer")):
            code, _, err = run_cli(*command)
            self.assertEqual(code, 2)
            self.assertIn("at least one case", err)

    def test_every_moved_answer_is_flagged_when_no_answer_is_on_file(self):
        self.write(*(unread(f"c{n}") for n in range(1, 6)))
        before = self.save_run("before", c1=640, c2=640, c3=None, c4="yes", c5=None)
        now = self.save_run("now", c1=338, c2=None, c3=640, c4="yes", c5=None)
        for option in judge.FAIL_ON:  # a move that nobody can judge never passes
            code, out, _ = self.compare(before, now, "--fail-on", option)
            self.assertEqual(code, 1, option)
            self.assertIn("3 answers moved.\n", out)
            for name in ("c1", "c2", "c3"):
                self.assertIn(f"\n  {name}  made-up  {name}.txt\n", out)
            self.assertIn("CHECK FAILED: 3 moved answers need a person to read.", out)
            self.assertIn("Readings used so far: 0. Moved answers judged automatically: 0. "
                          "Moved answers still needing a person: 3.\n", out)

    def test_nothing_moved_passes_with_no_answers_on_file(self):
        self.write(unread())
        run = self.save_run("run", c1=640)
        code, out, _ = self.compare(run, run)
        self.assertEqual(code, 0)
        self.assertIn("No answer moved.", out)

    def test_the_two_answers_are_hidden_from_the_person_unless_asked_for(self):
        self.write(unread())
        before, now = self.save_run("before", c1=7771), self.save_run("now", c1=8882)
        out = self.compare(before, now)[1]
        self.assertFalse("7771" in out or "8882" in out)
        self.assertIn("--show-answers", out)
        out = self.compare(before, now, "--show-answers")[1]
        self.assertIn("  c1  7771 -> 8882  made-up", out)
        self.assertIn("--saw-another-answer", out)

    def test_answers_on_file_are_judged_and_the_rest_listed(self):
        self.write(make_case("c1", status=ONE, read_by=[person("A")]), unread("c2"),
                   make_case("c3", status=ONE, read_by=[person("A")]))
        before = self.save_run("before", c1=640, c2=640, c3=338)
        now = self.save_run("now", c1=338, c2=338, c3=640)
        code, out, _ = self.compare(before, now)
        self.assertEqual(code, 1)
        self.assertIn("  c1  640 -> 338  RIGHT ANSWER TURNED WRONG\n", out)
        self.assertIn("  c3  338 -> 640  better\n", out)
        self.assertIn("CHECK FAILED: 1 right answer turned wrong; 1 moved answer needs a person to read.", out)
        self.assertIn("Readings used so far: 2. Moved answers judged automatically: 2. "
                      "Moved answers still needing a person: 1.\n", out)

    def test_an_answer_no_person_has_confirmed_still_needs_a_person(self):
        self.write(make_case())  # an AI tool's answer
        code, out, _ = self.compare(self.save_run("before", c1=640), self.save_run("now", c1=338))
        self.assertEqual(code, 1)
        self.assertIn("RIGHT ANSWER TURNED WRONG", out)  # judged as before, so that nothing passes that failed
        self.assertIn("Judged by an answer that no person has confirmed, so a person should read: c1\n", out)
        self.assertIn("judged automatically: 0. Moved answers still needing a person: 1.", out)

    def test_without_an_answer_two_ways_of_writing_a_number_count_as_moved_only_if_in_doubt(self):
        self.assertFalse(judge.moved(640, "640", unread()))
        self.assertFalse(judge.moved("YES", "yes ", unread()))
        self.assertTrue(judge.moved(7, "007", unread()))  # the right answer may be the text "007"
        self.assertTrue(judge.moved("2,393", "2393", unread()))
        self.assertTrue(judge.moved(None, 640, unread()))
        self.assertFalse(judge.moved(None, None, unread()))

    def test_run_works_with_no_answers_and_its_saved_run_can_be_compared(self):
        self.write(unread("c1"), unread("c2"))
        saved = self.folder / "saved.json"
        code, out, err = run_cli("run", self.file, "--reader", self.reader("a", "return 640"), "--save", saved, "--all")
        self.assertEqual(code, 0, err)
        self.assertIn(f"  {NO_ANSWER:<42}{2:>10}\n", out)
        self.assertIn("Readings used so far: 0. Cases with a confirmed answer: 0 of 2.\n", out)
        self.assertNotIn("expected", json.loads(saved.read_text(encoding="utf-8"))["results"][0])
        code, out, _ = run_cli("run", self.file, "--reader", self.reader("b", "return 338"), "--against", saved,
                               "--save", saved)
        self.assertEqual(code, 1)
        self.assertIn("2 moved answers need a person to read", out)
        self.assertIn("Not saved", out)

    def test_taking_a_confirmed_answer_out_of_the_case_file_fails(self):
        self.write(make_case(status=ONE, read_by=[person("A")]))
        run = self.save_run("run", c1=640)
        self.write(unread())
        code, out, _ = self.compare(run, run)
        self.assertEqual(code, 1)
        self.assertIn("c1: the case file said 640, now says no answer on file", out)


class Confirm(OnDemand):
    """Part b: recording what a person read."""

    def test_the_next_comparison_judges_the_confirmed_answer(self):
        self.write(unread("c1"), unread("c2"))
        before, now = self.save_run("before", c1=640, c2=338), self.save_run("now", c1=338, c2=640)
        self.assertEqual(self.compare(before, now)[0], 1)
        code, out, err = self.confirm("c2")
        self.assertEqual(code, 0, err)
        self.assertIn("Recorded for c2: 640.\nStatus: confirmed by one person.\n", out)
        self.assertIn("Readings used so far: 1. Cases with a confirmed answer: 1 of 2.\n", out)
        out = self.compare(before, now)[1]
        self.assertIn("  c2  338 -> 640  better\n", out)
        self.assertIn("CHECK FAILED: 1 moved answer needs a person to read.", out)
        self.confirm("c1")
        out = self.compare(before, now)[1]
        self.assertIn("  c1  640 -> 338  RIGHT ANSWER TURNED WRONG\n", out)
        self.assertIn("CHECK FAILED: 1 right answer turned wrong.", out)
        self.assertEqual(self.compare(now, before)[0], 1)  # c2 now loses its right answer

    def test_a_harmless_change_passes_once_it_is_read(self):
        self.write(unread())
        before, now = self.save_run("before", c1=338), self.save_run("now", c1=640)
        self.assertEqual(self.compare(before, now)[0], 1)
        self.confirm()
        self.assertEqual(self.compare(before, now)[0], 0)

    def test_who_when_and_how_are_written(self):
        self.write(unread())
        self.confirm("c1", "--date", "2027-01-15", "--page", "3", "--note", "n")
        case = self.case()
        self.assertEqual((case["answer"], case["status"], case["page"], case["note"]), (640, ONE, "3", "n"))
        self.assertEqual(case["read_by"], [{"who": "Reader A", "person": True, "how": "read it", "date": "2027-01-15",
                                            "saw_another_answer": False}])
        self.assertEqual(run_cli("verify", self.file)[0], 0)

    def test_the_person_must_say_whether_they_saw_another_answer(self):
        self.write(unread())
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            run_cli("confirm", self.file, "c1", "--answer", "640", "--words", "640", "--who", "A", "--how", "x")
        self.confirm(saw="--saw-another-answer")
        self.assertEqual(self.case()["status"], AFTER_SEEING)

    def test_a_document_that_states_no_answer(self):
        self.write(unread())
        before, now = self.save_run("before", c1=None), self.save_run("now", c1=640)
        self.confirm(answer=None)
        self.assertIsNone(self.case()["answer"])
        self.assertIn("ANSWER GIVEN WHERE THE DOCUMENT STATES NONE", self.compare(before, now)[1])

    def test_a_second_person_makes_two_only_if_independent(self):
        self.write(unread())
        self.confirm(who="Reader A")
        self.confirm(who="reader  a")  # the same person again
        self.assertEqual(self.case()["status"], ONE)
        self.confirm(who="Reader B", saw="--saw-another-answer")
        self.assertEqual(self.case()["status"], ONE)
        self.confirm(who="Reader B")  # has read it before, so no longer independent
        self.assertEqual(self.case()["status"], ONE)
        self.confirm(who="Reader C")
        self.assertEqual(self.case()["status"], TWO)
        self.assertEqual(len(self.case()["read_by"]), 5)
        self.assertEqual(on_demand.readings(self.load()), 5)

    def test_one_independent_reading_after_one_that_was_not_makes_one(self):
        self.write(unread())
        self.confirm(who="Reader A", saw="--saw-another-answer")
        self.confirm(who="Reader B")
        self.assertEqual(self.case()["status"], ONE)

    def test_a_person_can_confirm_an_answer_an_ai_tool_read(self):
        self.write(make_case())
        self.assertEqual(self.confirm()[0], 0)
        self.assertEqual((self.case()["status"], len(self.case()["read_by"])), (ONE, 2))

    def test_a_different_answer_is_refused_and_not_shown(self):
        self.write(make_case(answer=7771, status=ONE, read_by=[person("Reader A")]))
        old = self.file.read_bytes()
        code, _, err = self.confirm(who="Reader B")
        self.assertEqual((code, self.file.read_bytes()), (2, old))
        self.assertIn("already holds a different answer", err)
        self.assertNotIn("7771", err)

    def test_a_confirmed_answer_that_later_changes_stays_on_record_and_is_reported(self):
        self.write(unread())
        before, now = self.save_run("before", c1=640), self.save_run("now", c1=338)
        self.confirm()
        with_answer = self.save_run("with-answer", c1=640)
        code, _, err = run_cli("confirm", self.file, "c1", "--answer", "338", "--words", "338 of them men", "--who",
                               "Reader A", "--how", "read it again", "--saw-no-other-answer", "--replace")
        self.assertEqual(code, 0, err)
        case = self.case()
        self.assertEqual((case["answer"], case["supporting_words"]), (338, ["338 of them men"]))
        self.assertEqual(case["status"], AFTER_SEEING)  # the same person changed, so it is not independent
        self.assertEqual((case["read_by"][-1]["replaced_answer"], case["read_by"][-1]["replaced_status"]), (640, ONE))
        code, out, _ = self.compare(before, now)
        self.assertEqual(code, 0)  # judged by the answer now on file
        self.assertIn("A confirmed answer was replaced later: c1, 640 -> 338.\n", out)
        code, out, _ = self.compare(with_answer, with_answer)
        self.assertEqual(code, 1)  # a run judged by the earlier answer fails until a new one is saved
        self.assertIn("c1: the case file said 640, now says 338", out)

    def test_another_person_who_settles_a_difference_counts_once(self):
        self.write(make_case(answer=338, status=TWO, read_by=[person("Reader A"), person("Reader B")]))
        self.assertEqual(self.confirm("c1", "--replace", who="Reader C")[0], 0)
        self.assertEqual((self.case()["answer"], self.case()["status"]), (640, ONE))

    def test_what_cannot_be_recorded_is_refused_and_nothing_is_written(self):
        self.write(unread())
        old = self.file.read_bytes()
        base = ("confirm", self.file, "c1", "--who", "A", "--how", "x", "--saw-no-other-answer")
        for more, words in ((("--answer", "640"), "must quote"),
                            (("--answer", "640", "--words", "641 patients"), "not in the document"),
                            (("--answer", "cannot read", "--words", "640"), "--not-stated"),
                            (("--answer", "640", "--words", "640", "--date", "15/01/2027"), "is not a date"),
                            (("--not-stated", "--who", " "), "read_by must list")):
            code, _, err = run_cli(*base, *more)
            self.assertEqual((code, self.file.read_bytes()), (2, old), more)
            self.assertIn(words, err)
        self.assertIn('no case "c9"', self.confirm("c9")[2])

    def test_a_changed_document_is_refused(self):
        self.write(unread())
        run_cli("freeze", self.file)
        (self.folder / "documents" / "c1.txt").write_text("Now 640 patients, corrected.", encoding="utf-8")
        code, _, err = self.confirm()
        self.assertEqual(code, 2)
        self.assertIn("not the text that the case file was frozen with", err)

    def test_the_fingerprint_is_checked_first_and_renewed_after(self):
        self.write(unread("c1"), unread("c2"))
        self.confirm("c1")
        self.assertNotIn("fingerprint", self.load())  # never frozen, so left as it is
        self.assertIn("sha256", self.case("c1")["document"])
        run_cli("freeze", self.file)
        mark = self.load()["fingerprint"]
        self.assertEqual(self.confirm("c2")[0], 0)
        self.assertNotEqual(self.load()["fingerprint"], mark)
        self.assertEqual(run_cli("verify", self.file)[0], 0)
        self.edit(lambda d: d["cases"][0].update(answer=338))  # changed by hand, not through the command
        code, _, err = self.confirm("c2")
        self.assertEqual(code, 2)
        self.assertIn("changed since it was frozen", err)

    def test_without_the_documents_it_says_the_quote_was_not_looked_up(self):
        self.write(unread())
        (self.folder / "documents" / "c1.txt").unlink()
        code, out, _ = self.confirm()
        self.assertEqual(code, 0)
        self.assertIn("quoted words were not looked up", out)

    def test_how_a_typed_answer_is_understood(self):
        for typed, wanted in (("2393", 2393), ("2,393", 2393), ("-5", -5), ("0", 0), ("1.5", 1.5), ("007", "007"),
                              ("yes", "yes"), ("5 kg", "5 kg"), ("2,39", "2,39"), ("0,123", "0,123"),
                              ("NaN", "NaN"), ("9" * 400, "9" * 400)):
            got = on_demand.typed_answer(typed)
            self.assertEqual((got, type(got)), (wanted, type(wanted)))
        self.write(unread(), text="It was -5 degrees.")
        code, _, err = run_cli("confirm", self.file, "c1", "--answer", "-5", "--words", "-5 degrees", "--who", "A",
                               "--how", "x", "--saw-no-other-answer")
        self.assertEqual((code, self.case()["answer"]), (0, -5), err)

    def test_one_reading_that_answers_two_questions_counts_once(self):
        document = {"id": "made-up", "file": "shared.txt"}
        self.write(unread("c1", document=document), unread("c2", document=document))
        self.confirm("c1")
        self.confirm("c2")
        self.assertEqual(on_demand.readings(self.load()), 1)


class Sample(OnDemand):
    """Part c: a random sample to read up front."""

    def draw(self, size, *more):
        return run_cli("sample", self.file, "--size", size, *more)

    def test_the_same_seed_gives_the_same_documents_in_any_order(self):
        names = [f"c{n}.txt" for n in range(20)]
        first = on_demand.draw(names, 5, "7")
        self.assertEqual(first, ["c7.txt", "c12.txt", "c9.txt", "c16.txt", "c5.txt"])  # fixed, on every system
        self.assertEqual(on_demand.draw(reversed(names), 5, "7"), first)
        self.assertEqual(on_demand.draw(names, 9, "7")[:5], first)
        self.assertNotEqual(on_demand.draw(names, 5, "8"), first)

    def test_every_document_is_drawn_about_equally_often(self):
        names = [f"c{n}.txt" for n in range(10)]
        times = {n: 0 for n in names}
        for seed in range(2000):
            for n in on_demand.draw(names, 3, str(seed)):
                times[n] += 1
        self.assertTrue(all(520 <= t <= 680 for t in times.values()), times)  # 600 expected, about 20 either way

    def test_the_seed_and_the_draw_are_recorded(self):
        self.write(*(unread(f"c{n}") for n in range(5)))
        run_cli("freeze", self.file)
        code, out, err = self.draw(2, "--seed", "7")
        self.assertEqual(code, 0, err)
        sample, = self.load()["samples"]
        self.assertEqual((sample["seed"], sample["size"], sample["drawn_from"], sample["already_confirmed"]),
                         ("7", 2, 5, 0))
        self.assertEqual(sample["documents"], on_demand.draw([f"c{n}.txt" for n in range(5)], 2, "7"))
        self.assertIn("seed 7, recorded in the case file.", out)
        self.assertIn("Readings used so far: 0. Cases with a confirmed answer: 0 of 5.\n", out)
        self.assertEqual(run_cli("verify", self.file)[0], 0)  # the fingerprint was renewed

    def test_a_seed_is_made_and_recorded_if_none_is_given(self):
        self.write(*(unread(f"c{n}") for n in range(5)))
        out = self.draw(2)[1]
        self.assertIn(f"seed {self.load()['samples'][0]['seed']}, recorded", out)

    def test_the_same_draw_again_adds_nothing_and_another_is_kept_beside_it(self):
        self.write(*(unread(f"c{n}") for n in range(5)))
        self.draw(2, "--seed", "7")
        old = self.file.read_bytes()
        self.assertIn("Nothing was added", self.draw(2, "--seed", "7")[1])
        self.assertEqual(self.file.read_bytes(), old)
        self.assertIn("CAUTION: the case file now records 2 draws", self.draw(2, "--seed", "8")[1])
        self.assertEqual([s["seed"] for s in self.load()["samples"]], ["7", "8"])

    def test_a_sample_larger_than_the_set_is_refused(self):
        self.write(unread("c1"), unread("c2"))
        old = self.file.read_bytes()
        code, _, err = self.draw(3)
        self.assertEqual((code, self.file.read_bytes()), (2, old))
        self.assertIn("cannot draw 3 documents: the case file has 2", err)
        self.assertEqual(self.draw(2)[0], 0)
        for size in ("0", "-1", "x"):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                run_cli("sample", self.file, f"--size={size}")

    def test_documents_are_drawn_not_cases(self):
        shared = {"id": "made-up", "file": "sub\\a.txt"}
        data = {"cases": [unread("c1", document=shared), unread("c2", document=dict(shared, file="sub/a.txt"))]}
        with self.assertRaisesRegex(RecordCheckError, "the case file has 1"):
            on_demand.add_sample(data, 2, "7", "2027-01-15")

    def test_the_report_says_what_the_sample_shows(self):
        self.write(unread("c1"), unread("c2"))
        run = self.save_run("run", c1=338, c2=338)
        self.draw(2, "--seed", "7")
        out = self.compare(run, run)[1]
        self.assertIn("Random sample (seed 7): 0 of 2 documents confirmed.\n  Still to read: ", out)
        self.confirm("c1")
        out = self.compare(run, run)[1]
        self.assertIn("1 of 2 documents confirmed. The later run is wrong on 1 of 1 case read in it: c1.\n", out)
        self.assertIn("Wrong in both runs, which a plain comparison of outputs cannot show: c1", out)

    def test_a_damaged_sample_is_refused(self):
        self.write(unread())
        for bad in ("7", [{"seed": "7"}], [{"seed": "7", "size": 2, "drawn_from": 5, "documents": ["c1.txt"]}]):
            self.edit(lambda d: d.update(samples=bad))
            code, _, err = run_cli("verify", self.file)
            self.assertEqual(code, 2, bad)
            self.assertIn("samples must be the list", err)


class WorkedExample(unittest.TestCase):
    """The clinical trial example, from an empty case file. It replays known answers; nobody reads anything."""

    @classmethod
    def setUpClass(cls):
        found = importlib.util.spec_from_file_location("worked_example", TRIALS / "worked_example.py")
        cls.script = importlib.util.module_from_spec(found)
        found.loader.exec_module(cls.script)
        kept = [TRIALS / "cases.json", *sorted((TRIALS / "runs").iterdir())]
        before = [p.read_bytes() for p in kept]
        holder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(holder.cleanup)
        cls.folder = Path(holder.name) / "my-folder"
        with contextlib.redirect_stdout(io.StringIO()) as out:
            cls.code = cls.script.main(cls.folder)
        cls.out = out.getvalue()
        cls.untouched = before == [p.read_bytes() for p in kept]
        cls.full = cases.load_cases(TRIALS / "cases.json")

    def test_it_changes_no_saved_answer_or_run_and_no_folder_that_is_there(self):
        self.assertEqual((self.code, self.untouched), (0, True))
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(self.script.main(self.folder), 2)

    def test_it_starts_with_no_answers(self):
        empty = self.script.empty_copy(self.full)
        self.assertEqual({tuple(sorted(c)) for c in empty["cases"]}, {("document", "id", "question", "status")})
        self.assertIn("No answer on file yet: 50 of 50.\n", self.out)

    def test_the_harmful_change_is_caught_at_the_second_of_five_readings(self):
        self.assertIn("CHECK FAILED: 5 moved answers need a person to read.", self.out)
        self.assertIn("caught at reading 2 of 5", self.out)
        self.assertIn("Readings used so far: 5. Moved answers judged automatically: 5. "
                      "Moved answers still needing a person: 0.\n", self.out)
        self.assertIn("trial-26  2393 -> 1267  RIGHT ANSWER TURNED WRONG", self.out)

    def test_the_sample_of_ten_showed_none_of_the_errors_that_stand_in_both_versions(self):
        self.assertIn("Readings used so far: 14. ", self.out)
        self.assertIn("10 of 10 documents confirmed. The later run is wrong on 0 of 10 cases read in it.\n", self.out)
        self.assertNotIn("Wrong in both runs", self.out)

    def test_the_replayed_answers_and_statuses_are_those_on_file_and_say_replay(self):
        known = {c["id"]: c for c in self.full["cases"]}
        made = [c for c in cases.load_cases(self.folder / "cases.json")["cases"] if cases.confirmed(c)]
        self.assertEqual(len(made), 14)
        for case in made:
            for part in ("answer", "status", "supporting_words"):
                self.assertEqual(case[part], known[case["id"]][part])
            self.assertTrue(all(r["how"].startswith("REPLAY") for r in case["read_by"]))

    def test_the_output_shown_on_the_page_is_what_it_prints(self):
        page = (TRIALS / "README.md").read_text(encoding="utf-8")
        shown = page.split("Part of what it prints:\n\n```\n")[1].split("\n```")[0].splitlines()
        printed, at = self.out.splitlines(), 0
        for line in shown:
            if line:
                at = printed.index(line, at) + 1  # stops here if a line is not printed, or not in this order
        self.assertGreater(len(shown), 10)

    @unittest.skipUnless((TRIALS / "documents").is_dir(), "abstracts not downloaded (see download.py)")
    def test_the_same_five_are_flagged_when_the_rewrite_runs_on_the_abstracts(self):
        with tempfile.TemporaryDirectory() as holder:
            again = Path(holder) / "again"
            with contextlib.redirect_stdout(io.StringIO()):
                self.script.main(again)
            cases.write_json(again / "cases.json", self.script.empty_copy(self.full))
            code, out, err = run_cli("run", again / "cases.json", "--reader", f"{TRIALS / 'enrol_rule_v2.py'}:read",
                                     "--against", again / "version-1.json", "--docs", TRIALS / "documents")
            self.assertEqual(code, 1, err)
            self.assertIn("CHECK FAILED: 5 moved answers need a person to read.", out)
            flagged = [line.split()[0] for line in out.splitlines() if line.startswith("  trial-")]
            self.assertEqual(flagged, ["trial-12", "trial-26", "trial-29", "trial-47", "trial-48"])
            code, out, err = run_cli("confirm", again / "cases.json", "trial-26", "--answer", "2393", "--words",
                                     "total of 2393 patients", "--who", "test", "--how", "replay of the answer on file",
                                     "--saw-another-answer", "--docs", TRIALS / "documents")
            self.assertEqual(code, 0, err)
            self.assertNotIn("not looked up", out)


if __name__ == "__main__":
    unittest.main()
