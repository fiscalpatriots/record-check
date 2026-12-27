from enrol_rule import read
import unittest

class TestEnrolRule(unittest.TestCase):

    def test_single_enrolment(self):
        self.assertEqual(read("5 patients were enrolled"), 5, "Test 1 Failed")

    def test_randomised_trial(self):
        self.assertEqual(read("10 participants were randomised"), 10, "Test 2 Failed")

    def test_total_participants(self):
        self.assertEqual(read("Total of 25 adults participated"), 25, "Test 3 Failed")

    def test_included_individuals(self):
        self.assertEqual(read("12 women were included"), 12, "Test 4 Failed")

    def test_no_number_found(self):
        self.assertIsNone(read("This abstract does not mention a number."), "Test 5 Failed")

    def test_multiple_numbers(self):
        self.assertIsNone(read("5 patients enrolled, 10 participants randomised"), "Test 6 Failed")

    def test_single_n_equals(self):
        self.assertEqual(read("n = 7"), 7, "Test 7 Failed")

    def test_with_html_tags(self):
        self.assertEqual(read("<b>15</b> individuals were recruited"), 15, "Test 8 Failed")

    def test_with_special_characters(self):
        self.assertEqual(read("20 participants were enrolled."), 20, "Test 9 Failed")

    def test_with_long_text(self):
        long_text = "This is a long abstract with 30 patients enrolled and some other information."
        self.assertEqual(read(long_text), 30, "Test 10 Failed")

    def test_with_month_and_year(self):
        self.assertEqual(read("18 participants in January 2023"), 18, "Test 11 Failed")
    
    def test_with_arm_statement(self):
        self.assertEqual(read("10 patients in the control group"), 10, "Test 12 Failed")

    def test_with_more_complex_sentence(self):
        self.assertEqual(read("A total of 22 individuals were recruited and subsequently enrolled."), 22, "Test 13 Failed")

    def test_with_word_number(self):
         self.assertEqual(read("twenty-five patients"), 25, "Test 14 Failed")
    
    def test_with_hyphenated_number(self):
         self.assertEqual(read("fifty-one participants"), 51, "Test 15 Failed")


if __name__ == '__main__':
    unittest.main()
