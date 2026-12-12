# Lab 2 — 파일을 만들고, 출력을 보내고, 결과를 점검한다

**본문 06, 08~10, 16, 17, 19절 · bash + Python · 1시수**

모든 명령은 **`~/linux-foundations-demo` 안에서만** 한다. `rm -r`, `rm -rf`, `sudo`는 쓰지 않는다. 끝나면 `camera_log.py check`가 결과를 읽기만 해서 점검한다.

`camera_log.py`의 경로를 변수로 둔다(이 Lab 폴더에서 실행):

```bash
LAB=$(pwd)
```

## 1단계: 파일 만들기, 복사, 이름 바꾸기 (본문 08절)

```bash
mkdir -p ~/linux-foundations-demo
cd ~/linux-foundations-demo
printf 'Linux is running!\n' > notes.txt
cp notes.txt notes_copy.txt
mv notes_copy.txt backup.txt
ls -l
cat notes.txt
```

`cp` 뒤와 `mv` 뒤의 `ls -l`을 비교한다. `mv`는 새 파일을 만들지 않고 이름을 바꾼다. 같은 파일시스템 안이면 inode 번호가 그대로다(`ls -li`로 확인).

## 2단계: `>`와 `>>` (본문 10절)

```bash
printf 'first line\n' > result.txt
printf 'second line\n' >> result.txt
cat result.txt
```

**예측:** 두 번째 줄을 `>`로 썼다면 `result.txt`에는 무엇이 남는가?

## 3단계: stdout과 stderr는 다른 통로다 (본문 10, 19절)

`camera_log.py emit`은 합성 카메라 로그 200줄을 **stdout(1번)** 에, 요약 한 줄을 **stderr(2번)** 에 쓴다.

```bash
python3 "$LAB/camera_log.py" emit | head -n 3          # 요약 줄은 파이프를 타지 않고 화면에 나온다
python3 "$LAB/camera_log.py" emit > app.log            # 요약 줄은 여전히 화면에
python3 "$LAB/camera_log.py" emit > app.log 2> emit-summary.txt   # 둘을 각각 파일로
cat emit-summary.txt
python3 "$LAB/camera_log.py" emit 2>&1 | grep -c emitted          # 2>&1: stderr도 stdout 통로로
```

| 명령 | 화면에 보이는 것 | `app.log`에 들어간 것 |
| --- | --- | --- |
| `emit > app.log` | | |
| `emit > app.log 2> emit-summary.txt` | | |
| `emit > app.log 2>&1` | | |

마지막 줄을 실험한 뒤에는 `emit > app.log 2> emit-summary.txt`로 `app.log`를 다시 만든다. 점검기는 `app.log`에 로그가 아닌 줄(요약)이 섞이면 FAIL로 본다.

## 4단계: 필요한 줄만 찾기 (본문 09, 10절)

```bash
head -n 5 app.log
tail -n 5 app.log
wc -l app.log
grep ERROR app.log
grep -c ERROR app.log
grep ERROR app.log > errors.txt
grep camera app.log | grep -c WARN                         # 파이프 두 개
python3 "$LAB/camera_log.py" emit | python3 "$LAB/camera_log.py" count --level ERROR
grep ERROR missing.log; echo "종료 코드 $?"                  # 없는 파일: 오류는 stderr, 종료 코드 2
file notes.txt app.log
```

`grep -c ERROR app.log`와 `count --level ERROR`의 숫자가 같은지 본다. 파이프 뒤의 프로그램이 Python이어도 같은 방식으로 stdin을 받는다.

## 5단계: 심볼릭 링크, 공간 (본문 16, 17절)

```bash
ln -s notes.txt shortcut.txt
ls -l shortcut.txt                 # l로 시작, -> notes.txt
cat shortcut.txt
df -h ~                            # 이 폴더가 있는 파일시스템 전체
du -sh ~/linux-foundations-demo    # 이 폴더만
```

## 6단계: 점검

```bash
python3 "$LAB/camera_log.py" check
```

8개 항목이 모두 PASS이면 종료 코드 0이다. FAIL이면 이유가 함께 나온다. 흔한 실수는 다음과 같다.

| FAIL 항목 | 흔한 원인 |
| --- | --- |
| `notes_copy.txt 없음` | `cp`만 하고 `mv`를 안 했다 |
| `result.txt` | 두 번째 줄을 `>`로 써서 첫 줄이 사라졌다 |
| `app.log` | `2>&1`로 저장해 요약 줄이 섞였다 |
| `shortcut.txt` | 링크가 아니라 복사본이다 |

## 해석 질문

1. `printf ... > notes.txt`를 실행할 때 파일을 여는 것은 쉘인가, `printf`인가? (힌트: 리다이렉션은 프로그램이 시작되기 전에 쉘이 fd 1을 바꿔 둔다. Lab 4의 파일 디스크립터와 연결)
2. 오류 메시지가 stdout으로 나온다면 `grep ERROR app.log | wc -l` 같은 조합에서 무엇이 문제가 될까?
3. `df`는 여유가 충분한데 `du`로 본 로그 폴더가 매일 커진다. 장비에서 무엇을 정해야 하는가? (로그 회전, 보존 기간)

## Windows PC에서

MSYS2 bash(`C:\msys64\usr\bin\bash.exe`)에서 1~6단계를 그대로 할 수 있다. MSYS2의 `~`는 `C:\msys64\home\<사용자>`라서 Windows 사용자 폴더와 분리된다. `python3` 대신 Windows Python의 경로를 쓴다.

이 PC에서 임시 폴더를 `--directory`로 지정해 같은 순서로 실행한 결과:

- 1~4단계는 점검기 7개 항목이 모두 PASS였다. `grep -c ERROR`와 `count --level ERROR`가 둘 다 7이었다.
- **5단계 `ln -s`는 링크가 아니라 복사본을 만들었다.** MSYS2의 기본 동작이다. 점검기는 `shortcut.txt`를 FAIL(링크가 아니다)로 보고했다. `MSYS=winsymlinks:nativestrict`로 진짜 링크를 요청하면 Windows 개발자 모드가 꺼진 이 PC에서는 `Operation not permitted`로 거부되었다 → 링크 단계는 **NOT RUN (Windows 호스트)**.
- PowerShell에서 bash에 여러 줄 스크립트를 `-c`로 넘기면 따옴표가 깨진다. 스크립트 파일로 저장해 `bash 파일.sh`로 실행한다.

## 검증

```bash
python3 -m unittest discover -s . -v
```

- 시드가 같으면 같은 로그, 모든 줄이 형식을 따르고 등급별 개수의 합이 전체와 같다
- **실제 프로세스**로 stdout(로그 50줄)과 stderr(요약)가 분리되는지, `emit | count` 파이프의 결과가 맞는지
- 점검기: 빈 폴더는 "아직", 완성된 폴더는 PASS, 흔한 실수 4가지는 FAIL, 심볼릭 링크(만들 수 있는 환경에서만)
- 잘못된 인자 거부
