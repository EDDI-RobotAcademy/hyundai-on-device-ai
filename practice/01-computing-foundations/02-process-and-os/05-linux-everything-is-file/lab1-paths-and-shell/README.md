# Lab 1 — 경로는 어떻게 해석되고, cd는 왜 쉘 안에 있어야 하는가

**본문 02~07절 · bash + Python · 1시수**

## A. 터미널, 쉘, 커널 구분하기 (본문 04절)

```bash
echo $SHELL                 # 로그인 쉘 프로그램
ps -o pid,ppid,comm -p $$   # 지금 이 쉘 프로세스
type cd ls pwd printf       # 쉘 내장(builtin)인가, 파일로 있는 프로그램인가
which ls                    # 프로그램 파일의 위치
ls -l /bin                  # Ubuntu 계열: /bin -> usr/bin 심볼릭 링크 (본문 02절 주의)
```

`type`의 결과를 표로 적는다. `ls`는 `/usr/bin/ls` 같은 **파일**이라 쉘이 새 프로세스로 실행한다(모듈 2 · 1차시의 fork + exec). `cd`는 쉘 자신이 처리한다.

## B. 경로를 손으로 따라가기 (본문 02, 05절)

현재 디렉터리가 `/home/student/course`, 홈이 `/home/student`일 때 다음을 먼저 손으로 푼다.

| 입력 | 내 답 (절대 경로) |
| --- | --- |
| `notes.txt` | |
| `./run.sh` | |
| `..` | |
| `../..` | |
| `~/course/notes.txt` | |
| `/etc` | |
| `../../../..` | |
| `course/./../course//notes.txt` | |

```bash
python3 paths_and_shell.py lecture                      # 답 맞추기
python3 paths_and_shell.py resolve "../../etc/./passwd"  # 한 이름씩 따라가기
python3 paths_and_shell.py resolve "~/../x"
```

`resolve`는 글자만으로 해석한다. 실제 파일이 있는지는 보지 않고 심볼릭 링크도 따라가지 않는다. 쉘의 `cd ..`도 기본적으로 이렇게 글자 기준으로 처리한다(`cd -P`는 실제 링크를 따라간다). `/`의 부모는 `/` 자신이다.

실제 장비에서 확인한다.

```bash
cd /etc; pwd
cd ..; pwd
cd ~; pwd
cd ../..; pwd
cd -; pwd      # 바로 전 위치
```

## C. 작업 디렉터리는 프로세스마다 있다 (본문 07절)

```bash
python3 paths_and_shell.py child-chdir
```

자식 프로세스가 `chdir`로 작업 디렉터리를 바꿔도 부모(이 프로그램)의 작업 디렉터리는 그대로다. `cd`가 외부 프로그램이라면 바뀌는 것은 그 자식 프로세스뿐이고 쉘은 그대로일 것이다. 그래서 `cd`는 쉘 내장 명령이어야 한다.

같은 것을 쉘로 확인한다.

```bash
pwd; bash -c 'cd /tmp; pwd'; pwd       # 자식 bash의 cd는 부모 쉘에 영향이 없다
pwd; ( cd /tmp; pwd ); pwd              # 괄호 = 서브쉘(자식 프로세스)
ls -l /proc/$$/cwd                      # 커널이 기억하는 이 쉘의 작업 디렉터리
```

## 해석 질문

1. `/`와 `/root`와 `~`는 각각 무엇인가? root 사용자로 로그인했을 때 `~`는 어디인가? (본문 03절)
2. 스크립트 안에서 `cd`한 뒤 스크립트가 끝나면 터미널의 위치가 바뀌어 있지 않다. 왜인가? 바꾸려면 `source script.sh`로 실행해야 하는 이유는?
3. 같은 상대 경로 `model.onnx`를 쓰는 프로그램이 터미널에서는 되는데 systemd 서비스로 실행하면 "파일 없음"이 난다. 무엇을 확인하겠는가?

## Windows PC에서

`python3` 대신 `python`. `resolve`와 `lecture`는 계산이라 결과가 같다. `child-chdir`도 동작한다(이 PC: 부모 `C:\lecture\...` 그대로, 자식만 임시 폴더로 이동).

A·B의 bash 명령은 MSYS2 bash(`C:\msys64\usr\bin\bash.exe`)에서 거의 그대로 된다. 다만 MSYS2의 `/`는 `C:\msys64`이고 `~`는 `C:\msys64\home\<사용자>`다. `/proc/$$/cwd`는 MSYS2가 흉내 낸 것이다. PowerShell에서는 `Get-Location`(`pwd`), `Set-Location`(`cd`)이 대응하며 `cd`는 PowerShell 자신이 처리한다. Linux 장비의 결과(`/bin` 링크, `type` 결과)는 **NOT RUN (Windows 호스트)**.

## 검증

```bash
python3 -m unittest discover -s . -v
```

- 본문 표기(`.`, `..`, `~`, `/`), 절대 경로는 현재 위치와 무관, `/`의 부모는 `/`, 겹친 `/`
- `~`는 맨 앞에서만 확장, `~이름` 형식 거부, 단계 기록
- 빈 경로·상대 현재 디렉터리·NUL·너무 긴 경로 거부
- 자식 프로세스의 `chdir`이 부모의 작업 디렉터리를 바꾸지 않음
