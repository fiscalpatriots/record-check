from enrol_rule import read
import unittest

class TestEnrolRule(unittest.TestCase):

    def test_single_number(self):
        self.assertEqual(read("10 patients were enrolled"), (10, 'enrolled or randomised', '10 patients were enrolled'))
        self.assertEqual(read("The study included 25 participants"), (25, 'total or included', 'The study included 25 participants'))
        self.assertEqual(read("n = 50"), (50, 'single n =', 'n = 50'))

    def test_multiple_numbers(self):
        self.assertEqual(read("10 patients were enrolled and 20 participants were recruited"), None)
        self.assertEqual(read("5 patients and 10 participants"), None)

    def test_no_number(self):
        self.assertEqual(read("This is a trial abstract"), (None, 'no number found', 'This is a trial abstract'))

    def test_complex_sentence(self):
        self.assertEqual(read("A total of 150 adults with diabetes were randomised to treatment A"), (150, 'total or included', 'A total of 150 adults with diabetes were randomised to treatment A'))
        self.assertEqual(read("500 patients in the randomised controlled trial"), (500, 'enrolled or randomised', '500 patients in the randomised controlled trial'))

    def test_edge_cases(self):
        self.assertEqual(read("5 volunteers were recruited"), (5, 'enrolled or randomised', '5 volunteers were recruited'))
        self.assertEqual(read("1000 neonates were screened"), (1000, 'enrolled or randomised', '1000 neonates were screened'))

    def test_html_cleanup(self):
        self.assertEqual(read("10 &lt; patients were enrolled"), (10, 'enrolled or randomised', '10 &lt; patients were enrolled'))

    def test_arm_exclusion(self):
        self.assertEqual(read("50 patients in the placebo group"), (None, 'more than one number: None', '50 patients in the placebo group'))

    def test_short_sentences(self):
        self.assertEqual(read("12 individuals"), (12, 'enrolled or randomised', '12 individuals'))
        self.assertEqual(read("The trial included 75 participants"), (75, 'total or included', 'The trial included 75 participants'))

    def test_randomisation_keywords(self):
         self.assertEqual(read("50 patients were randomly allocated"), (50, 'enrolled or randomised', '50 patients were randomly allocated'))
         self.assertEqual(read("100 participants underwent randomisation"), (100, 'enrolled or randomised', '100 participants underwent randomisation'))

    def test_combined_cases(self):
        self.assertEqual(read("50 adults were enrolled in the study, and 200 individuals participated"), None)

    def test_special_characters(self):
        self.assertEqual(read("n = 123."), (123, 'single n =', 'n = 123.'))

    def test_zero_value(self):
        self.assertEqual(read("0 patients were enrolled"), (None, 'no number found', '0 patients were enrolled'))

    def test_number_at_start(self):
        self.assertEqual(read("100 patients were enrolled in this study"), (100, 'enrolled or randomised', '100 patients were enrolled in this study'))
