from enrol_rule import read
import unittest

class TestEnrolRule(unittest.TestCase):

    def test_simple_enrolment(self):
        self.assertEqual(read("100 patients were enrolled"), 100)

    def test_randomization(self):
        self.assertEqual(read("50 participants were randomized"), 50)

    def test_total_enrolment(self):
        self.assertEqual(read("A total of 250 patients were enrolled"), 250)

    def test_included_participants(self):
        self.assertEqual(read("200 participants included"), 200)

    def test_single_n(self):
        self.assertEqual(read("n = 150"), 150)

    def test_combined_phrasing(self):
        self.assertEqual(read("120 patients were enrolled and randomized"), 120)

    def test_with_extra_text(self):
        self.assertEqual(read("This study enrolled 75 women."), 75)

    def test_with_html(self):
        self.assertEqual(read("<u>10</u> patients were enrolled"), 10)

    def test_with_numbers_and_text(self):
        self.assertEqual(read("The study included 234 patients and 12 controls."), 234)

    def test_with_group_reference(self):
        self.assertEqual(read("50 patients in the treatment group"), None)

    def test_with_date(self):
         self.assertEqual(read("200 patients were enrolled January 2023"), None)

    def test_with_and(self):
        self.assertEqual(read("100 patients were enrolled and 50 were randomized"), 100)

    def test_word_number(self):
        self.assertEqual(read("fifty patients were enrolled"), 50)

    def test_with_decimals(self):
        self.assertEqual(read("12.5 patients were enrolled"), None)

    def test_more_than_one_number(self):
        self.assertEqual(read("100 patients were enrolled and 200 were randomized"), None)

    def test_no_number(self):
        self.assertEqual(read("Patients were enrolled."), None)
