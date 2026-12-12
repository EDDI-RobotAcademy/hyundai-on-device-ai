"""priority_share 테스트. 실제 실행은 우선순위를 낮추지 않는 경우(nice 0)만 확인한다 (결과가 OS마다 다르다)."""

import contextlib
import io
import unittest

import priority_share as share
from cpu_placement import choose_single_cpu


class PredictionTest(unittest.TestCase):
    def test_equal_nice_equal_share(self):
        self.assertEqual(share.predict_linux_shares([0, 0]), [0.5, 0.5])

    def test_weights_from_kernel_table(self):
        first, second = share.predict_linux_shares([0, 5])
        self.assertAlmostEqual(first, 1024 / (1024 + 335))
        self.assertAlmostEqual(first + second, 1.0)

    def test_each_nice_step_is_about_1_25(self):
        for nice in range(share.MAX_NICE):
            ratio = share.NICE_TO_WEIGHT[nice] / share.NICE_TO_WEIGHT[nice + 1]
            self.assertTrue(1.15 < ratio < 1.35, (nice, ratio))

    def test_reject_out_of_range(self):
        for values in ([-1, 0], [0, 20]):
            with self.assertRaises(ValueError):
                share.predict_linux_shares(values)


class SpinTest(unittest.TestCase):
    def test_stops_on_signal(self):
        answers = iter([False, False, True])
        self.assertEqual(share.spin_until_stopped(lambda: next(answers)), 2)

    def test_already_stopped(self):
        self.assertEqual(share.spin_until_stopped(lambda: True), 0)


class ExperimentTest(unittest.TestCase):
    @unittest.skipIf(choose_single_cpu() is None, "CPU 고정 미지원")
    def test_equal_priority_both_progress(self):
        observations = share.run_share_experiment([0, 0], 1.0, single_core=True)
        self.assertEqual(len(observations), 2)
        total = sum(observation.iterations for observation in observations)
        for observation in observations:
            self.assertGreater(observation.iterations / total, 0.25)  # 둘 다 의미 있는 몫을 받는다

    def test_invalid_process_count(self):
        with self.assertRaises(ValueError):
            share.run_share_experiment([0], 1.0, single_core=False)

    def test_lower_priority_rejects_raise(self):
        with self.assertRaises(ValueError):
            share.lower_current_process_priority(-5)  # 우선순위를 높이는 요청은 실행 전에 거부


class CommandLineTest(unittest.TestCase):
    def test_predict(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(share.main(["predict", "--nice", "0,5,10"]), 0)
        self.assertIn("69.7%", output.getvalue())

    def test_reject_negative_or_too_many(self):
        for text in ("-1,0", "0,20", ",".join(["0"] * 9), "a,b"):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                share.main(["share", "--nice", text])


if __name__ == "__main__":
    unittest.main()
