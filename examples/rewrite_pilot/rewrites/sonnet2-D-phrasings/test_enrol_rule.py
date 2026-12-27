from enrol_rule import read
import unittest


class ReadTests(unittest.TestCase):
    def check(self, text, number):
        self.assertEqual(read(text)[0], number)

    def test_existing_phrasing_still_works(self):
        self.check('We randomised 240 patients.', 240)

    def test_sample_size_statement(self):
        self.check('The sample size was 86.', 86)

    def test_enrolment_label(self):
        self.check('Enrollment: 152.', 152)

    def test_consisted_of(self):
        self.check('The sample consisted of 64 outpatients.', 64)

    def test_sample_of(self):
        self.check('We analysed data from 310 workers.', 310)

    def test_agreed_to_participate(self):
        self.check('45 outpatients agreed to participate.', 45)

    def test_enlisted(self):
        self.check('We enlisted 72 employees.', 72)

    def test_planned_size_is_not_enrolment(self):
        self.check('The required sample size was 200.', None)

    def test_size_needed_is_not_enrolment(self):
        self.check('A sample size of 128 was needed to detect a difference.', None)

    def test_screened_is_not_enrolment(self):
        self.check('We screened 900 outpatients.', None)

    def test_arm_count_is_skipped(self):
        self.check('We enlisted 30 employees in each group.', None)

    def test_two_different_numbers(self):
        self.check('The sample size was 80. Enrolment was 95.', None)


if __name__ == '__main__':
    unittest.main()
