# 본문 21절의 test_rules.py 그대로다. 이 파일을 ../lab1-modules/temperature_project/test_rules.py 로 복사해서 시작한다.
#   cp lecture_tests.py ../lab1-modules/temperature_project/test_rules.py
# 이 폴더에는 rules.py가 없으므로 여기서 직접 실행하지 않는다.
import unittest
from rules import parse_temperature, classify_temperature


class TestTemperatureRules(unittest.TestCase):
    def test_normal(self):
        self.assertEqual(classify_temperature(49.9), "정상")

    def test_warning_boundary(self):
        self.assertEqual(classify_temperature(50.0), "주의")

    def test_warning_upper(self):
        self.assertEqual(classify_temperature(69.9), "주의")

    def test_danger_boundary(self):
        self.assertEqual(classify_temperature(70.0), "위험")

    def test_parse_number(self):
        self.assertEqual(parse_temperature("52"), 52.0)

    def test_invalid_text(self):
        with self.assertRaises(ValueError):
            parse_temperature("오류")

    def test_out_of_range(self):
        with self.assertRaises(ValueError):
            parse_temperature("155")


if __name__ == "__main__":
    unittest.main()
