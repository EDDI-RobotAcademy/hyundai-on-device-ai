# 본문 14절: with로 파일을 열고, 파일이 없을 때는 무엇이 나는가
# 사용: python3 read_status.py status.txt      (이 폴더에 있는 파일)
#       python3 read_status.py missing.txt     (없는 파일)
import sys
from pathlib import Path

path = Path(__file__).with_name(sys.argv[1] if len(sys.argv) > 1 else "status.txt")

try:
    with open(path, encoding="utf-8") as file:
        text = file.read()
        print("읽은 내용:", text.strip())
    print("with 블록을 나온 뒤 파일이 닫혔나:", file.closed)
except FileNotFoundError as error:
    print("파일이 없다:", error.filename)
