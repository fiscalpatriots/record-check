"""The clinical trial example must give the counts of the December 2026 pilot, exactly.

These tests use the saved answers, so they need no download. If the abstracts have been downloaded, the last test
also runs both rules again and compares every answer.
"""
import contextlib
import csv
import hashlib
import http.client
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from record_check import cases, judge, readers

from .test_package import run_cli

TRIALS = Path(__file__).resolve().parent.parent / "examples" / "clinical_trials"

# SHA-256 of each file on the day it was frozen, 24 December 2026, before any result was seen.
FROZEN = {
    "enrol_rule_v1.py": "cb805ca2bd46688c26751fe0e4e0aa3a0e9d99891331a310d2212681eabd9f71",
    "enrol_rule_v2.py": "054c317f6219923a1300add13f306fcc6d163476087c143d23ea5994ad973f3b",
    "unit_tests_by_ai_rev1.py": "78dbf0b11fe6b09665d018c66a92d9ba958079cf75113a35f82d418fd818672b",
    "pilot-record/PLAN-pilot-rev1.txt": "96a1ea2ebdf880d03662818ba038a9a54e6e151b6fceb600302fb26cb13becc9",
    "pilot-record/RULE-BEHAVIOUR-rev1.txt": "3e169d9dfd4059d4aeaeab23874c88af1639aaf6de51d0082d55b6aba22fdc31",
    "pilot-record/fetch_rev1.py": "7b785370f93f0bb31d0a255742b92747d781fa22afa3fc996ae412e8d810c875",
}
# The log that the drawing script then wrote. It has Windows line endings, which git must leave as they are.
DRAW_LOG = "a1a317f8383367d92e86a50f98adccf92264c9b7fde63f141707b7d5860fcd77"


class TrialExample(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = cases.load_cases(TRIALS / "cases.json")
        cls.v1 = judge.load_run(TRIALS / "runs" / "version-1.json", cls.data)
        cls.v2 = judge.load_run(TRIALS / "runs" / "version-2.json", cls.data)

    def test_the_rules_and_plan_are_the_frozen_ones(self):
        for name, wanted in FROZEN.items():
            self.assertEqual(hashlib.sha256((TRIALS / name).read_bytes()).hexdigest(), wanted, name)

    def test_the_cases_are_the_trials_kept_in_the_draw_log(self):
        log = TRIALS / "pilot-record" / "test-draw-log-rev1.csv"
        self.assertEqual(hashlib.sha256(log.read_bytes()).hexdigest(), DRAW_LOG)
        rows = list(csv.DictReader(io.StringIO(log.read_text(encoding="utf-8"))))
        kept = [(f"ClinicalTrials.gov {r['trial']}, actual enrollment", f"PMID:{r['pmid']}")
                for r in rows if r["result"] == "KEPT"]
        self.assertEqual((len(rows), len(kept)), (132, 50))
        self.assertEqual(kept, [(c["other_record"]["source"], c["document"]["id"]) for c in self.data["cases"]])

    def test_counts_against_what_the_abstracts_say(self):
        self.assertEqual(judge.count(self.data, self.v1), {"right": 32, "wrong": 6, "cannot read": 12})
        self.assertEqual(judge.count(self.data, self.v2), {"right": 34, "wrong": 5, "cannot read": 11})

    def test_counts_against_the_trial_registry(self):
        self.assertEqual(judge.count_other(self.data, self.v1), {"equal": 17, "different": 21, "cannot read": 12})
        self.assertEqual(judge.count_other(self.data, self.v2), {"equal": 20, "different": 19, "cannot read": 11})

    def test_where_cannot_read_was_the_right_response(self):
        silent = [c["id"] for c in self.data["cases"] if c["answer"] is None]
        self.assertEqual(silent, ["trial-02", "trial-10", "trial-12", "trial-19", "trial-43"])
        for run, wanted in ((self.v1, ["trial-02", "trial-10", "trial-19"]),
                            (self.v2, ["trial-02", "trial-10", "trial-12", "trial-19"])):
            self.assertEqual([r["id"] for r in run["results"] if r["id"] in silent and r["answer"] is None], wanted)

    def test_five_answers_moved_and_one_did_harm(self):
        found = [(m["case"]["id"], m["before"]["answer"], m["now"]["answer"], m["kind"])
                 for m in judge.moves(self.data, self.v1, self.v2)]
        self.assertEqual(found, [
            ("trial-26", 2393, 1267, judge.HARMFUL),
            ("trial-12", 24, None, judge.BETTER),
            ("trial-29", None, 340, judge.BETTER),
            ("trial-47", 47, 145, judge.BETTER),
            ("trial-48", None, 262, judge.BETTER),
        ])

    def test_four_answers_are_wrong_in_both_versions(self):
        self.assertEqual(judge.wrong_in_both(self.data, self.v1, self.v2),
                         ["trial-06", "trial-38", "trial-43", "trial-44"])

    def test_the_check_fails_on_the_rewrite(self):
        code, out, _ = run_cli("compare", TRIALS / "runs" / "version-1.json", TRIALS / "runs" / "version-2.json",
                               "--cases", TRIALS / "cases.json")
        self.assertEqual(code, 1)
        self.assertIn("trial-26  2393 -> 1267  RIGHT ANSWER TURNED WRONG", out)
        self.assertIn("Answers in the case file: 45 of 50 confirmed by one person.\n", out)
        self.assertIn("Answers in the case file: 5 of 50 confirmed by one person after seeing another answer.\n", out)
        self.assertNotIn("50 of 50", out)

    def test_the_unit_tests_show_no_difference(self):
        done = subprocess.run([sys.executable, str(TRIALS / "unit_tests_by_ai_rev1.py")], capture_output=True, text=True)
        self.assertIn("enrol_rule_v1 unit tests passed 13 of 14", done.stdout)
        self.assertIn("enrol_rule_v2 unit tests passed 13 of 14", done.stdout)
        failed = [line for line in done.stdout.splitlines() if line.startswith("    (")]
        self.assertEqual(len(failed), 2)
        self.assertTrue(all("Of 210 people screened" in line for line in failed))

    def test_the_first_20_cases_alone_would_miss_it(self):
        first = dict(self.data, cases=self.data["cases"][:20])
        self.assertEqual([m["case"]["id"] for m in judge.moves(first, self.v1, self.v2)], ["trial-12"])

    def test_the_registry_alone_would_miss_it(self):
        by_registry = dict(self.data, cases=[dict(c, answer=c["other_record"]["answer"]) for c in self.data["cases"]])
        kinds = {m["case"]["id"]: m["kind"] for m in judge.moves(by_registry, self.v1, self.v2)}
        self.assertEqual(kinds["trial-26"], judge.STILL_WRONG)
        self.assertNotIn(judge.HARMFUL, kinds.values())

    def person_check(self):
        with open(TRIALS / "pilot-record" / "person-check-rev1.csv", encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual([r["trial"] for r in rows], [c["id"] for c in self.data["cases"]])
        return rows, [int(r["his_first_answer"]) if r["his_first_answer"] else None for r in rows]

    def test_one_person_checked_the_answers_and_first_differed_on_five(self):
        self.assertEqual({r["who"] for c in self.data["cases"] for r in c["read_by"] if r["person"]}, {"Khaled Alkurd"})
        rows, first = self.person_check()
        differed = {c["id"]: a for c, a in zip(self.data["cases"], first) if a != c["answer"]}
        self.assertEqual(differed, {"trial-06": 87, "trial-12": 24, "trial-31": None, "trial-38": 604, "trial-43": 68})
        self.assertEqual([r["trial"] for r in rows if r["same"] == "no"], list(differed))
        for case in self.data["cases"]:  # the case file must say so too, and only there
            self.assertEqual(case["status"], cases.AFTER_SEEING if case["id"] in differed else "confirmed by one person")
            how = [r["how"] for r in case["read_by"] if r["person"]]
            self.assertEqual(len(how), 2 if case["id"] in differed else 1, case["id"])
            if case["id"] in differed:
                a = differed[case["id"]]
                self.assertIn(f"first answer was different: {'the abstract does not say' if a is None else a}", how[0])
                self.assertIn("not independent", how[1])
        self.assertIn("45 is the independent count, not 50", self.data["about"])
        unseen = [r["same"] for r in rows if r["trial_in_report_he_had_read"] == "no"]
        self.assertEqual((unseen.count("yes"), len(unseen)), (39, 43))

    def test_counts_against_his_first_answers(self):
        first = dict(self.data, cases=[dict(c, answer=a) for c, a in zip(self.data["cases"], self.person_check()[1])])
        self.assertEqual(judge.count(first, self.v1), {"right": 35, "wrong": 3, "cannot read": 12})
        self.assertEqual(judge.count(first, self.v2), {"right": 36, "wrong": 3, "cannot read": 11})
        kinds = {m["case"]["id"]: m["kind"] for m in judge.moves(first, self.v1, self.v2)}
        self.assertEqual((kinds["trial-26"], kinds["trial-12"]), (judge.HARMFUL, judge.LOST))
        self.assertEqual(judge.wrong_in_both(first, self.v1, self.v2), ["trial-43", "trial-44"])

    def test_only_short_quotes_are_shipped(self):
        quotes = [w for c in self.data["cases"] for w in c["supporting_words"]]
        quotes += [r["words"].replace(" ...", "") for run in (self.v1, self.v2) for r in run["results"]]
        self.assertLessEqual(max(len(q.split()) for q in quotes), readers.MAX_QUOTE_WORDS)

    @unittest.skipUnless((TRIALS / "documents").is_dir(), "abstracts not downloaded (see download.py)")
    def test_running_the_rules_again_gives_every_saved_answer(self):
        texts = cases.load_documents(self.data, TRIALS / "documents")
        self.assertEqual(cases.changed_documents(self.data, texts), [])
        for name, saved in (("enrol_rule_v1.py", self.v1), ("enrol_rule_v2.py", self.v2)):
            with readers.function_reader(f"{TRIALS / name}:read") as read:
                results = readers.run_reader(read, self.data, texts)
            self.assertEqual([r["answer"] for r in results], [r["answer"] for r in saved["results"]])


class Download(unittest.TestCase):
    """The download script, with made-up replies in place of the public service."""

    TEXTS = {"1": "One: 640 patients.", "2": "Two: n \u2265 5."}

    def setUp(self):
        found = importlib.util.spec_from_file_location("download", TRIALS / "download.py")
        self.script = importlib.util.module_from_spec(found)
        found.loader.exec_module(self.script)
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.folder = Path(holder.name)
        made = [{"document": {"id": f"PMID:{n}", "file": f"{n}.txt", "sha256": cases.document_fingerprint(text)}}
                for n, text in self.TEXTS.items()]
        (self.folder / "cases.json").write_text(json.dumps({"cases": made}), encoding="utf-8")

    def go(self, *replies):
        """Exit code, printed text and number of requests. A reply is {number: abstract}, other text, or an error."""
        made = []
        for r in replies:
            if isinstance(r, dict):
                r = json.dumps({"resultList": {"result": [{"pmid": n, "abstractText": t} for n, t in r.items()]}})
            made.append(r if isinstance(r, Exception) else io.BytesIO(r.encode("utf-8")))
        with mock.patch.object(self.script, "HERE", self.folder), mock.patch("time.sleep"), \
                mock.patch("urllib.request.urlopen", side_effect=made) as asked, \
                contextlib.redirect_stdout(io.StringIO()) as out:
            code = self.script.main()
        return code, out.getvalue(), asked.call_count

    def test_a_reply_cut_short_or_of_another_form_is_asked_for_again(self):
        code, out, asked = self.go(http.client.IncompleteRead(b""), '{"error": "busy"}', self.TEXTS)
        self.assertEqual((code, asked), (0, 3), out)
        self.assertEqual(self.go(), (0, "2 abstracts already here, 0 to fetch\n"
                                        "2 of 2 abstracts are here and unchanged.\n", 0))

    def test_a_file_cut_short_is_fetched_again(self):
        (self.folder / "documents").mkdir()
        (self.folder / "documents" / "1.txt").write_bytes(b"One: 6")
        (self.folder / "documents" / "2.txt").write_bytes(b"Two: n \xe2")  # half a character at the end
        code, out, asked = self.go(self.TEXTS)
        self.assertEqual((code, asked), (0, 1), out)
        self.assertEqual((self.folder / "documents" / "1.txt").read_text(encoding="utf-8"), self.TEXTS["1"])

    def test_a_text_that_changed_at_the_source_is_reported(self):
        code, out, _ = self.go(dict(self.TEXTS, **{"2": "Two, corrected."}))
        self.assertEqual(code, 1)
        self.assertIn("Not the text that the answers were read from: PMID:2", out)


if __name__ == "__main__":
    unittest.main()
