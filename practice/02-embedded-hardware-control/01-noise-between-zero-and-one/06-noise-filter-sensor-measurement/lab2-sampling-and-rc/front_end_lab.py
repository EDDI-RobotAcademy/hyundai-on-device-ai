"""Lab 2: 숫자로 바꾸기 전 — 샘플링, 에일리어싱, ADC 앞 RC 저역통과 (본문 05, 07, 08, 18절).

명령:
  alias --signal-hertz f [f ...] --sample-hertz fs
        fs로 샘플링하면 f Hz가 몇 Hz처럼 보이는가 (본문 07절: 8Hz를 10Hz로 → 2Hz)
  rc --ohms R --farads C [--hertz f [f ...]]
        RC 저역통과의 τ, 차단 주파수, 주파수별 통과 비율 (본문 08절: 3.3kΩ, 10µF → 4.82Hz)
  explore [--interference-hertz f] [--sample-hertz fs] [--resistance-kiloohms R] [--capacitance-microfarads C]
          [--snapshot 파일.png]
        슬라이더로 간섭 주파수·샘플링 속도·R·C를 바꾸며 ADC 앞 RC가 무엇을 막는지 본다
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

RC는 이상적 1차 모델(3차시 rc_model, 센서 출력 임피던스·ADC 입력·부품 공차 무시)이다.
간섭 크기와 주파수(예: 60.1Hz)는 설명용 가정이다. 장비에 접근하지 않는다.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Mapping, Sequence

import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patches import FancyBboxPatch

HERE = Path(__file__).resolve().parent
LESSON = HERE.parent
MODULE = LESSON.parent
sys.path.insert(0, str(LESSON / "lab1-spread-and-bias"))
sys.path.insert(1, str(MODULE / "05-pwm-duty-signal-analysis" / "lab1-period-and-duty"))
sys.path.insert(2, str(MODULE / "03-rc-time-constant-filtering" / "lab1-time-constant"))
sys.path.insert(3, str(MODULE / "01-voltage-current-resistance" / "lab1-ohms-law"))
from explorer_tool import ControlSpecification, ExplorerUnavailable, add_explore_command, run_explore_command  # noqa: E402
from figure_tool import FigureEntry, add_figure_commands, number_text, run_figure_command  # noqa: E402
from rc_model import cutoff_hertz, lowpass_ratio, require_positive, simulate_lowpass  # noqa: E402
from sensor_model import require_non_negative  # noqa: E402

DEFAULT_OUTPUT = HERE / "figures"
MILLI_PER_BASE = 1000.0
KILO = 1000.0
MICRO = 1e-6
LECTURE_OHMS = 3300.0
LECTURE_FARADS = 10e-6
SENSOR_VOLTS = 1.5                  # 느리게 변하는 센서 전압의 중심 (설명용)
SLOW_SIGNAL_VOLTS = 0.4             # 진짜 느린 변화의 크기
SLOW_SIGNAL_HERTZ = 0.1
INTERFERENCE_VOLTS = 0.3            # 전원 간섭 크기 (설명용 가정)
INTERFERENCE_PHASE_RADIANS = 0.7
POINTS_PER_INTERFERENCE_PERIOD = 40
MAXIMUM_PREROLL_SECONDS = 5.0       # RC가 자리 잡을 시간 (최대 5τ)
EXPLORE_SECONDS = 10.0
BOX_HALF_WIDTH = 0.062
EXPLORE_CONTROLS = (
    ControlSpecification("interference-hertz", "Interference (Hz)", 1.0, 100.0, 60.1, 0.1),
    ControlSpecification("sample-hertz", "ADC sampling (Hz)", 5.0, 200.0, 20.0, 1.0),
    ControlSpecification("resistance-kiloohms", "R (kΩ)", 0.1, 20.0, 3.3, 0.1),
    ControlSpecification("capacitance-microfarads", "C (µF)", 0.1, 47.0, 10.0, 0.1),
)


def sample_interval_seconds(sample_hertz: float) -> float:
    require_positive(sample_hertz=sample_hertz)
    return 1 / sample_hertz


def alias_frequency_hertz(signal_hertz: float, sample_hertz: float) -> float:
    """샘플만 보면 보이는 주파수: f를 fs로 나눈 나머지 r을 0 ~ fs/2로 접는다 (min(r, fs - r))."""
    require_positive(sample_hertz=sample_hertz)
    require_non_negative(signal_hertz=signal_hertz)
    remainder = math.fmod(signal_hertz, sample_hertz)
    return min(remainder, sample_hertz - remainder)


def gain_decibels(ratio: float) -> float:
    return 20 * math.log10(ratio)


def alias_report(signal_hertz_list: Sequence[float], sample_hertz: float) -> list[str]:
    nyquist = sample_hertz / 2
    lines = [f"샘플링 {number_text(sample_hertz)} Hz: 샘플 간격 {number_text(sample_interval_seconds(sample_hertz) * MILLI_PER_BASE)} ms, "
             f"나이퀴스트 {number_text(nyquist)} Hz"]
    for signal_hertz in signal_hertz_list:
        alias = alias_frequency_hertz(signal_hertz, sample_hertz)
        if signal_hertz < nyquist:
            lines.append(f"{number_text(signal_hertz)} Hz → {number_text(alias)} Hz 그대로 보인다")
        elif math.isclose(alias, 0.0, abs_tol=1e-12):
            lines.append(f"{number_text(signal_hertz)} Hz → 0 Hz: 매번 같은 위상에서 찍혀 일정한 값(오프셋)처럼 보인다. 크기는 위상에 따라 다르다")
        elif math.isclose(alias, nyquist):
            lines.append(f"{number_text(signal_hertz)} Hz → {number_text(alias)} Hz(나이퀴스트 끝): 위상에 따라 크게 보이거나 아예 사라진다")
        else:
            lines.append(f"{number_text(signal_hertz)} Hz → {number_text(alias)} Hz처럼 보인다 (에일리어싱)")
    return lines + ["샘플로 들어온 뒤에는 진짜 느린 변화와 접혀 들어온 간섭을 숫자만으로 구별하기 어렵다 → ADC 앞에서 막는다 (본문 07절)"]


def rc_report(ohms: float, farads: float, hertz_list: Sequence[float] | None = None) -> list[str]:
    cutoff = cutoff_hertz(ohms, farads)
    frequencies = list(hertz_list) if hertz_list else [1.0, cutoff, 10.0, 60.0]
    lines = [f"τ = R × C = {number_text(ohms)} Ω × {number_text(farads * 1e6)} µF = {number_text(ohms * farads * MILLI_PER_BASE)} ms",
             f"차단 주파수 fc = 1 / (2πRC) = {cutoff:.3g} Hz"]
    for frequency in frequencies:
        require_positive(hertz=frequency)
        ratio = float(lowpass_ratio(frequency, cutoff))
        lines.append(f"{frequency:.4g} Hz: 진폭 {ratio:.3f}배 ({gain_decibels(ratio):+.1f} dB)")
    return lines + ["fc에서 0.707배(-3dB). fc를 넘는다고 바로 0이 되지 않고 점점 더 줄어든다",
                    "센서 출력 임피던스·ADC 입력 회로·부품 공차·누설로 실제는 달라진다. 큰 R은 ADC 샘플링 커패시터 충전을 방해할 수 있다 (본문 08절)"]


# --- 시뮬레이션 ---
def sensor_and_interference(elapsed: np.ndarray, interference_hertz: float) -> tuple[np.ndarray, np.ndarray]:
    """(진짜 느린 센서 전압, 간섭이 섞인 ADC 입력)."""
    slow = SENSOR_VOLTS + SLOW_SIGNAL_VOLTS * np.sin(2 * np.pi * SLOW_SIGNAL_HERTZ * elapsed)
    hum = INTERFERENCE_VOLTS * np.sin(2 * np.pi * interference_hertz * elapsed + INTERFERENCE_PHASE_RADIANS)
    return slow, slow + hum


def front_end_capture(interference_hertz: float, sample_hertz: float, ohms: float, farads: float,
                      seconds: float) -> dict[str, np.ndarray]:
    """ADC 입력을 RC 없이/있이 sample_hertz로 샘플링한다. RC는 시작 전에 자리 잡을 시간을 준다."""
    require_positive(interference_hertz=interference_hertz, sample_hertz=sample_hertz, seconds=seconds)
    tau = ohms * farads
    require_positive(tau=tau)
    step = 1 / (POINTS_PER_INTERFERENCE_PERIOD * max(interference_hertz, SLOW_SIGNAL_HERTZ))
    preroll = min(5 * tau, MAXIMUM_PREROLL_SECONDS)
    elapsed = np.arange(-preroll, seconds, step)
    _, analog = sensor_and_interference(elapsed, interference_hertz)
    filtered = simulate_lowpass(analog, step, tau)
    shown = elapsed >= 0
    sample_times = np.arange(0, seconds, 1 / sample_hertz)
    slow_at_samples, _ = sensor_and_interference(sample_times, interference_hertz)
    return {"time": elapsed[shown], "analog": analog[shown], "filtered": filtered[shown], "sample_time": sample_times,
            "slow_at_samples": slow_at_samples,
            "sampled_raw": np.interp(sample_times, elapsed, analog),
            "sampled_filtered": np.interp(sample_times, elapsed, filtered)}


def moving_average_samples(values: np.ndarray, window: int) -> np.ndarray:
    """최근 window개의 평균 (앞부분은 있는 만큼). Lab 3의 이동평균과 같은 정의."""
    totals = np.cumsum(np.concatenate(([0.0], values)))
    ends = np.arange(1, len(values) + 1)
    starts = np.maximum(0, ends - window)
    return (totals[ends] - totals[starts]) / (ends - starts)


# --- 그림 ---
def draw_alias_eight_at_ten(figure: Figure) -> list[str]:
    axes = figure.subplots()
    fine = np.linspace(0, 1, 2000)
    samples = np.arange(0, 1.0001, 0.1)
    axes.plot(fine, np.cos(2 * np.pi * 8 * fine), color="tab:blue", linewidth=1, label="8 Hz signal")
    axes.plot(fine, np.cos(2 * np.pi * 2 * fine), color="tab:orange", linewidth=2, label="2 Hz signal")
    axes.plot(samples, np.cos(2 * np.pi * 8 * samples), "o", color="tab:red", markersize=9, label="samples at 10 Hz (both!)")
    axes.set_xlabel("Time (s)")
    axes.set_ylabel("Amplitude")
    axes.set_title("Sampled at 10 Hz, an 8 Hz wave gives exactly the same numbers as a 2 Hz wave")
    axes.legend(fontsize=8, loc="lower left")
    axes.grid(alpha=0.3)
    difference = float(np.max(np.abs(np.cos(2 * np.pi * 8 * samples) - np.cos(2 * np.pi * 2 * samples))))
    sine_difference = float(np.max(np.abs(np.sin(2 * np.pi * 8 * samples) + np.sin(2 * np.pi * 2 * samples))))
    return [f"10Hz로 찍은 cos 8Hz와 cos 2Hz 샘플의 최대 차이 {difference:.1e} (같은 숫자)",
            f"sin이면 8Hz 샘플 = -(2Hz 샘플), 최대 차이 {sine_difference:.1e}: 위상에 따라 모습이 조금 다르다 ('일부 상황에서', 본문 07절)",
            f"계산: alias_frequency_hertz(8, 10) = {number_text(alias_frequency_hertz(8, 10))} Hz"]


def draw_rc_frequency_response(figure: Figure) -> list[str]:
    axes = figure.subplots()
    cutoff = cutoff_hertz(LECTURE_OHMS, LECTURE_FARADS)
    frequencies = np.logspace(-1, 3, 400)
    axes.plot(frequencies, lowpass_ratio(frequencies, cutoff), color="tab:blue", linewidth=2)
    axes.axvline(cutoff, color="tab:red", linestyle="--", label=f"fc = {cutoff:.2f} Hz")
    axes.axhline(1 / math.sqrt(2), color="gray", linestyle=":", label="0.707 (-3 dB)")
    facts = [f"3.3kΩ, 10µF: τ = 33 ms, fc = {cutoff:.2f} Hz"]
    for frequency in (1.0, cutoff, 20.0, 60.0, 200.0):
        ratio = float(lowpass_ratio(frequency, cutoff))
        axes.plot(frequency, ratio, "o", color="tab:orange")
        axes.annotate(f"{frequency:.3g} Hz: {ratio:.3f}", (frequency, ratio), textcoords="offset points", xytext=(6, 4), fontsize=8)
        facts.append(f"{frequency:.3g} Hz → {ratio:.3f}배 ({gain_decibels(ratio):+.1f} dB)")
    axes.set_xscale("log")
    axes.set_xlabel("Frequency (Hz, log scale)")
    axes.set_ylabel("Output / input amplitude")
    axes.set_title("Ideal first-order RC low-pass (R = 3.3 kΩ, C = 10 µF)")
    axes.legend(fontsize=8)
    axes.grid(alpha=0.3, which="both")
    return facts + ["fc를 넘어도 0이 아니다. 주파수가 10배 오르면 약 10배(-20dB)씩 더 줄어든다 (본문 08절)"]


def draw_rc_before_adc(figure: Figure) -> list[str]:
    without, with_rc = figure.subplots(1, 2, sharey=True)
    capture = front_end_capture(60.1, 20.0, LECTURE_OHMS, LECTURE_FARADS, 20.0)
    raw_error = capture["sampled_raw"] - capture["slow_at_samples"]
    averaged_error = moving_average_samples(capture["sampled_raw"], 7) - moving_average_samples(capture["slow_at_samples"], 7)
    filtered_error = capture["sampled_filtered"] - capture["slow_at_samples"]
    for axes, samples, title in ((without, capture["sampled_raw"], "No RC: 60.1 Hz hum sampled at 20 Hz"),
                                 (with_rc, capture["sampled_filtered"], "RC (fc 4.82 Hz) before the ADC")):
        axes.plot(capture["sample_time"], capture["slow_at_samples"], color="black", linestyle="--", linewidth=1.2,
                  label="true slow sensor voltage")
        axes.plot(capture["sample_time"], samples, ".-", color="tab:blue", markersize=3, linewidth=0.7, label="ADC samples")
        axes.set_title(title, fontsize=10)
        axes.set_xlabel("Time (s)")
        axes.grid(alpha=0.3)
    without.plot(capture["sample_time"], moving_average_samples(capture["sampled_raw"], 7), color="tab:green", linewidth=1.5,
                 label="moving average of 7 samples")
    without.set_ylabel("Voltage (V)")
    without.legend(fontsize=7, loc="lower left")
    with_rc.legend(fontsize=7, loc="lower left")
    return [f"60.1Hz 간섭(0.3V, 가정)을 20Hz로 찍으면 {number_text(alias_frequency_hertz(60.1, 20))} Hz의 느린 물결로 보인다",
            f"샘플과 진짜 전압의 차이(최고-최저): RC 없음 {float(np.ptp(raw_error)):.3f} V, "
            f"RC 없음 + 이동평균 7개 {float(np.ptp(averaged_error)):.3f} V, ADC 앞 RC {float(np.ptp(filtered_error)):.3f} V",
            "숫자가 된 뒤의 이동평균은 0.1Hz로 접힌 간섭을 진짜 느린 변화와 구별하지 못한다 (본문 05, 07절)",
            "RC 쪽 차이에는 느린 신호의 작은 지연도 섞여 있다. 이상적 1차 모델이며 측정값이 아니다"]


def add_box(axes: Axes, center_x: float, center_y: float, text: str, color: str) -> None:
    axes.add_patch(FancyBboxPatch((center_x - BOX_HALF_WIDTH, center_y - 0.07), 2 * BOX_HALF_WIDTH, 0.14, boxstyle="round,pad=0.01",
                                  facecolor=color, edgecolor="black", linewidth=1))
    axes.text(center_x, center_y, text, ha="center", va="center", fontsize=8)


def draw_two_sensor_paths(figure: Figure) -> list[str]:
    axes = figure.subplots()
    axes.set_xlim(0, 1)
    axes.set_ylim(0, 1)
    axes.set_axis_off()
    analog = ("Analog sensor\n(voltage out)", "RC low-pass\n(analog filter)", "ESP32 ADC\n(range, attenuation)",
              "code → volts\n(calibration)", "digital filter\n(MA, median, EMA)", "decision")
    digital = ("IMU inside:\nsensing + ADC", "I²C bus\n(SDA, SCL)", "read registers\n0x3B…", "raw → g\n(÷ 16384)",
               "digital filter", "decision")
    xs = np.linspace(0.09, 0.91, len(analog))
    for row_y, labels, color in ((0.72, analog, "#dbe9f6"), (0.28, digital, "#e8f3e0")):
        for index, (x_position, label) in enumerate(zip(xs, labels)):
            add_box(axes, x_position, row_y, label, color)
            if index:
                axes.annotate("", (x_position - BOX_HALF_WIDTH - 0.004, row_y), (xs[index - 1] + BOX_HALF_WIDTH + 0.004, row_y),
                              arrowprops={"arrowstyle": "->"})
    axes.text(0.01, 0.92, "Analog path: filter the VOLTAGE before it becomes numbers", fontsize=10, weight="bold")
    axes.text(0.01, 0.48, "Digital IMU (e.g. MPU-6050): numbers already made inside the sensor", fontsize=10, weight="bold")
    axes.text(xs[1], 0.10, "Do NOT put an RC filter on SDA/SCL:\nit slows the bus edges, it does not filter the measurement",
              ha="center", fontsize=8, color="tab:red")
    return ["아날로그 센서: 전압 → (RC) → ADC → 코드값·전압 환산 → 디지털 필터 (본문 18절)",
            "디지털 IMU: 센서 안에서 측정·디지털화 → I²C로 읽기 → 단위 변환 → 디지털 필터. I²C 선의 RC는 측정값 필터가 아니다 (본문 05절)",
            "ESP32 ADC 입력 범위·감쇠·보정은 칩·보드·펌웨어마다 확인한다. GPIO·ADC에 5V를 그냥 연결하지 않는다 (본문 18절)"]


FIGURES: dict[str, FigureEntry] = {
    "alias-8hz-at-10hz": FigureEntry("07", "10Hz로 찍으면 8Hz와 2Hz를 구별할 수 있는가?", draw_alias_eight_at_ten, (10, 4.2),
                                     "ideal sine waves"),
    "rc-frequency-response": FigureEntry("08", "3.3kΩ·10µF RC는 주파수마다 얼마나 통과시키는가?", draw_rc_frequency_response,
                                         (10, 4.5), "ideal first-order RC model, not measured"),
    "rc-before-adc": FigureEntry("05, 07", "숫자가 된 뒤의 필터로 접혀 들어온 간섭을 지울 수 있는가?", draw_rc_before_adc, (12, 4.5),
                                 "synthetic signal, assumed 60.1 Hz hum, ideal RC"),
    "two-sensor-paths": FigureEntry("05, 18", "아날로그 센서와 I²C IMU에서 필터는 어디에 붙는가?", draw_two_sensor_paths, (13, 4.5),
                                    "concept diagram, not a wiring diagram"),
}


# --- explore ---
def redraw_explorer(plot_axes: list[Axes], values: Mapping[str, float]) -> list[str]:
    interference = values["interference-hertz"]
    sample_hertz = values["sample-hertz"]
    ohms = values["resistance-kiloohms"] * KILO
    farads = values["capacitance-microfarads"] * MICRO
    capture = front_end_capture(interference, sample_hertz, ohms, farads, EXPLORE_SECONDS)
    cutoff = cutoff_hertz(ohms, farads)
    timeline, response = plot_axes
    timeline.plot(capture["time"], capture["analog"], color="lightgray", linewidth=0.4, label="ADC input without RC")
    timeline.plot(capture["sample_time"], capture["slow_at_samples"], color="black", linestyle="--", linewidth=1.2,
                  label="true slow voltage")
    timeline.plot(capture["sample_time"], capture["sampled_raw"], ".-", color="tab:red", markersize=3, linewidth=0.6,
                  label="samples, no RC")
    timeline.plot(capture["sample_time"], capture["sampled_filtered"], ".-", color="tab:blue", markersize=3, linewidth=0.8,
                  label="samples after RC")
    timeline.set_ylim(0.6, 2.4)
    timeline.set_xlabel("Time (s)")
    timeline.set_ylabel("Voltage (V)")
    timeline.legend(fontsize=7, loc="upper right", ncol=4)
    timeline.grid(alpha=0.3)
    frequencies = np.logspace(-2, 3, 300)
    nyquist = sample_hertz / 2
    response.plot(frequencies, lowpass_ratio(frequencies, cutoff), color="tab:blue", linewidth=2)
    response.axvspan(nyquist, frequencies[-1], color="tab:red", alpha=0.08, label="above Nyquist: folds back")
    response.axvline(cutoff, color="tab:blue", linestyle="--", label=f"fc {cutoff:.3g} Hz")
    response.axvline(interference, color="tab:red", label=f"interference {interference:.1f} Hz")
    response.axvline(SLOW_SIGNAL_HERTZ, color="black", linestyle=":", label="true signal 0.1 Hz")
    response.set_xscale("log")
    response.set_ylim(0, 1.05)
    response.set_xlabel("Frequency (Hz, log)")
    response.set_ylabel("RC gain")
    response.legend(fontsize=7, loc="lower left")
    response.grid(alpha=0.3, which="both")
    interference_gain = float(lowpass_ratio(interference, cutoff))
    signal_gain = float(lowpass_ratio(SLOW_SIGNAL_HERTZ, cutoff))
    raw_error = float(np.ptp(capture["sampled_raw"] - capture["slow_at_samples"]))
    filtered_error = float(np.ptp(capture["sampled_filtered"] - capture["slow_at_samples"]))
    return [f"tau        {ohms * farads * MILLI_PER_BASE:.3g} ms", f"fc         {cutoff:.3g} Hz", "",
            f"Hum        {interference:.1f} Hz", f"RC gain    {interference_gain:.3f}", f"Nyquist    {nyquist:.1f} Hz",
            f"Seen as    {alias_frequency_hertz(interference, sample_hertz):.2f} Hz", "",
            "Sample error p-p", f"  no RC    {raw_error:.3f} V", f"  RC       {filtered_error:.3f} V",
            f"Signal 0.1 Hz gain {signal_gain:.3f}", "", "Too small fc also bends", "the true signal."]


EXPLORE_TITLE = "ADC front-end explorer: hum, sampling rate and an RC filter before the ADC (ideal RC, assumed hum)"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="샘플링·에일리어싱·ADC 앞 RC: 계산, 그림, 슬라이더 창")
    commands = parser.add_subparsers(dest="command_name", required=True)
    alias = commands.add_parser("alias", help="샘플링하면 몇 Hz처럼 보이는가 (본문 07절)")
    alias.add_argument("--signal-hertz", type=float, nargs="+", required=True)
    alias.add_argument("--sample-hertz", type=float, required=True)
    rc = commands.add_parser("rc", help="RC 저역통과 차단 주파수와 통과 비율 (본문 08절)")
    rc.add_argument("--ohms", type=float, required=True)
    rc.add_argument("--farads", type=float, required=True)
    rc.add_argument("--hertz", type=float, nargs="+")
    add_explore_command(commands, EXPLORE_CONTROLS)
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "alias":
            print("\n".join(alias_report(options.signal_hertz, options.sample_hertz)))
        elif options.command_name == "rc":
            print("\n".join(rc_report(options.ohms, options.farads, options.hertz)))
        elif options.command_name == "explore":
            print(run_explore_command(options, EXPLORE_TITLE, 2, EXPLORE_CONTROLS, redraw_explorer))
        else:
            print(run_figure_command(options, FIGURES))
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    except ExplorerUnavailable as error:
        print(f"실행 환경: {error}", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
