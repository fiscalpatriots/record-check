from enrol_rule import read
import unittest


class ReadTest(unittest.TestCase):
    def check(self, text, expected):
        self.assertEqual(read(text)[0], expected)

    def test_count_without_noun(self):
        self.check('Of those screened, 200 were randomised.', 200)

    def test_new_noun(self):
        self.check('We studied 64 outpatients with gout.', 64)

    def test_entered_the_study(self):
        self.check('52 patients entered the study.', 52)

    def test_enrolment_of(self):
        self.check('Enrolment reached 310 by the close.', 310)

    def test_labelled_enrolment(self):
        self.check('Enrolment: 96.', 96)

    def test_sample_size(self):
        self.check('The sample consisted of 150 and was diverse.', 150)

    def test_registered(self):
        self.check('The centre registered 41 patients.', 41)

    def test_planned_size_rejected(self):
        self.check('A sample size of 200 was required.', None)

    def test_one_arm_rejected(self):
        self.check('Then 60 were randomised to placebo.', None)

    def test_original_wording(self):
        self.check('We enrolled 45 adults.', 45)

    def test_screened_not_counted(self):
        self.check('In all, 500 were screened.', None)


if __name__ == '__main__':
    unittest.main()
