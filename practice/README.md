# Practice

강의 본문(Notion)과 짝을 이루는 **실습 저장 공간**이다. 본문이 "왜"를 설명한다면, 이 폴더는 "직접 확인하는 방법"을 제공한다.

## 폴더 규칙

```text
practice/
└── <장 번호>-<장 slug>/                 # 1~7장
    └── <모듈 번호>-<모듈 slug>/
        └── <차시 번호>-<차시 slug>/
            ├── README.md               # 학습 목표, 시간표, 실습 순서, 검증 방법
            ├── worksheet.md            # 예측 -> 측정 -> 해석 기록지
            └── labN-<slug>/            # 실습 단위 (코드 + README)
```

- 폴더 이름은 영어 kebab-case, 번호는 두 자리로 쓴다.
- 차시 README는 항상 **학습 목표 → 시간표 → 실습 → 검증 → 다음 차시 연결** 순서로 구성한다.
- 모든 측정 실습은 **결과를 보기 전에 예측을 먼저 기록**한다. 예측과 측정의 차이가 학습 내용이다.
- 기본 작업 프로파일은 Foundation Lab이다. 성능 측정 실습은 Experiment 프로파일의 기록 항목(V04)을 따른다.

## 장 구성

| 장 | 폴더 | 주제 |
| --- | --- | --- |
| 1 | [`01-computing-foundations`](01-computing-foundations/) | 될 것과 안 될 것을 가른다 (Computing Foundations) |
| 2 | [`02-embedded-hardware-control`](02-embedded-hardware-control/) | 가설에 전원을 꽂는다 (Embedded Systems & Hardware Control) |
| 3 | `03-on-device-ai-engineering` | 모델보다 중요한 건 우위다 (On-Device AI Engineering) |
| 4 | `04-edge-perception-robotics` | 인지가 아니라 판단을 설계한다 (Edge Perception & Robotics) |
| 5 | `05-realtime-services-cloud` | 데모를 넘어, 운영에서 살아남아라 (Real-Time Services & Cloud Integration) |
| 6 | `06-engineering-workflow-career` | 실행력조차 설계의 대상이다 (Engineering Workflow & Career) |
| 7 | `07-distributed-on-device-ai` | 판단은 분산하고, 지능은 통합하라 (Distributed On-Device AI Systems) |

링크가 없는 장은 아직 실습이 작성되지 않았다. 작성할 때 위 폴더 이름을 사용한다.

## 모듈 구성 (2~7장)

| 장 | 모듈 폴더 | 모듈 |
| --- | --- | --- |
| 2 | `01-noise-between-zero-and-one` | 0과 1 사이에는 잡음이 산다 |
| 2 | `02-pin-and-timing` | 핀 하나, 타이밍 하나가 시스템을 바꾼다 |
| 2 | `03-command-the-system` | 명령어를 치지 말고, 시스템을 지휘하라 |
| 2 | `04-design-the-behavior` | 센서를 연결한 게 아니다. 행동을 설계한 거다 |
| 3 | `01-deconstruct-neural-networks` | 신경망의 마법을 연산으로 해체하라 |
| 3 | `02-patterns-beyond-pixels` | 픽셀 너머의 패턴을 읽어라 |
| 3 | `03-performance-race-after-training` | 학습이 끝나면, 성능 경쟁이 시작된다 |
| 3 | `04-lighten-the-model` | 모델을 덜어내고, 성능의 본질을 남겨라 |
| 4 | `01-detection-and-tracking` | 발견은 한순간, 추적은 시스템이다 |
| 4 | `02-sensor-fusion` | 센서는 모두 틀린다. 그래서 함께 본다 |
| 4 | `03-ros2-nodes` | 노드를 나눠라. 책임은 연결하라 |
| 4 | `04-mapping-and-navigation` | 지도를 만드는 이유는, 움직이기 위해서다 |
| 5 | `01-realtime-video` | 영상이 왔다고 실시간은 아니다 |
| 5 | `02-api-to-service` | API를 붙였다고 서비스가 된 건 아니다 |
| 6 | `01-commit-and-pull-request` | 커밋은 기록이다. PR은 합의다 |
| 6 | `02-delegate-to-ai` | AI에게 위임하되, 판단까지 위탁하지 마라 |
| 6 | `03-control-dependencies` | 일정이 아니라, 의존성을 통제하라 |
| 6 | `04-prove-why` | 무엇을 만들었나보다, 왜 그랬나를 증명하라 |
| 7 | `01-on-device-sensor-ai` | 신호에서 상태를 읽고, 이상을 증명하라 |
| 7 | `02-on-device-vision-ai` | 객체를 넘어, 상황을 이해하라 |
| 7 | `03-multi-modal-on-device-ai` | 서로 다른 판단에서 하나의 결정을 만들어라 |
