from enrol_rule import read
import unittest


class ReadTest(unittest.TestCase):
    def check(self, text, expected):
        self.assertEqual(read(text)[0], expected)

    def test_patients_then_randomised(self):
        self.check('120 patients were randomised to drug or placebo.', 120)

    def test_verb_then_count(self):
        self.check('We enrolled 45 adults with asthma.', 45)

    def test_total_of(self):
        self.check('A total of 1,204 participants took part.', 1204)

    def test_written_number(self):
        self.check('Twenty-four women were recruited.', 24)

    def test_n_equals(self):
        self.check('Methods: a crossover design (n = 36).', 36)

    def test_arm_count_skipped(self):
        self.check('30 patients in each group reported pain.', None)

    def test_two_numbers(self):
        self.check('We enrolled 50 patients. We enrolled 60 patients.', None)

    def test_too_small(self):
        self.check('We enrolled 3 patients.', None)

    def test_no_number(self):
        self.check('Patients were followed for a year.', None)

    def test_year_not_a_count(self):
        self.check('Between March 2019 and 2020 adults were seen.', None)

    def test_assigned_to_several_arms(self):
        self.check('25 patients were assigned to drug and 5 to placebo.', None)

    def test_completed(self):
        self.check('Of these, 88 students completed the survey.', 88)


if __name__ == '__main__':
    unittest.main()
