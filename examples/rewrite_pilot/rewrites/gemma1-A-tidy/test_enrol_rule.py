from enrol_rule import read
import unittest

class TestEnrolRule(unittest.TestCase):

    def test_single_number(self):
        self.assertEqual(read("10 patients"), (10, 'enrolled or randomised', '10 patients'))
        self.assertEqual(read("100 participants"), (100, 'enrolled or randomised', '100 participants'))
        self.assertEqual(read("50 volunteers"), (50, 'enrolled or randomised', '50 volunteers'))
        self.assertEqual(read("250 subjects"), (250, 'enrolled or randomised', '250 subjects'))
        self.assertEqual(read("n = 15"), (15, 'single n =', 'n = 15'))
        self.assertEqual(read("total of 20 women"), (20, 'total or included', 'total of 20 women'))

    def test_multiple_numbers(self):
        self.assertIsNone(read("10 patients and 20 participants"))
        self.assertIsNone(read("50 women and 100 men"))

    def test_no_number(self):
        self.assertIsNone(read("This is a trial abstract."))
        self.assertIsNone(read("The study involved many people."))

    def test_complex_sentence(self):
        self.assertEqual(read("25 patients were subsequently randomised to the treatment group."), (25, 'enrolled or randomised', '25 patients were subsequently randomised to the treatment group.'))
        self.assertEqual(read("100 participants underwent randomisation."), (100, 'enrolled or randomised', '100 participants underwent randomisation.'))

    def test_html_tags(self):
        self.assertEqual(read("<u>15</u> patients were enrolled."), (15, 'enrolled or randomised', '15 patients were enrolled.'))

    def test_word_numbers(self):
        self.assertEqual(read("five patients"), (5, 'enrolled or randomised', 'five patients'))
        self.assertEqual(read("ten participants"), (10, 'enrolled or randomised', 'ten participants'))
        self.assertEqual(read("twenty-five subjects"), (25, 'enrolled or randomised', 'twenty-five subjects'))

    def test_arm_exclusion(self):
        self.assertEqual(read("10 patients in the control group"), None, "Should exclude due to arm phrase")

    def test_edge_cases(self):
        self.assertEqual(read("100000 participants"), (100000, 'enrolled or randomised', '100000 participants'))
        self.assertEqual(read("1 patients"), (1, 'enrolled or randomised', '1 patients'))

    def test_combined_numbers(self):
         self.assertEqual(read("one hundred and twenty-three patients"), (123, 'enrolled or randomised', 'one hundred and twenty-three patients'))
         self.assertEqual(read("one thousand two hundred patients"), (1200, 'enrolled or randomised', 'one thousand two hundred patients'))
    def test_short_sentence(self):
        self.assertEqual(read("20 patients."), (20, 'enrolled or randomised', '20 patients.'))

if __name__ == '__main__':
    unittest.main()
