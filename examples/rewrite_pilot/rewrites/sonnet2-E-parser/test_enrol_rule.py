from enrol_rule import read
import unittest


class ReadTests(unittest.TestCase):
    def check(self, text, number):
        self.assertEqual(read(text)[0], number)

    def test_people_were_randomised(self):
        self.check('240 adults were randomised.', 240)

    def test_randomised_people(self):
        self.check('We randomly assigned a total of 88 patients.', 88)

    def test_total_of(self):
        self.check('A total of 57 children attended.', 57)

    def test_completed(self):
        self.check('31 women completed the diary.', 31)

    def test_only_count(self):
        self.check('This trial had 64 healthy volunteers.', 64)

    def test_n_equals(self):
        self.check('Healthy controls (n = 19) were tested.', 19)

    def test_number_in_words(self):
        self.check('One hundred and twenty patients were enrolled.', 120)

    def test_arm_count_is_skipped(self):
        self.check('There were 30 patients in each group.', None)

    def test_two_numbers(self):
        self.check('We enrolled 50 patients. We enrolled 60 patients.', None)

    def test_percentage_is_not_a_count(self):
        self.check('Pain fell by 40 % in women.', None)

    def test_nothing_to_find(self):
        self.check('Pain scores improved.', None)


if __name__ == '__main__':
    unittest.main()
