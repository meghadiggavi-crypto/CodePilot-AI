import unittest
from datetime import date, timedelta
from modules.circulation import calculate_late_fee

class TestCirculationLogic(unittest.TestCase):
    def test_calculate_late_fee_on_time(self):
        due = str(date.today() + timedelta(days=5))
        days, fee = calculate_late_fee(due, str(date.today()))
        self.assertEqual(days, 0)
        self.assertEqual(fee, 0)

    def test_calculate_late_fee_overdue(self):
        past_due = str(date.today() - timedelta(days=4))
        days, fee = calculate_late_fee(past_due, str(date.today()))
        self.assertEqual(days, 4)
        self.assertEqual(fee, 20)

    def test_calculate_late_fee_invalid_date(self):
        days, fee = calculate_late_fee("not-a-date")
        self.assertEqual(days, 0)
        self.assertEqual(fee, 0)

if __name__ == "__main__":
    unittest.main()