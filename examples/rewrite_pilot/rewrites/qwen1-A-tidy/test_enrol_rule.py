import unittest
from enrol_rule import read

class TestEnrolRule(unittest.TestCase):
    def test_basic_numbers(self):
        self.assertEqual(read("100 patients"), (100, 'enrolled or randomised', '100 patients'))
        self.assertEqual(read("two hundred patients"), (200, 'enrolled or randomised', 'two hundred patients'))
        self.assertEqual(read("500 patients"), (500, 'enrolled or randomised', '500 patients'))
    
    def test_single_n(self):
        self.assertEqual(read("n = 100"), (100, 'single n =', 'n = 100'))
        self.assertEqual(read("n=100 patients"), (100, 'single n =', 'n=100 patients'))
        self.assertEqual(read("n = 100 patients"), (100, 'single n =', 'n = 100 patients'))
    
    def test_total_or_included(self):
        self.assertEqual(read("total of 100 patients"), (100, 'total or included', 'total of 100 patients'))
        self.assertEqual(read("100 patients included"), (100, 'total or included', '100 patients included'))
        self.assertEqual(read("100 patients completed"), (100, 'total or included', '100 patients completed'))
    
    def test_only_count(self):
        self.assertEqual(read("100 patients"), (100, 'only count of people', '100 patients'))
        self.assertEqual(read("100 patients who are adults"), (100, 'only count of people', '100 patients who are adults'))
    
    def test_multiple_numbers(self):
        self.assertEqual(read("100 patients and 200 participants"), (None, 'more than one number: 100 / 200', '100 patients and 200 participants'))
        self.assertEqual(read("100 patients, 200 participants"), (None, 'more than one number: 100 / 200', '100 patients, 200 participants'))
    
    def test_treatment_arm_skipping(self):
        self.assertEqual(read("50 women in the placebo group"), (None, 'no number found', ''))
        self.assertEqual(read("50 women in the placebo group received treatment"), (None, 'no number found', ''))
        self.assertEqual(read("100 women in the placebo group received treatment"), (100, 'enrolled or randomised', '100 women in the placebo group received treatment'))
    
    def test_date_patterns(self):
        self.assertEqual(read("January 1990"), (None, 'no number found', ''))
        self.assertEqual(read("100 patients in January 1990"), (100, 'enrolled or randomised', '100 patients in January 1990'))
        self.assertEqual(read("100 patients from 1990"), (100, 'enrolled or randomised', '100 patients from 1990'))
    
    def test_number_in_context(self):
        self.assertEqual(read("100 patients were enrolled"), (100, 'enrolled or randomised', '100 patients were enrolled'))
        self.assertEqual(read("100 patients were randomly assigned"), (100, 'enrolled or randomised', '100 patients were randomly assigned'))
        self.assertEqual(read("100 patients were recruited"), (100, 'enrolled or randomised', '100 patients were recruited'))
    
    def test_invalid_numbers(self):
        self.assertEqual(read("two hundred and fifty"), (250, 'enrolled or randomised', 'two hundred and fifty'))
        self.assertEqual(read("two hundred and fifty patients"), (250, 'enrolled or randomised', 'two hundred and fifty patients'))

if __name__ == '__main__':
    unittest.main()
