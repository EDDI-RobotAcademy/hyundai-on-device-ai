"""signal_delivery 테스트. 실제 SIGINT를 이 테스트 프로세스의 메인 스레드에 보낸다 (처리기를 잠시 바꿨다 되돌린다)."""

import contextlib
import io
import signal
import unittest

import signal_delivery as delivery

WORK_SECONDS = 0.4


class DeliveryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.iterations = delivery.calibrate_key_derivation_iterations(WORK_SECONDS)

    def test_sleep_and_python_loop_handled_quickly(self):
        for activity in (delivery.MainThreadActivity.SLEEP, delivery.MainThreadActivity.PYTHON_LOOP):
            measurement = delivery.measure_delivery(activity, WORK_SECONDS, self.iterations)
            self.assertLess(measurement.delay_ns, 100_000_000, activity)  # 100 ms 미만

    def test_c_call_delays_handler_until_return(self):
        measurement = delivery.measure_delivery(delivery.MainThreadActivity.C_CALL, WORK_SECONDS, self.iterations)
        # 신호는 약 30% 지점에 보냈고, 처리기는 C 호출이 끝난 뒤(작업 시간 근처)에 실행된다
        self.assertGreater(measurement.delay_ns, 0.3 * WORK_SECONDS * 1e9)
        self.assertGreaterEqual(measurement.handled_after_ns, 0.8 * measurement.activity_seconds * 1e9)

    def test_handler_restored(self):
        before = signal.getsignal(signal.SIGINT)
        delivery.measure_delivery(delivery.MainThreadActivity.SLEEP, WORK_SECONDS, self.iterations)
        self.assertIs(signal.getsignal(signal.SIGINT), before)

    def test_missing_signal_is_reported(self):
        with self.assertRaises(RuntimeError):
            delivery.measure_delivery(delivery.MainThreadActivity.SLEEP, WORK_SECONDS, self.iterations,
                                      send=lambda thread_id: None)

    def test_invalid_work_seconds(self):
        for seconds in (0.1, 6.0):
            with self.assertRaises(ValueError):
                delivery.measure_delivery(delivery.MainThreadActivity.SLEEP, seconds, self.iterations)

    def test_key_derivation_is_deterministic(self):
        self.assertEqual(delivery.run_key_derivation(1000), delivery.run_key_derivation(1000))


class CommandLineTest(unittest.TestCase):
    def test_wait_times_out_without_signal(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(delivery.main(["wait", "--seconds", "1"]), 0)
        self.assertIn("오지 않았다", output.getvalue())

    def test_invalid_arguments(self):
        for arguments in (["measure", "--work-seconds", "0.1"], ["wait", "--seconds", "61"], ["measure", "--work-seconds", "x"]):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                delivery.main(arguments)


if __name__ == "__main__":
    unittest.main()
