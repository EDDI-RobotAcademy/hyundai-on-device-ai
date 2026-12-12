"""Lab 4 연습 점검기: sensor_driver.py를 가상 버스에 연결해 확인한다.

    python3 check_sensor_driver.py                    # 같은 폴더의 sensor_driver.py
    python3 check_sensor_driver.py other_driver.py    # 다른 파일

종료 코드: 0 모두 통과, 1 통과하지 못한 사례가 있음, 2 파일을 불러오지 못함.
출력 형식은 C 점검기와 같다 (■ 함수 이름: 통과 수/사례 수).
"""
from __future__ import annotations

import importlib.util
import sys
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType
from typing import Callable, Sequence

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from virtual_i2c import (  # noqa: E402
    ACCEL_X_HIGH_REGISTER,
    ACCEL_X_LOW_REGISTER,
    POWER_MANAGEMENT_REGISTER,
    SLEEP_BIT,
    WHO_AM_I_REGISTER,
    DeviceNotResponding,
    VirtualI2CBus,
    VirtualRegisterDevice,
    make_virtual_motion_sensor,
)

PRIMARY_ADDRESS = 0x68
SECONDARY_ADDRESS = 0x69
ABSENT_ADDRESS = 0x50


class WriteIgnoringDevice(VirtualRegisterDevice):
    """쓰기를 받아들이지만 값이 바뀌지 않는 가상 장치 (배선·전원·규격 오류를 흉내 낸다)."""

    def write_register(self, register_address: int, byte_value: int) -> None:
        super().read_register(register_address)


@dataclass
class CheckGroup:
    name: str
    passed: int = 0
    total: int = 0
    failures: list[str] = field(default_factory=list)
    not_written: bool = False


def load_driver(path: Path) -> ModuleType:
    specification = importlib.util.spec_from_file_location("learner_sensor_driver", path)
    if specification is None or specification.loader is None:
        raise ImportError(f"불러올 수 없다: {path}")
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


def bus_with(device_address: int, device: VirtualRegisterDevice) -> VirtualI2CBus:
    bus = VirtualI2CBus()
    bus.attach(device_address, device)
    return bus


def raises(call: Callable[[], object], error_type: type[BaseException]) -> bool:
    try:
        call()
    except error_type:
        return True
    except Exception:                       # 다른 종류의 예외는 기대한 결과가 아니다
        return False
    return False


def written(bus: VirtualI2CBus) -> list[tuple[int, int | None]]:
    return [(item.register_address, item.byte_value) for item in bus.transactions if item.direction == "write"]


def read_registers(bus: VirtualI2CBus) -> list[int]:
    return [item.register_address for item in bus.transactions if item.direction == "read" and item.outcome == "ok"]


def identify_cases(driver: ModuleType) -> list[tuple[str, Callable[[], bool]]]:
    identify = driver.identify_motion_sensor

    def reads_who_am_i() -> bool:
        bus = bus_with(PRIMARY_ADDRESS, make_virtual_motion_sensor())
        return identify(bus, PRIMARY_ADDRESS) is True and read_registers(bus) == [WHO_AM_I_REGISTER] and not written(bus)

    return [
        ("WHO_AM_I 0x68 → True, 0x75 한 번만 읽고 쓰지 않는다", reads_who_am_i),
        ("WHO_AM_I 0x70 → False", lambda: identify(bus_with(PRIMARY_ADDRESS, make_virtual_motion_sensor(identity=0x70)),
                                                    PRIMARY_ADDRESS) is False),
        ("장치 주소 0x69에 연결된 장치도 주소만 바꿔 식별", lambda: identify(
            bus_with(SECONDARY_ADDRESS, make_virtual_motion_sensor()), SECONDARY_ADDRESS) is True),
        ("응답 없는 주소 → DeviceNotResponding을 삼키지 않는다", lambda: raises(
            lambda: identify(bus_with(PRIMARY_ADDRESS, make_virtual_motion_sensor()), ABSENT_ADDRESS), DeviceNotResponding)),
        ("WHO_AM_I 0x00 → False (예외가 아니다)", lambda: identify(
            bus_with(PRIMARY_ADDRESS, make_virtual_motion_sensor(identity=0x00)), PRIMARY_ADDRESS) is False),
    ]


def accel_cases(driver: ModuleType) -> list[tuple[str, Callable[[], bool]]]:
    read_accel = driver.read_accel_x_raw

    def value_of(raw: int) -> object:
        return read_accel(bus_with(PRIMARY_ADDRESS, make_virtual_motion_sensor(accel_x_raw=raw)), PRIMARY_ADDRESS)

    def reads_both_registers() -> bool:
        bus = bus_with(PRIMARY_ADDRESS, make_virtual_motion_sensor(accel_x_raw=0x1234))
        read_accel(bus, PRIMARY_ADDRESS)
        registers = read_registers(bus)
        return sorted(registers) == [ACCEL_X_HIGH_REGISTER, ACCEL_X_LOW_REGISTER] and not written(bus)

    def all_values() -> bool:
        return all(value_of(raw) == (raw - 0x10000 if raw >= 0x8000 else raw) for raw in range(0, 0x10000, 97))

    return [
        ("0x0800 → 2048", lambda: value_of(0x0800) == 2048),
        ("0xFC18 → -1000 (2의 보수)", lambda: value_of(0xFC18) == -1000),
        ("0x8000 → -32768", lambda: value_of(0x8000) == -32768),
        ("0x7FFF → 32767", lambda: value_of(0x7FFF) == 32767),
        ("0x0102 → 258 (상위 바이트 먼저)", lambda: value_of(0x0102) == 258),
        ("0x3B와 0x3C를 읽고 쓰지 않는다", reads_both_registers),
        ("여러 값 (0~0xFFFF, 97 간격)", all_values),
        ("응답 없는 주소 → DeviceNotResponding", lambda: raises(
            lambda: read_accel(bus_with(PRIMARY_ADDRESS, make_virtual_motion_sensor()), ABSENT_ADDRESS),
            DeviceNotResponding)),
    ]


def wake_cases(driver: ModuleType) -> list[tuple[str, Callable[[], bool]]]:
    wake = driver.wake_motion_sensor

    def clears_only_sleep() -> bool:
        bus = bus_with(PRIMARY_ADDRESS, make_virtual_motion_sensor())
        before = bus.devices[PRIMARY_ADDRESS].registers[POWER_MANAGEMENT_REGISTER]
        returned = wake(bus, PRIMARY_ADDRESS)
        after = bus.devices[PRIMARY_ADDRESS].registers[POWER_MANAGEMENT_REGISTER]
        return after == before & ~SLEEP_BIT & 0xFF and returned == after

    def read_modify_write_order() -> bool:
        bus = bus_with(PRIMARY_ADDRESS, make_virtual_motion_sensor())
        wake(bus, PRIMARY_ADDRESS)
        sequence = [(item.direction, item.register_address) for item in bus.transactions]
        return sequence == [("read", POWER_MANAGEMENT_REGISTER), ("write", POWER_MANAGEMENT_REGISTER),
                            ("read", POWER_MANAGEMENT_REGISTER)]

    def keeps_other_bits() -> bool:
        results = []
        for other_bits in (0x00, 0x01, 0x87, 0xBF):
            device = make_virtual_motion_sensor()
            device.registers[POWER_MANAGEMENT_REGISTER] = other_bits | SLEEP_BIT
            bus = bus_with(PRIMARY_ADDRESS, device)
            wake(bus, PRIMARY_ADDRESS)
            results.append(device.registers[POWER_MANAGEMENT_REGISTER] == other_bits)
        return all(results)

    def already_awake() -> bool:
        device = make_virtual_motion_sensor()
        device.registers[POWER_MANAGEMENT_REGISTER] = 0x01
        bus = bus_with(PRIMARY_ADDRESS, device)
        return wake(bus, PRIMARY_ADDRESS) == 0x01 and device.registers[POWER_MANAGEMENT_REGISTER] == 0x01

    def ignored_write_is_reported() -> bool:
        base = make_virtual_motion_sensor()
        stuck = WriteIgnoringDevice(base.name, dict(base.registers), base.read_only)
        return raises(lambda: wake(bus_with(PRIMARY_ADDRESS, stuck), PRIMARY_ADDRESS), RuntimeError)

    return [
        ("SLEEP(bit 6)만 0이 되고, 다시 읽은 값을 돌려준다", clears_only_sleep),
        ("읽기 → 쓰기 → 다시 읽기 순서 (Read-Modify-Write)", read_modify_write_order),
        ("다른 비트(0x00, 0x01, 0x87, 0xBF)는 그대로", keeps_other_bits),
        ("이미 깨어 있으면 값이 그대로", already_awake),
        ("쓰기가 반영되지 않으면 RuntimeError (요청 ≠ 결과)", ignored_write_is_reported),
        ("응답 없는 주소 → DeviceNotResponding", lambda: raises(
            lambda: wake(bus_with(PRIMARY_ADDRESS, make_virtual_motion_sensor()), ABSENT_ADDRESS), DeviceNotResponding)),
    ]


def run_group(name: str, cases: Sequence[tuple[str, Callable[[], bool]]]) -> CheckGroup:
    group = CheckGroup(name)
    for description, case in cases:
        group.total += 1
        try:
            outcome = case()
        except NotImplementedError:
            group.not_written = True
            return group
        except Exception as error:          # 학습자 코드의 예외를 실패 사례로 기록한다
            group.failures.append(f"{description} — {type(error).__name__}: {error}")
            continue
        if outcome is True:
            group.passed += 1
        else:
            group.failures.append(description)
    return group


def format_group(group: CheckGroup) -> str:
    if group.not_written:
        return f"■ {group.name}: 아직 작성하지 않았다 (raise NotImplementedError 줄을 지우고 작성한다)"
    lines = [f"■ {group.name}: {group.passed}/{group.total} 통과"]
    lines += [f"  [실패] {failure}" for failure in group.failures]
    return "\n".join(lines)


def main(arguments: Sequence[str] | None = None) -> int:
    paths = list(sys.argv[1:] if arguments is None else arguments)
    driver_path = Path(paths[0]) if paths else HERE / "sensor_driver.py"
    try:
        driver = load_driver(driver_path)
    except Exception as error:              # 문법 오류 등: 점검을 시작할 수 없다
        print(f"{driver_path}를 불러오지 못했다: {type(error).__name__}: {error}")
        return 2
    groups = [
        run_group("identify_motion_sensor", identify_cases(driver)),
        run_group("read_accel_x_raw", accel_cases(driver)),
        run_group("wake_motion_sensor", wake_cases(driver)),
    ]
    print("\n".join(format_group(group) for group in groups))
    all_passed = all(not group.not_written and group.passed == group.total for group in groups)
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
