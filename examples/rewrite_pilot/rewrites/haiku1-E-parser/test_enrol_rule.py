from enrol_rule import read
import unittest


class EnrolRuleTests(unittest.TestCase):
    def test_total_of_randomised(self):
        self.assertEqual(read("A total of 120 patients were randomised to placebo or drug.")[0], 120)

    def test_spelled_out_count(self):
        self.assertEqual(read("Forty-two patients were recruited from three clinics.")[0], 42)

    def test_arm_count_is_not_the_total(self):
        self.assertEqual(read("Sixty women were randomly assigned to the placebo group and 60 to treatment.")[0], 60)

    def test_single_n_equals(self):
        self.assertEqual(read("Participants (n=150) were randomized.")[0], 150)

    def test_below_five_is_ignored(self):
        self.assertIsNone(read("We enrolled 3 patients.")[0])

    def test_enrolled_then_count_with_noun(self):
        self.assertEqual(read("The study enrolled 500 adults; 480 completed follow-up.")[0], 500)

    def test_thousands_comma(self):
        self.assertEqual(read("Data from 1,234 patients were analysed.")[0], 1234)

    def test_took_part_counts_as_included(self):
        self.assertEqual(read("Ninety-nine participants took part in the pilot.")[0], 99)

    def test_years_are_not_counts(self):
        self.assertEqual(read("The trial recruited 98 people from Mar 2020 to Jun 2021.")[0], 98)

    def test_no_number_gives_none(self):
        number, reason, quote = read("No numbers here at all.")
        self.assertIsNone(number)
        self.assertEqual(reason, 'no number found')

    def test_large_spelled_number(self):
        self.assertEqual(read("Two hundred and fifty-three subjects were randomised.")[0], 253)

    def test_decimal_is_not_a_count(self):
        self.assertEqual(read("Background: sepsis. Methods: 12 patients were randomised 1:1.")[0], 12)


if __name__ == '__main__':
    unittest.main()
