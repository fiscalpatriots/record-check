from enrol_rule import read

class TestEnrolRule(unittest.TestCase):
    def test_basic_enrol(self):
        self.assertEqual(read("100 patients enrolled"), (100, 'enrolled or randomised', '100 patients enrolled'))
    
    def test_basic_randomised(self):
        self.assertEqual(read("200 patients randomised"), (200, 'enrolled or randomised', '200 patients randomised'))
    
    def test_single_n(self):
        self.assertEqual(read("n = 50"), (50, 'single n =', 'n = 50'))
    
    def test_total_or_included(self):
        self.assertEqual(read("total of 150 patients"), (150, 'total or included', 'total of 150 patients'))
    
    def test_included_patients(self):
        self.assertEqual(read("150 patients included"), (150, 'total or included', '150 patients included'))
    
    def test_only_count(self):
        self.assertEqual(read("50 patients"), (50, 'only count of people', '50 patients'))
    
    def test_multiple_numbers(self):
        self.assertEqual(read("100 patients enrolled, 200 patients randomised"), None, 'more than one number: 100 / 200', '100 patients enrolled')
    
    def test_no_number(self):
        self.assertEqual(read("This is a test sentence"), (None, 'no number found', ''))
    
    def test_hundred(self):
        self.assertEqual(read("one hundred patients enrolled"), (100, 'enrolled or randomised', 'one hundred patients enrolled'))
    
    def test_thousand(self):
        self.assertEqual(read("one thousand patients enrolled"), (1000, 'enrolled or randomised', 'one thousand patients enrolled'))
    
    def test_mixed_numbers(self):
        self.assertEqual(read("50 patients enrolled, 100 patients randomised"), None, 'more than one number: 50 / 100', '50 patients enrolled')
    
    def test_with_spaces(self):
        self.assertEqual(read("  50  patients  enrolled  "), (50, 'enrolled or randomised', '50 patients enrolled'))

if __name__ == '__main__':
    unittest.main()
