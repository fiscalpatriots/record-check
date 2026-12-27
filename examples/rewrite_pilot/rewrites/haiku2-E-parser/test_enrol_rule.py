from enrol_rule import read
import unittest


class EnrolRuleTests(unittest.TestCase):
    def test_enrolled_with_noun_and_arms(self):
        self.assertEqual(read("We enrolled 120 adults in a randomised trial.")[0], 120)

    def test_were_randomised_with_noun(self):
        self.assertEqual(read("Overall, 96 patients were randomised to two arms.")[0], 96)

    def test_number_words_and_hyphens(self):
        self.assertEqual(read("Two hundred and forty participants were randomly assigned.")[0], 240)

    def test_total_of_included(self):
        self.assertEqual(read("A total of 210 patients were included.")[0], 210)

    def test_enrolled_a_total_of(self):
        self.assertEqual(read("We enrolled a total of 75 patients.")[0], 75)

    def test_single_n_equals(self):
        self.assertEqual(read("The trial (n = 88) reported outcomes.")[0], 88)

    def test_glued_n_equals_is_not_an_arm(self):
        self.assertEqual(read("Adults (n=412) were randomized to usual care.")[0], 412)

    def test_count_below_five_is_ignored(self):
        self.assertIsNone(read("Only 3 patients were enrolled.")[0])

    def test_two_different_counts_give_none(self):
        value, reason, _ = read("120 patients were enrolled and 98 participants were randomised.")
        self.assertIsNone(value)
        self.assertTrue(reason.startswith("more than one number"))

    def test_year_is_not_a_count(self):
        self.assertEqual(read("Enrolled in 2019, 120 patients were randomised.")[0], 120)

    def test_bare_count_with_no_noun_is_not_read(self):
        self.assertIsNone(read("15 of 40 were enrolled.")[0])

    def test_thousands_separator(self):
        self.assertEqual(read("1,200 adults were enrolled across sites.")[0], 1200)

    def test_first_of_two_counts_with_noun_is_kept(self):
        self.assertEqual(read("Eighty patients were enrolled, and 120 were excluded.")[0], 80)

    def test_empty_text_gives_none(self):
        self.assertEqual(read(""), (None, "no number found", ""))


if __name__ == "__main__":
    unittest.main()
