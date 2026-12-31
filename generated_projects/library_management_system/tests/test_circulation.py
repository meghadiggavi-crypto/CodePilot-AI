import unittest
from datetime import date, timedelta

from modules.circulation import calculate_late_fee

class TestCirculationLogic(unittest.TestCase):
    def test_calculate_late_fee_no_overdue(self):
        due_date = str(date.today() + timedelta(days=5))
        overdue_days, late_fee = calculate_late_fee(due_date, str(date.today()))
        self.assertEqual(overdue_days, 0)
        self.assertEqual(late_fee, 0)

    def test_calculate_late_fee_overdue(self):
        past_due = str(date.today() - timedelta(days=4))
        overdue_days, late_fee = calculate_late_fee(past_due, str(date.today()))
        self.assertEqual(overdue_days, 4)
        self.assertEqual(late_fee, 20)  # 4 days * 5

    def test_calculate_late_fee_invalid_date(self):
        overdue_days, late_fee = calculate_late_fee("invalid-date", str(date.today()))
        self.assertEqual(overdue_days, 0)
        self.assertEqual(late_fee, 0)

if __name__ == "__main__":
    unittest.main()
