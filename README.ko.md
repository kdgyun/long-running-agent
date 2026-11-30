# Long-running Agent

**Codex와 Claude의 작업을 다음 세션에서도 이어갈 수 있도록 기록하는 도구입니다.**

프로젝트 안에 스킬과 체크포인트를 설치합니다. 무엇을 마쳤고, 어떤 검증을 했고,
다음에 무엇을 해야 하는지 파일로 남겨 새 세션에서 이어갈 수 있습니다.
기존 프로젝트 지침을 보존하며 Python 표준 라이브러리만 사용합니다.

[English](README.md) · [빠른 시작](#빠른-시작) · [기여 안내](CONTRIBUTING.md)

## 언제 쓰나요?

- 여러 세션에 걸친 구현·마이그레이션에서 진행 상태와 다음 작업을 남길 때
- 코드 리뷰의 근거·반증·남은 질문을 기록하고 중단 후 이어갈 때
- 문서·연구 작업의 목적, 산출물, 완료 기준을 프로젝트별로 관리할 때
- 필요에 따라 Codex·Claude 동료에게 읽기 전용 검토를 요청할 때

실제 작업은 사용 중인 에이전트 세션에서 진행합니다. 이 저장소는 실행 절차와
복구 파일을 제공하며, 백그라운드에서 에이전트를 계속 실행하는 서비스는 제공하지 않습니다.

## 빠른 시작

Python 3.10+가 필요합니다. 실제 작업에는 Codex 또는 Claude를 사용합니다.
Git은 복제와 Git 관련 기능에만 필요하며, 별도 Python 패키지는 설치하지 않습니다.

### 1. 대상 프로젝트에 설치

```bash
git clone https://github.com/kdgyun/long-running-agent.git
cd long-running-agent

python3 .agents/skills/long-running-agent/scripts/lra.py setup \
  --project /absolute/path/to/your-project
```

대상 경로에는 이미 존재하는 프로젝트를 지정합니다. 두 호스트의 스킬과 초기 설정을
설치하고 `AGENTS.md`·`CLAUDE.md`에 관리 구역을 추가합니다. 기존 본문은 보존합니다.
초기 상태는 `prepared`이며, 모델 호출이나 대상 프로젝트 명령 실행은 하지 않습니다.

기본값은 `--visibility local`입니다. 새 협업 파일은 Git의 로컬 제외 목록에 추가합니다.
팀과 함께 버전 관리하려면 `--visibility tracked`를 사용합니다.
이미 추적 중인 지침 파일의 변경은 일반 diff에 표시됩니다.

### 2. 에이전트와 작업 방식 설정

**대상 프로젝트**를 Codex 또는 Claude에서 열고 요청합니다.

```text
long-running-agent로 이 프로젝트를 읽고 작업 환경을 설정해줘.
목적과 범위, 완료 기준, 검증 방법을 먼저 확인하고 필요한 선택을 질문해줘.
실제 작업은 아직 시작하지 마. 진행 안내와 결과는 한국어로 작성해줘.
```

자동 선택되지 않으면 Codex에서는 `$long-running-agent`, Claude에서는
`/long-running-agent`를 붙입니다. 프로젝트 지침이 변경되면 대상 프로젝트에서
새 세션을 열어 시작 시 지침을 읽도록 합니다.

검토 깊이, Codex·Claude 협업, 원본 로그 제출은 각각 정합니다.
이미 정한 선택은 유지하며, 특정 언어·모델·MCP 서버를 필수로 요구하지 않습니다.

### 3. 체크포인트 저장과 재개

작업을 요청한 이후에는 계획 → 수행 → 검증 → 체크포인트를 반복합니다.
아래는 작업 한 단위를 마친 뒤 **대상 프로젝트에서** 직접 저장하는 예시입니다.

```bash
python3 .agents/skills/long-running-agent/scripts/lra.py checkpoint \
  --project . --status running \
  --summary "입력 파서 구현과 관련 테스트 완료" \
  --next "잘못된 입력을 검증하고 입력 형식을 문서화"

python3 .agents/skills/long-running-agent/scripts/lra.py status --project .
```

새 세션에서는 다음처럼 요청합니다.

```text
AGENTS.md와 .long-running-agent 안의 project.json, state.json, plan.md,
handoff.md를 읽어줘. 현재 작업 파일과 근거를 다시 확인하고
체크포인트의 다음 작업부터 이어서 진행해줘. 답변은 한국어로 해줘.
```

새 세션 시작과 재개는 사용자가 요청합니다. CLI가 에이전트를 자동 실행하지 않습니다.

## 파일 구조

| 구분 | 위치 | 역할 |
|---|---|---|
| 공통 스킬 | `.agents/skills/long-running-agent/` | 재사용할 실행 절차, 스크립트, 참고 자료 |
| Claude 설치본 | `.claude/skills/long-running-agent/` | 같은 스킬의 Claude용 복사본 |
| 프로젝트 설정 | `.long-running-agent/project.json` | 목적, 산출물, 검증 명령, 프로젝트 규칙 |
| 현재 상태 | `.long-running-agent/state.json` | 상태, 리비전, 완료한 일, 다음 작업 |
| 작업 계획 | `.long-running-agent/plan.md` | 프로젝트의 작업 계획 |
| 인수인계·이력 | `.long-running-agent/handoff.md`, `journal.jsonl` | 상태에서 생성한 요약과 체크포인트 기록 |

각 상태 파일은 원자적으로 저장하며, 잠금으로 체크포인트 동시 기록을 막습니다.
`--expected-revision`으로 오래된 상태를 기준으로 한 저장도 거부할 수 있습니다.
중단으로 파일 간 기록 시점이 달라졌다면 `state.json`을 복구 기준으로 사용합니다.
여러 파일 전체를 하나의 트랜잭션으로 저장하는 구조는 아닙니다.

재설치해도 기존 프로필·계획·진행 상태를 보존합니다. 수정된 설치본을 교체하려면
`--upgrade`를 명시해야 하며, 변경 전 파일은 백업합니다.
다른 프로젝트에 옮길 때는 공통 스킬 폴더 전체를 복사하면 됩니다.

## 프로젝트에 맞추기

[Python 프로젝트 예제](examples/python-feature.json)를 수정해 사용할 수 있습니다.
다음 명령은 도구를 복제한 디렉터리에서 실행합니다.

```bash
python3 .agents/skills/long-running-agent/scripts/lra.py setup \
  --project /absolute/path/to/your-project \
  --profile examples/python-feature.json
```

부분 프로필은 현재 설정에 합쳐집니다. 명시한 배열은 교체하며, 생략한 값은 유지합니다.
검증 명령은 설정값으로 저장할 뿐 설치 과정에서 실행하지 않습니다.

| 내용 | 참고 자료 |
|---|---|
| 설정 필드, 응답 언어, 프로젝트 전용 스킬 | [Customization](.agents/skills/long-running-agent/references/customization.md) |
| 단계별 셋업 질문 | [Setup interview](.agents/skills/long-running-agent/references/setup-interview.md) |
| 실행·재개·완료 판단 | [Runtime](.agents/skills/long-running-agent/references/runtime.md) |
| 영역별 검토 → 반증 → 최종 정리 | [Multi-ring review](.agents/skills/long-running-agent/references/multi-ring-review.md) |
| 동료 호출과 원본 대화 내보내기 | [Collaboration](.agents/skills/long-running-agent/references/collaboration.md) |

Multi-ring은 단독 에이전트로도 수행할 수 있습니다. `review.py plan`은 검토 요청 파일을
만들며 모델을 호출하지 않습니다. 동료 CLI 호출은 별도 설정과 진행 중인 작업이 있어야 가능합니다.

## 상태 확인과 로그

```bash
python3 .agents/skills/long-running-agent/scripts/lra.py doctor --project .
python3 .agents/skills/long-running-agent/scripts/lra.py --help
```

원본 로그가 필요한 프로젝트에서는 작업 세션을 등록하고 연결·누락을 검사합니다.
모든 세션을 마친 후 일반 터미널에서 `bundle`을 실행해 선택한 원본 대화를 ZIP으로 모읍니다.
원본 로그에는 민감한 정보가 있을 수 있으므로 공유 전에 내용을 확인해야 합니다.
프로젝트에 등록하지 않은 별도 대화까지 자동으로 찾아 완전성을 보장하지는 않습니다.

## 개발과 기여

```bash
python3 -m unittest discover -s tests -v
```

테스트는 임시 프로젝트와 모의 CLI를 사용합니다. 실제 모델이나 외부 서비스에는 접속하지 않습니다.
[기여 안내](CONTRIBUTING.md)에서 코드 구조와 확인 절차를 볼 수 있습니다.
