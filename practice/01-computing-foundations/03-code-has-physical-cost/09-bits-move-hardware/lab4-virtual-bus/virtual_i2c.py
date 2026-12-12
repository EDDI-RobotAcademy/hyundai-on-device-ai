"""메모리 안의 가상 I²C 버스와 가상 장치 (본문 14~17절). 실제 /dev/i2c-* 나 장비에 접근하지 않는다.

    python3 virtual_i2c.py scan
    python3 virtual_i2c.py read 0x68 0x75
    python3 virtual_i2c.py read 0x69 0x75          # 버스에 없는 장치 주소
    python3 virtual_i2c.py dump 0x68

가상 동작 센서(VirtualMotionSensor)의 레지스터 주소 WHO_AM_I 0x75, PWR_MGMT_1 0x6B, ACCEL_XOUT_H/L 0x3B/0x3C와
WHO_AM_I 값 0x68은 본문 17절이 MPU-6050 예로 든 값을 따랐다. 그 밖의 동작(초깃값, SLEEP 비트, 읽기 전용 규칙)은
이 실습을 위해 정한 가상 규격이다. 실제 장치에 쓰기 전에는 반드시 그 장치의 데이터시트를 확인한다.
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from typing import Sequence

DEVICE_ADDRESS_MAXIMUM = 0x7F        # 7비트 장치 주소
REGISTER_ADDRESS_MAXIMUM = 0xFF      # 8비트 레지스터 주소
BYTE_MAXIMUM = 0xFF

WHO_AM_I_REGISTER = 0x75
POWER_MANAGEMENT_REGISTER = 0x6B     # PWR_MGMT_1
ACCEL_X_HIGH_REGISTER = 0x3B         # ACCEL_XOUT_H
ACCEL_X_LOW_REGISTER = 0x3C          # ACCEL_XOUT_L
MOTION_SENSOR_IDENTITY = 0x68
MOTION_SENSOR_ADDRESS = 0x68         # 본문 17절: AD0 핀에 따라 0x68 또는 0x69
SLEEP_BIT = 0x40                     # 가상 규격: PWR_MGMT_1 bit 6이 1이면 잠든 상태


class BusError(Exception):
    """가상 버스 통신 실패의 공통 부모."""


class DeviceNotResponding(BusError):
    """그 장치 주소에 응답하는 장치가 없다 (실제 I²C에서는 NACK)."""


class RegisterNotAvailable(BusError):
    """장치에 그 레지스터가 없거나, 그 방향(읽기/쓰기)으로 쓸 수 없다."""


@dataclass(frozen=True)
class BusTransaction:
    direction: str            # "read" 또는 "write"
    device_address: int
    register_address: int
    byte_value: int | None    # 실패한 거래는 None
    outcome: str              # "ok" 또는 실패 이유


def require_byte(value: int, maximum: int, what: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= maximum:
        raise ValueError(f"{what}는 0~0x{maximum:X} 정수여야 한다: {value!r}")
    return value


@dataclass
class VirtualRegisterDevice:
    """레지스터 주소 → 1바이트 값. read_only에 있는 레지스터는 쓸 수 없다."""

    name: str
    registers: dict[int, int]
    read_only: frozenset[int] = frozenset()

    def read_register(self, register_address: int) -> int:
        if register_address not in self.registers:
            raise RegisterNotAvailable(f"{self.name}에 레지스터 0x{register_address:02X}가 없다")
        return self.registers[register_address]

    def write_register(self, register_address: int, byte_value: int) -> None:
        if register_address not in self.registers or register_address in self.read_only:
            raise RegisterNotAvailable(f"{self.name}의 레지스터 0x{register_address:02X}에는 쓸 수 없다")
        self.registers[register_address] = byte_value


def make_virtual_motion_sensor(accel_x_raw: int = 0x0800, identity: int = MOTION_SENSOR_IDENTITY) -> VirtualRegisterDevice:
    """가상 동작 센서. accel_x_raw는 0~0xFFFF (부호 해석은 드라이버의 몫). 처음에는 잠든 상태다 (가상 규격)."""
    require_byte(accel_x_raw, 0xFFFF, "accel_x_raw")
    require_byte(identity, BYTE_MAXIMUM, "identity")
    return VirtualRegisterDevice(
        name="가상 동작 센서",
        registers={
            WHO_AM_I_REGISTER: identity,
            POWER_MANAGEMENT_REGISTER: SLEEP_BIT | 0x01,       # bit 6 SLEEP, bit 0은 다른 설정 (보존해야 한다)
            ACCEL_X_HIGH_REGISTER: accel_x_raw >> 8,
            ACCEL_X_LOW_REGISTER: accel_x_raw & 0xFF,
        },
        read_only=frozenset({WHO_AM_I_REGISTER, ACCEL_X_HIGH_REGISTER, ACCEL_X_LOW_REGISTER}),
    )


@dataclass
class VirtualI2CBus:
    """장치 주소 → 가상 장치. 모든 거래를 transactions에 기록한다."""

    devices: dict[int, VirtualRegisterDevice] = field(default_factory=dict)
    transactions: list[BusTransaction] = field(default_factory=list)

    def attach(self, device_address: int, device: VirtualRegisterDevice) -> None:
        require_byte(device_address, DEVICE_ADDRESS_MAXIMUM, "장치 주소")
        if device_address in self.devices:
            raise ValueError(f"장치 주소 0x{device_address:02X}에 이미 장치가 있다")
        self.devices[device_address] = device

    def scan(self) -> list[int]:
        return sorted(self.devices)

    def read_byte(self, device_address: int, register_address: int) -> int:
        return self._transfer("read", device_address, register_address, None)

    def write_byte(self, device_address: int, register_address: int, byte_value: int) -> None:
        require_byte(byte_value, BYTE_MAXIMUM, "쓸 값")
        self._transfer("write", device_address, register_address, byte_value)

    def _transfer(self, direction: str, device_address: int, register_address: int, byte_value: int | None) -> int:
        require_byte(device_address, DEVICE_ADDRESS_MAXIMUM, "장치 주소")
        require_byte(register_address, REGISTER_ADDRESS_MAXIMUM, "레지스터 주소")
        device = self.devices.get(device_address)
        try:
            if device is None:
                raise DeviceNotResponding(f"장치 주소 0x{device_address:02X}에 응답하는 장치가 없다")
            if direction == "read":
                byte_value = device.read_register(register_address)
            else:
                assert byte_value is not None
                device.write_register(register_address, byte_value)
        except BusError as error:
            self.transactions.append(BusTransaction(direction, device_address, register_address, None, str(error)))
            raise
        self.transactions.append(BusTransaction(direction, device_address, register_address, byte_value, "ok"))
        assert byte_value is not None
        return byte_value


def format_transactions(transactions: Sequence[BusTransaction]) -> str:
    lines = ["방향   장치   레지스터  값     결과"]
    for item in transactions:
        value_text = "--" if item.byte_value is None else f"0x{item.byte_value:02X}"
        lines.append(f"{item.direction:<6} 0x{item.device_address:02X}   0x{item.register_address:02X}      "
                     f"{value_text:<6} {item.outcome}")
    return "\n".join(lines)


def make_demo_bus() -> VirtualI2CBus:
    bus = VirtualI2CBus()
    bus.attach(MOTION_SENSOR_ADDRESS, make_virtual_motion_sensor(accel_x_raw=0xFC18))   # -1000
    return bus


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="가상 I²C 버스 (실제 장비에 접근하지 않는다)")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("scan", help="응답하는 장치 주소")
    read_parser = commands.add_parser("read", help="장치 주소와 레지스터 주소로 1바이트 읽기")
    read_parser.add_argument("device_address")
    read_parser.add_argument("register_address")
    dump_parser = commands.add_parser("dump", help="장치의 모든 레지스터")
    dump_parser.add_argument("device_address")
    options = parser.parse_args(arguments)

    bus = make_demo_bus()
    try:
        if options.command == "scan":
            print("응답하는 장치 주소: " + ", ".join(f"0x{address:02X}" for address in bus.scan()))
            return 0
        device_address = int(options.device_address, 0)
        if options.command == "read":
            bus.read_byte(device_address, int(options.register_address, 0))
        else:
            device = bus.devices.get(device_address)
            if device is None:
                raise DeviceNotResponding(f"장치 주소 0x{device_address:02X}에 응답하는 장치가 없다")
            for register_address in sorted(device.registers):
                bus.read_byte(device_address, register_address)
    except (BusError, ValueError) as error:
        print(format_transactions(bus.transactions))
        print(f"\n실패: {error}")
        return 1
    print(format_transactions(bus.transactions))
    return 0


if __name__ == "__main__":
    sys.exit(main())
