"""Lab 4 연습 문제 — 가상 동작 센서 드라이버. 이 파일을 작성해 제출한다.

각 함수의 raise NotImplementedError 줄을 지우고 작성한다. 점검: python3 check_sensor_driver.py

규칙
  - 버스에는 bus.read_byte(장치 주소, 레지스터 주소)와 bus.write_byte(장치 주소, 레지스터 주소, 값)만 쓴다.
    bus.devices 안의 레지스터를 직접 바꾸지 않는다 (실제 장치에는 그런 길이 없다).
  - 버스가 던지는 DeviceNotResponding / RegisterNotAvailable은 삼키지 않고 그대로 올려 보낸다.
    "장치가 없다"와 "값이 0이다"를 같은 결과로 만들지 않는다.
"""
from __future__ import annotations

from virtual_i2c import VirtualI2CBus


def identify_motion_sensor(bus: VirtualI2CBus, device_address: int) -> bool:
    """WHO_AM_I(0x75)를 읽어 0x68이면 True, 다른 값이면 False. 장치가 응답하지 않으면 예외가 그대로 올라간다."""
    raise NotImplementedError("identify_motion_sensor를 작성한다")


def read_accel_x_raw(bus: VirtualI2CBus, device_address: int) -> int:
    """ACCEL_XOUT_H(0x3B)와 ACCEL_XOUT_L(0x3C)를 상위 바이트 먼저 결합하고 16비트 2의 보수로 해석한다 (-32768~32767)."""
    raise NotImplementedError("read_accel_x_raw를 작성한다")


def wake_motion_sensor(bus: VirtualI2CBus, device_address: int) -> int:
    """PWR_MGMT_1(0x6B)을 읽고, SLEEP(bit 6)만 0으로 바꿔 쓴 뒤, 다시 읽어 확인한다 (Read-Modify-Write).

    다시 읽은 값을 돌려준다. 다시 읽은 값의 SLEEP이 여전히 1이면 RuntimeError를 던진다 (요청 ≠ 결과).
    """
    raise NotImplementedError("wake_motion_sensor를 작성한다")
