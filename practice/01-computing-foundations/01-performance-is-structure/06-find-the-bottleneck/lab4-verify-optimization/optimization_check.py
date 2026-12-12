"""Lab 4: 최적화했다는 사실을 증명한다 (본문 07, 15, 16, 17, 18절).

명령:
  lecture : 본문 07절(10% 개선의 차이), 15절(암달의 법칙 2.5배), 18절(전처리 310→110 ms) 계산을 다시 한다
  predict : 구간별 시간과 개선 배수로 전체 시간을 예측한다 (순차 처리 가정)
  verify  : 개선 전·후 측정 기록(5차시 형식 JSON) 두 개로 개선을 판정한다

verify 판정 순서:
  1. 같은 일을 같은 조건에서 쟀는가: 작업·입력·정밀도·실행 장치·측정 범위, 환경(보드·CPU·OS·Python·전력 모드·냉각)
  2. 결과가 같은가: 결과 해시가 다르면 성능을 비교하지 않는다. 빨라진 것이 아니라 다른 계산이다 (본문 17절)
  3. 분포가 갈라졌는가 (실습용 판정 규칙. 통계 검정이 아니다):
       개선 확인 = 개선 후 p95 < 개선 전 p50,  악화 = 개선 후 p50 > 개선 전 p95,  그 밖 = 판단 보류
"""

from __future__ import annotations

import argparse
import math
import sys
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Callable, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "05-measure-not-spec" / "lab1-measure-distribution"))
import measurement  # noqa: E402  (5차시 Lab 1의 측정 기록 모듈)
from measurement import LatencySummary, MeasurementRecord  # noqa: E402

MIN_RELIABLE_SAMPLES = 20
MAX_STAGES = 20
WORKLOAD_FIELDS_THAT_MUST_MATCH = (("name", "작업"), ("input_description", "입력"), ("precision", "정밀도"),
                                   ("execution_unit", "실행 장치"), ("measurement_scope", "측정 범위"))
ENVIRONMENT_FIELDS_THAT_MUST_MATCH = (("device_model", "보드"), ("cpu_model", "CPU"), ("logical_cpus", "논리 CPU 수"),
                                      ("os", "OS"), ("python", "Python"), ("jetson_release", "Jetson Linux"),
                                      ("cpu0_governor", "governor"), ("power_mode", "전력 모드"), ("cooling", "냉각"))
LECTURE_SECTION_07_STAGES = {"input_decode": 90.0, "preprocess": 150.0, "inference": 400.0, "postprocess_transmit": 160.0}
LECTURE_SECTION_18_STAGES = {"camera": 60.0, "preprocess": 310.0, "inference": 90.0, "alarm": 40.0}


class ImprovementVerdict(Enum):
    CONFIRMED = "개선 확인: 개선 후 p95가 개선 전 p50보다 작다"
    REGRESSED = "악화: 개선 후 p50이 개선 전 p95보다 크다"
    UNCLEAR = "판단 보류: 두 분포가 겹친다. 반복을 늘리거나, 변화가 잡음 수준인지 확인한다"
    NOT_COMPARABLE = "비교하지 않음: 같은 일을 같은 조건에서 잰 기록이 아니다"


@dataclass(frozen=True)
class OptimizationJudgement:
    verdict: ImprovementVerdict
    blocking_problems: tuple[str, ...]
    cautions: tuple[str, ...]
    baseline_summary: LatencySummary
    candidate_summary: LatencySummary

    @property
    def p50_speedup(self) -> float:
        return self.baseline_summary.p50_ms / self.candidate_summary.p50_ms if self.candidate_summary.p50_ms else math.inf

    @property
    def p95_speedup(self) -> float:
        return self.baseline_summary.p95_ms / self.candidate_summary.p95_ms if self.candidate_summary.p95_ms else math.inf


def _workload_text(record: MeasurementRecord, field_name: str) -> str:
    field_value = getattr(record.workload, field_name)
    return field_value.value if isinstance(field_value, Enum) else str(field_value)


def find_blocking_problems(baseline: MeasurementRecord, candidate: MeasurementRecord) -> list[str]:
    problems = []
    for field_name, label in WORKLOAD_FIELDS_THAT_MUST_MATCH:
        if _workload_text(baseline, field_name) != _workload_text(candidate, field_name):
            problems.append(f"{label} 불일치 ({_workload_text(baseline, field_name)} vs {_workload_text(candidate, field_name)})")
    for key, label in ENVIRONMENT_FIELDS_THAT_MUST_MATCH:
        baseline_text = baseline.environment.get(key, measurement.NOT_REPORTED)
        candidate_text = candidate.environment.get(key, measurement.NOT_REPORTED)
        if baseline_text != candidate_text:
            problems.append(f"측정 환경 불일치: {label} ({baseline_text} vs {candidate_text})")
    if baseline.workload.results_digest != candidate.workload.results_digest:
        problems.append("결과 해시 불일치: 결과가 바뀌었다. 빨라진 것이 아니라 다른 계산일 수 있다 (정확성부터 확인)")
    return problems


def collect_cautions(baseline: MeasurementRecord, candidate: MeasurementRecord) -> list[str]:
    cautions = []
    if baseline.workload.version == candidate.workload.version:
        cautions.append(f"코드 버전이 같다 ({baseline.workload.version}): 변경 효과가 아니라 측정 잡음을 보는 비교다")
    if baseline.warm_up_count != candidate.warm_up_count:
        cautions.append(f"warm-up 횟수가 다르다 ({baseline.warm_up_count} vs {candidate.warm_up_count})")
    for label, record in (("개선 전", baseline), ("개선 후", candidate)):
        if len(record.samples_ms) < MIN_RELIABLE_SAMPLES:
            cautions.append(f"{label} 측정값이 {len(record.samples_ms)}개뿐이다 ({MIN_RELIABLE_SAMPLES}개 이상 권장)")
    return cautions


def classify_distributions(baseline_summary: LatencySummary, candidate_summary: LatencySummary) -> ImprovementVerdict:
    if candidate_summary.p95_ms < baseline_summary.p50_ms:
        return ImprovementVerdict.CONFIRMED
    if candidate_summary.p50_ms > baseline_summary.p95_ms:
        return ImprovementVerdict.REGRESSED
    return ImprovementVerdict.UNCLEAR


def judge_optimization(baseline: MeasurementRecord, candidate: MeasurementRecord) -> OptimizationJudgement:
    baseline_summary = measurement.summarize_latencies(baseline.samples_ms)
    candidate_summary = measurement.summarize_latencies(candidate.samples_ms)
    problems = tuple(find_blocking_problems(baseline, candidate))
    verdict = ImprovementVerdict.NOT_COMPARABLE if problems else classify_distributions(baseline_summary, candidate_summary)
    return OptimizationJudgement(verdict, problems, tuple(collect_cautions(baseline, candidate)), baseline_summary,
                                 candidate_summary)


def predict_sequential_total(stage_times_ms: dict[str, float], speedup_factors: dict[str, float]) -> tuple[float, float]:
    """순차 처리 가정의 (개선 전 합, 개선 후 합). 개선 배수 2는 그 구간 시간이 절반이 된다는 뜻."""
    if not stage_times_ms:
        raise ValueError("구간이 하나 이상 필요하다")
    for stage_name, stage_ms in stage_times_ms.items():
        if not math.isfinite(stage_ms) or stage_ms < 0.0:
            raise ValueError(f"{stage_name}: 구간 시간은 0 이상의 유한한 값이어야 한다")
    for stage_name, factor in speedup_factors.items():
        if stage_name not in stage_times_ms:
            raise ValueError(f"없는 구간: {stage_name}")
        if not math.isfinite(factor) or factor <= 0.0:
            raise ValueError(f"{stage_name}: 개선 배수는 0보다 큰 유한한 값이어야 한다")
    before = math.fsum(stage_times_ms.values())
    after = math.fsum(stage_ms / speedup_factors.get(stage_name, 1.0) for stage_name, stage_ms in stage_times_ms.items())
    return before, after


def amdahl_speedup(improved_fraction: float, speedup_factor: float) -> float:
    """전체의 improved_fraction만큼을 speedup_factor배 빠르게 했을 때 전체 속도 향상 (본문 15절)."""
    if not 0.0 <= improved_fraction <= 1.0 or speedup_factor <= 0.0:
        raise ValueError("improved_fraction은 0~1, speedup_factor는 양수여야 한다")
    return 1.0 / ((1.0 - improved_fraction) + improved_fraction / speedup_factor)


def format_prediction(stage_times_ms: dict[str, float], speedup_factors: dict[str, float]) -> str:
    before, after = predict_sequential_total(stage_times_ms, speedup_factors)
    lines = [f"{'구간':<22}{'개선 전 ms':>12}{'비중':>8}{'배수':>7}{'개선 후 ms':>12}"]
    for stage_name, stage_ms in stage_times_ms.items():
        factor = speedup_factors.get(stage_name, 1.0)
        share = 100.0 * stage_ms / before if before else 0.0
        lines.append(f"{stage_name:<22}{stage_ms:>12.3f}{share:>7.1f}%{factor:>7.2f}{stage_ms / factor:>12.3f}")
    lines.append(f"{'합계 (순차 가정)':<22}{before:>12.3f}{'':>15}{after:>12.3f}")
    lines.append(f"예측 속도 향상 {before / after:.2f}배" if after > 0 else "개선 후 합계가 0이다")
    return "\n".join(lines)


def format_lecture_examples() -> str:
    section_07_inference = predict_sequential_total(LECTURE_SECTION_07_STAGES, {"inference": 1 / 0.9})
    section_07_decode = predict_sequential_total(LECTURE_SECTION_07_STAGES, {"input_decode": 1 / 0.9})
    section_18 = predict_sequential_total(LECTURE_SECTION_18_STAGES, {"preprocess": 310.0 / 110.0})
    return "\n".join([
        "모두 본문의 가상 수치다 (장비 측정값 아님).",
        f"07절: 추론(400 ms)을 10% 줄이면 {section_07_inference[0]:.0f} → {section_07_inference[1]:.0f} ms, "
        f"입력·디코드(90 ms)를 10% 줄이면 {section_07_decode[0]:.0f} → {section_07_decode[1]:.0f} ms",
        f"15절: 80%를 4배 빠르게 하면 전체 {amdahl_speedup(0.8, 4.0):.2f}배 (1000 → {1000 / amdahl_speedup(0.8, 4.0):.0f} ms)",
        f"18절: 전처리 310 → 110 ms이면 전체 {section_18[0]:.0f} → {section_18[1]:.0f} ms "
        f"({section_18[0] / section_18[1]:.2f}배). 추론(90 ms)은 전체의 {100 * 90 / section_18[0]:.0f}%",
    ])


def format_judgement(judgement: OptimizationJudgement, baseline: MeasurementRecord, candidate: MeasurementRecord,
                     predicted_speedup: float | None) -> str:
    lines = [f"개선 전: {baseline.device_label} / {baseline.workload.name} {baseline.workload.version}",
             f"개선 후: {candidate.device_label} / {candidate.workload.name} {candidate.workload.version}",
             f"판정: {judgement.verdict.value}"]
    lines += [f"  - {problem}" for problem in judgement.blocking_problems]
    if judgement.cautions:
        lines += ["주의:"] + [f"  - {caution}" for caution in judgement.cautions]
    lines += ["", f"{'':<8}{'n':>6}{'p50 ms':>11}{'p95 ms':>11}{'max ms':>11}"]
    for label, summary in (("개선 전", judgement.baseline_summary), ("개선 후", judgement.candidate_summary)):
        lines.append(f"{label:<8}{summary.sample_count:>6}{summary.p50_ms:>11.3f}{summary.p95_ms:>11.3f}{summary.maximum_ms:>11.3f}")
    if judgement.verdict is ImprovementVerdict.NOT_COMPARABLE:
        lines.append("속도 향상 배수: 계산하지 않음")
    else:
        lines.append(f"속도 향상: p50 기준 {judgement.p50_speedup:.2f}배, p95 기준 {judgement.p95_speedup:.2f}배")
        if predicted_speedup is not None:
            lines.append(f"예측 {predicted_speedup:.2f}배 대비 측정 {judgement.p50_speedup:.2f}배 "
                         f"(차이가 크면 예측의 가정, 예: 순차 처리·다른 구간 불변, 을 다시 확인한다)")
    return "\n".join(lines)


def parse_named_number(text: str) -> tuple[str, float]:
    name, separator, number_text = text.partition("=")
    if not separator or not name.strip():
        raise argparse.ArgumentTypeError(f"이름=숫자 형식이어야 한다: {text}")
    try:
        number = float(number_text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"숫자가 아니다: {text}") from error
    if not math.isfinite(number):
        raise argparse.ArgumentTypeError(f"유한한 숫자여야 한다: {text}")
    return name.strip(), number


def positive_number(text: str) -> float:
    try:
        number = float(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"숫자가 아니다: {text}") from error
    if not math.isfinite(number) or number <= 0.0:
        raise argparse.ArgumentTypeError(f"0보다 큰 숫자여야 한다: {text}")
    return number


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="최적화 예측과 개선 판정")
    commands = parser.add_subparsers(dest="command_name", required=True)
    commands.add_parser("lecture", help="본문 07, 15, 18절 계산")
    predict_parser = commands.add_parser("predict", help="구간별 시간으로 개선 효과 예측")
    predict_parser.add_argument("--stage", type=parse_named_number, action="append", required=True,
                                help="구간=ms (여러 번)")
    predict_parser.add_argument("--speed-up", type=parse_named_number, action="append", default=[],
                                help="구간=배수 (예: preprocess=3)")
    verify_parser = commands.add_parser("verify", help="개선 전·후 기록 판정")
    verify_parser.add_argument("baseline_path", type=Path)
    verify_parser.add_argument("candidate_path", type=Path)
    verify_parser.add_argument("--predicted-speedup", type=positive_number, help="predict로 계산한 예측 배수")
    return parser


def run_predict(options: argparse.Namespace, report: Callable[[str], None]) -> int:
    stage_times = dict(options.stage)
    if len(stage_times) != len(options.stage) or len(stage_times) > MAX_STAGES:
        print(f"구간 이름은 겹치지 않아야 하고 {MAX_STAGES}개 이하여야 한다", file=sys.stderr)
        return 2
    try:
        report(format_prediction(stage_times, dict(options.speed_up)))
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    return 0


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_argument_parser().parse_args(arguments)
    if options.command_name == "lecture":
        print(format_lecture_examples())
        return 0
    if options.command_name == "predict":
        return run_predict(options, print)
    try:
        baseline = measurement.read_record(options.baseline_path)
        candidate = measurement.read_record(options.candidate_path)
    except (OSError, ValueError, UnicodeDecodeError) as error:
        print(f"기록을 읽지 못했다: {error}", file=sys.stderr)
        return 1
    print(format_judgement(judge_optimization(baseline, candidate), baseline, candidate, options.predicted_speedup))
    return 0


if __name__ == "__main__":
    sys.exit(main())
