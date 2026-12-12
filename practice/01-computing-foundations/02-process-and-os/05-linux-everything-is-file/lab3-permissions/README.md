# Lab 3 — rwx는 어떻게 판단되는가

**본문 11~15, 20절 · Python 모형 + bash · 1시수**

## A. 숫자와 문자 (본문 11, 13절)

먼저 손으로 채운다.

| 숫자 | 문자열 | 소유자 / 그룹 / 기타가 할 수 있는 것 |
| --- | --- | --- |
| 755 | | |
| 644 | | |
| 600 | | |
| | `rwxr-x---` | |
| | `rw-rw-r--` | |

```bash
python3 permissions.py convert 755
python3 permissions.py convert rwxr-x---
python3 permissions.py convert -- -rwxr-xr--      # -로 시작하면 앞에 -- 를 붙인다
python3 permissions.py chmod 644 u+x
python3 permissions.py chmod 777 go-w
python3 permissions.py chmod 1777 o-w             # 1 = sticky bit, 마지막 글자가 t
```

## B. 판단 규칙 모형 (본문 11, 12, 14, 15절)

```bash
python3 permissions.py scenarios
```

출력을 보기 전에 각 줄의 허용/거부를 예측한다. 모형의 규칙은 다음과 같다.

1. root(UID 0)는 읽기·쓰기 검사를 통과한다. 단, x가 하나도 없는 파일은 root도 실행할 수 없다.
2. 그 외에는 **한 범주만** 고른다. 소유자이면 소유자 비트만, 아니고 그룹 소속이면 그룹 비트만, 아니면 기타 비트를 본다.
3. 경로를 지나가려면 모든 디렉터리에 x(탐색)가 필요하다.
4. 삭제는 **부모 디렉터리**의 w와 x로 판단한다. sticky bit(`/tmp`의 `t`)가 있으면 남의 파일은 지울 수 없다.

눈여겨볼 줄:
- guest는 `notes.txt`(644)를 읽을 수 없다. 파일이 아니라 `/home/student`(750)에서 막힌다.
- 모드 070 파일은 그 **소유자**가 읽지 못한다. 그룹 비트는 소유자에게 적용되지 않는다(규칙 2).
- `/dev/video0`(660, 그룹 video)은 video 그룹에 속한 student만 열 수 있다. 카메라가 "Permission denied"면 `sudo`보다 먼저 `id`로 그룹을 확인한다(본문 15, 20절).
- 이 모형은 ACL, capabilities, SELinux/AppArmor, 읽기 전용 마운트를 다루지 않는다(본문 11절 예외).

## C. 실제 커널에서 확인 (Linux 장비)

**`~/linux-foundations-demo/permissions-lab` 안에서, 내가 만든 파일로만** 한다. 마지막에 권한을 되돌린다.

```bash
mkdir -p ~/linux-foundations-demo/permissions-lab && cd ~/linux-foundations-demo/permissions-lab
printf '#!/bin/sh\necho hello from script\n' > hello.sh
chmod 644 hello.sh; ls -l hello.sh
./hello.sh                       # 예측: ?
chmod u+x hello.sh; ls -l hello.sh
./hello.sh

mkdir list-only; printf 'inside\n' > list-only/inside.txt
chmod 400 list-only; ls -ld list-only
ls list-only                     # 이름 목록(r)
ls -l list-only                  # 메타데이터는? (x 없음)
cat list-only/inside.txt         # 예측: ?
chmod 755 list-only              # 되돌리기

printf 'x\n' > readonly.txt; chmod 444 readonly.txt
rm -i readonly.txt               # 파일은 444인데 지워지는가? (부모 디렉터리 w) → 묻는 말에 y: 내 실습 파일이다
ls -ld /tmp                      # 마지막 글자 t
ls -l /etc/shadow; cat /etc/shadow   # Permission denied: 정상이다. sudo로 열지 않는다
whoami; id                       # video, gpio, i2c 그룹이 있는가
stat -c '%a %A %U %G %n' hello.sh list-only
```

`Permission denied`를 만나면 본문 15절의 순서(경로 → 누구인가 → 권한 → 정말 관리자 작업인가)로 원인을 적는다. `chmod 777`이나 `sudo`로 "해결"하지 않는다.

## 해석 질문

1. 디렉터리 `r--`에서 `ls`는 되는데 `cat 안쪽파일`이 안 되는 이유를 r과 x의 의미로 설명한다.
2. 배포한 `run.sh`가 `Permission denied`로 실행되지 않는다. `chmod 777` 대신 무엇을 하겠는가? 누구에게 어떤 권한이 필요한가?
3. 카메라를 쓰는 서비스 계정을 만든다면 그 계정에 어떤 그룹을 주고, 어떤 그룹은 주지 않겠는가? (최소 권한)

## Windows PC에서

`python3` 대신 `python`. A·B는 계산이라 결과가 같다(`convert -- -rwxr-xr--`처럼 `--`가 필요한 것도 같다).

C는 Windows에서 같은 결과를 볼 수 없다. 이 PC의 MSYS2 bash에서 같은 명령을 임시 폴더에서 실행했을 때:

| 명령 | Linux에서 기대 | MSYS2에서 본 것 |
| --- | --- | --- |
| `chmod 644 hello.sh` → `./hello.sh` | Permission denied | `755`로 표시되고 실행됨 (`#!`로 시작하면 실행 가능으로 본다) |
| `chmod 400 list-only` → `cat` 안쪽 파일 | Permission denied | 권한이 `755`로 남고 읽힘 |
| `chmod 000` 파일 → `cat` | Permission denied | `444`로 표시되고 읽힘 |
| `ls -ld /tmp` | `drwxrwxrwt` | `drwxr-xr-x` (sticky 없음) |

NTFS는 Unix 권한 비트가 아니라 ACL로 접근을 관리하고, MSYS2는 기본 설정에서 권한 비트를 흉내만 낸다. 그래서 C는 **NOT RUN (Windows 호스트)** 이다. Windows의 대응 개념은 파일 속성 → 보안 탭 또는 `icacls`로 보는 ACL이다(이 과정에서 바꾸지 않는다).

## 검증

```bash
python3 -m unittest discover -s . -v
```

- 755·644·sticky(`t`/`T`) 변환, Python `stat.filemode`와 일치, 000~777 전체 왕복 변환
- `chmod` 문자 표현(`u+x`, `go-w`, `a=r`, `+x`, 여러 절, 특수 비트 보존), 잘못된 표현 거부
- 한 범주만 적용(070의 소유자 거부), 디렉터리 r과 x 구분, 경로 중간 디렉터리에서 거부, root 규칙
- 삭제는 부모 디렉터리로 판단(444 파일도 삭제 가능), sticky bit
- 본문 상황 13개의 허용/거부
- POSIX 일반 계정에서만: 모형의 판단이 실제 커널(`os.access`)과 같은지 내 임시 파일로 비교
