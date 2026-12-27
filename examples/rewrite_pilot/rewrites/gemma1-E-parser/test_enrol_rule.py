from enrol_rule import read
import unittest

class TestEnrolRule(unittest.TestCase):

    def test_simple_enrollment(self):
        self.assertEqual(read("enrolled 100 patients")[0], 100)

    def test_randomized_enrollment(self):
        self.assertEqual(read("randomized 50 participants")[0], 50)

    def test_no_enrollment(self):
        self.assertIsNone(read("This is a test sentence")[0])

    def test_number_only(self):
        self.assertEqual(read("The number is 25")[0], 25)

    def test_enrollment_with_extra_text(self):
        self.assertEqual(read("enrolled 75 patients in a study")[0], 75)

    def test_randomized_with_extra_text(self):
        self.assertEqual(read("randomized 120 subjects into groups")[0], 120)

    def test_enrollment_and_randomization(self):
        self.assertEqual(read("enrolled 30 patients and randomized 70")[0], 30)

    def test_number_at_start(self):
        self.assertEqual(read("150 patients were enrolled")[0], 150)

    def test_complex_sentence(self):
        self.assertEqual(read("The study enrolled 110 patients, who were then randomized")[0], 110)

    def test_number_with_punctuation(self):
        self.assertEqual(read("enrolled 200 patients.")[0], 200)

    def test_number_with_commas(self):
        self.assertEqual(read("randomized 1,000 participants")[0], 1000)

    def test_enrollment_with_hyphen(self):
        self.assertEqual(read("enrolled 65-68 patients")[0], None)

    def test_enrollment_with_date(self):
        self.assertEqual(read("enrolled 80 patients on January 1, 2023")[0], 80)

    def test_randomization_with_more_than_one_number(self):
        self.assertIsNone(read("randomized 10 and 20 participants")[0])

    def test_enrollment_with_group(self):
        self.assertEqual(read("enrolled 100 patients in the treatment group")[0], 100)
