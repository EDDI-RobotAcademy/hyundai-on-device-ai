"""한 파일, 긴 함수 하나에 모든 일을 넣은 온도 프로그램 (일부러 유지하기 어렵게 쓴 예제, 본문 01, 02, 05절).

실행: python3 monolith.py
- 입력 읽기, 숫자 바꾸기, 판단, 출력이 한 덩어리다.
- 화면 A와 화면 B가 판단 기준을 **각자** 적어 두었다. 누군가 화면 B만 55도로 바꿨다.
- 숫자가 아닌 입력을 만나면 그 자리에서 멈춘다.

이 파일은 고치지 않는다. temperature_project/에 역할별로 나눠 다시 만든다.
온도와 기준은 설명용 가상 값이다. 실제 설비의 안전 기준이 아니다.
"""


def run_monitor():
    readings = ["23.5", "52", "70", "오류", "155"]
    for raw in readings:
        temperature = float(raw)

        # 화면 A
        if temperature >= 70:
            print(f"[화면 A] {temperature:.1f}℃ → 위험")
        elif temperature >= 50:
            print(f"[화면 A] {temperature:.1f}℃ → 주의")
        else:
            print(f"[화면 A] {temperature:.1f}℃ → 정상")

        # 화면 B (기준을 55로 바꾼 사람이 화면 A는 고치지 않았다)
        if temperature >= 70:
            print(f"[화면 B] {temperature:.1f}℃ → 위험")
        elif temperature >= 55:
            print(f"[화면 B] {temperature:.1f}℃ → 주의")
        else:
            print(f"[화면 B] {temperature:.1f}℃ → 정상")


run_monitor()
