# 본문 18, 19절: 가장 작은 unittest
# python3 02_first_unittest.py -v
import unittest


class TestMath(unittest.TestCase):
    def test_addition(self):
        self.assertEqual(2 + 3, 5)


class TestConversion(unittest.TestCase):
    def test_invalid_number(self):
        with self.assertRaises(ValueError):
            float("오류")

    def test_reason_of_failure(self):
        with self.assertRaises(ValueError) as caught:
            int("abc")
        self.assertIn("invalid literal", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
