"""collection_cost 테스트: 찾기 결과가 맞는지, 측정이 '몇 배' 수준의 큰 차이를 보이는지 확인한다.

시간 비교는 바쁜 장비에서도 흔들리지 않도록 10배 이상 나는 경우만 확인한다.
"""

import contextlib
import io
import unittest

import collection_cost as cost


class LookupCorrectnessTest(unittest.TestCase):
    def test_scanning_and_index_find_same(self):
        detections = cost.make_detections(50)
        index = cost.index_by_id(detections)
        for detection_id in (0, 17, 49):
            self.assertIs(cost.find_by_scanning(detections, detection_id), index[detection_id])
        self.assertIsNone(cost.find_by_scanning(detections, 50))
        self.assertEqual(len(index), 50)

    def test_detections_are_lecture_shaped(self):
        detection = cost.make_detections(2)[1]
        self.assertEqual(set(detection), {"id", "label", "confidence"})
        self.assertIn(detection["label"], ("car", "person", "bike"))


class MeasurementTest(unittest.TestCase):
    def test_list_membership_grows_set_stays(self):
        small = cost.measure_membership(1_000)
        large = cost.measure_membership(100_000)
        self.assertGreater(large.list_missing_seconds, small.list_missing_seconds * 10)
        self.assertLess(large.set_missing_seconds, small.set_missing_seconds * 10)
        self.assertGreater(large.list_missing_seconds, large.set_missing_seconds * 10)
        self.assertGreater(large.lookups_to_repay_build, 1)   # set을 만드는 것은 질문 한 번보다 비싸다

    def test_dictionary_lookup_beats_scanning_to_the_end(self):
        measurement = cost.measure_lookup(50_000)
        self.assertGreater(measurement.scan_last_seconds, measurement.dictionary_seconds * 10)
        self.assertGreater(measurement.scan_last_seconds, measurement.scan_first_seconds * 10)

    def test_copy_kinds(self):
        rows = {row.expression: row for row in cost.measure_copies(100_000)}
        alias, shallow, deep = rows["b = a"], rows["b = a.copy()"], rows["b = copy.deepcopy(a)"]
        self.assertEqual((alias.same_object, alias.inner_shared), (True, True))
        self.assertEqual((shallow.same_object, shallow.inner_shared), (False, True))
        self.assertEqual((deep.same_object, deep.inner_shared), (False, False))
        self.assertGreater(shallow.seconds, alias.seconds * 10)
        self.assertGreater(deep.seconds, shallow.seconds * 10)

    def test_memory_order(self):
        sizes = cost.collection_sizes(10_000)
        self.assertLessEqual(sizes["tuple"], sizes["list"])
        self.assertGreater(sizes["set"], sizes["list"])
        self.assertGreater(sizes["dict (키 → None)"], sizes["list"])

    def test_repay_is_infinite_when_nothing_saved(self):
        row = cost.MembershipRow(1, 1e-8, 2e-8, 1e-6)
        self.assertEqual(row.lookups_to_repay_build, float("inf"))


class CommandTest(unittest.TestCase):
    def test_commands(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(cost.main(["membership", "--sizes", "100,1000"]), 0)
            self.assertEqual(cost.main(["lookup", "--count", "1000"]), 0)
            self.assertEqual(cost.main(["copy", "--count", "1000"]), 0)
            self.assertEqual(cost.main(["memory", "--count", "1000"]), 0)
        text = output.getvalue()
        for expected in ("list에서 in", "딕셔너리 index[번호]", "b[0] is a[0]", "항목당"):
            self.assertIn(expected, text)

    def test_input_limits(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(cost.main(["membership", "--sizes", "0"]), 2)
            self.assertEqual(cost.main(["membership", "--sizes", "abc"]), 2)
            self.assertEqual(cost.main(["membership", "--sizes", "1,2,3,4,5,6"]), 2)
            self.assertEqual(cost.main(["lookup", "--count", str(cost.MAX_ITEMS + 1)]), 2)
            self.assertEqual(cost.main(["memory", "--count", "-5"]), 2)

    def test_large_deepcopy_is_scaled_and_said(self):
        text = cost.format_copies(cost.MAX_DEEPCOPY_ITEMS * 2, [])
        self.assertIn("추정값", text)


if __name__ == "__main__":
    unittest.main()
