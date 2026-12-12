"""코드를 한 줄씩 따라가며, 리스트·딕셔너리·집합마다 #번호를 붙여 보여 준다. 같은 번호면 **같은 객체**다.

사용:
  python3 trace_objects.py examples/01_alias.py
  python3 trace_objects.py ../lab3-functions-and-scope/examples/02_print_vs_return.py

이전 차시(모듈 3 · 1차시 Lab 2)의 trace_flow.py를 --objects로 실행한다. 옵션(--input, --max-steps)도 같다.
지정한 파일을 실제로 실행하므로 내가 쓴 파일이나 이 과정의 예제만 넣는다.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Sequence

TRACER_FOLDER = (Path(__file__).resolve().parents[2] / "01-python-control-flow" / "lab2-conditions-and-trace")
sys.path.insert(0, str(TRACER_FOLDER))
import trace_flow  # noqa: E402  (모듈 3 · 1차시의 따라가기 도구)


def main(arguments: Sequence[str] | None = None) -> int:
    given = list(sys.argv[1:] if arguments is None else arguments)
    return trace_flow.main(given + ["--objects"])


if __name__ == "__main__":
    sys.exit(main())
