# Long-running Agent

프로젝트에 복사해 사용하는 Codex·Claude 공통 장기 실행 스킬입니다. 공통 실행 절차와 프로젝트별 목적·요구사항을 분리합니다.

에이전트가 기존 지침과 프로젝트 구조를 읽고 필요한 선택을 단계별로 질문한 뒤 답변에 맞춰 설정합니다. 실행 중에는 계획·체크포인트·인수인계 기록으로 작업을 이어갑니다. 특정 채용과제, 언어, 모델, MCP 서버에 의존하지 않습니다.

## 사용

이 저장소에서 다음 명령을 실행합니다. 대상 경로에는 실제 프로젝트를 지정합니다.

```bash
python3 .agents/skills/long-running-agent/scripts/lra.py setup --project /path/to/project
```

설치 후 대상 프로젝트에서 Codex나 Claude에 이렇게 요청합니다.

> long running agent를 세팅해줘.

에이전트가 프로젝트를 먼저 읽고 **① 목적과 범위 → ② 작업 방식과 협업 → ③ 검증과 원본 로그 제출** 순서로 필요한 항목을 묻습니다. 현재 설정과 추천안을 보여주고, 답변을 받은 뒤 프로필에 반영합니다. 검토 수준, Codex·Claude 협업, 원본 로그 제출은 각각 정하며 자동으로 함께 활성화하지 않습니다. 이미 답한 항목은 다시 묻지 않고, 관련 없는 질문은 생략합니다.

예를 들어 리뷰 과제라면 기본 검토와 심층 검토 중 필요한 수준을 먼저 고릅니다. 새로 심층 검토를 구성할 때는 관련 영역을 깊게 살펴본 뒤 반증과 최종 확인을 거치는 Multi-ring 절차를 설명하고 적용합니다. 영역별 검토와 심층 검토를 별도 선택지로 나누지 않습니다. 이후 단독 진행 또는 Codex·Claude 협업을 별도로 정합니다. 과제 안내에 로그 제출이 명시되어 있으면 그 요구를 설명하고 제출 방식 등 남은 사항을 확인합니다. 셸 명령은 설치 뼈대만 만들며, 이 질문 과정은 에이전트가 진행합니다.

스킬이 자동 선택되지 않으면 Codex에서는 `$long-running-agent`, Claude에서는 `/long-running-agent`를 붙입니다. 새 세션에서 열면 설치된 프로젝트 지침도 함께 적용됩니다.

에이전트에게 셋업을 요청하면 **진행 설명과 완료 안내는 사용자가 요청한 언어**로 작성하고, 다음 세션에도 유지할 응답 언어를 `project_rules`에 기록합니다. 한국어로 셋업을 요청했다면 한국어로 안내합니다. 코드나 과제 제출물의 언어는 각각의 요구사항을 따릅니다.

셋업 마지막에는 **새 세션 권장 여부와 프로젝트 경로, 이어갈 문구**를 안내합니다. 실행 중 새 AGENTS.md·CLAUDE.md를 만들거나 바꿨다면 같은 프로젝트에서 새 세션을 여는 것을 권장합니다. 스킬은 실행 중 자동 감지될 수도 있으므로 모든 설정 변경에 앱 재시작이 필요한 것은 아닙니다. 관련 동작은 [Codex의 지침 로딩](https://developers.openai.com/codex/guides/agents-md), [Claude Code의 스킬 갱신](https://code.claude.com/docs/en/skills#edit-a-skill-during-a-session)을 참고하세요.

설정만 마친 뒤 새 세션에서 사용할 문구의 예시는 다음과 같습니다.

> AGENTS.md와 CLAUDE.md, .long-running-agent/project.json, state.json, plan.md, handoff.md를 읽고 설정 상태와 다음 단계를 확인해줘. 답변은 한국어로 해줘. 실제 작업은 아직 시작하지 마.

위 문구의 state.json·plan.md·handoff.md는 모두 `.long-running-agent/` 안의 파일입니다. 원본 세션 로그를 보존하는 프로젝트라면 이전 세션 등록을 유지하고 새 세션도 등록합니다. 도구가 대화를 임의로 종료하거나 기록을 삭제하지는 않습니다.

명령으로 먼저 설치하지 않고, **`.agents/skills/long-running-agent/` 폴더 전체만** 다른 프로젝트의 같은 위치로 복사해도 됩니다. Claude에서 먼저 사용할 때는 `.claude/skills/long-running-agent/`로 복사합니다. 스킬이 로드된 후 나머지 환경을 구성할 수 있습니다. 파일 일부가 아니라 스킬 폴더 전체가 재사용 단위입니다.

## 세 층

| 구분 | 위치 | 바꾸는 내용 |
|---|---|---|
| 공통 스킬 | `.agents/skills/long-running-agent/` | 프로젝트 파악, 설정, 실행·재개, 선택적 협업 절차 |
| 프로젝트 설정 | `.long-running-agent/project.json` | 목적, 산출물, 완료 기준, 검증 명령, 프로젝트 규칙, 로그 요구 |
| 실행 기록 | `.long-running-agent/state.json`, `plan.md`, `handoff.md`, `journal.jsonl` | 현재 진행과 다음 작업, 복구 지점 |

`AGENTS.md`와 `CLAUDE.md`에는 작은 관리 구역만 추가합니다. 기존 본문, 사용자가 바꾼 설정과 진행 이력은 재설정하지 않습니다. Codex와 Claude는 각자의 기본 스킬 검색 위치에 설치되므로 서로 다른 프로젝트의 절대 경로를 참조하지 않습니다.

설치된 두 스킬은 같은 배포 원본의 복사본입니다. 공통 동작은 이 저장소에서 관리하고, 대상 프로젝트의 요구사항은 `project.json`에서 바꿉니다. 사용자 수정이 있는 설치본을 덮어쓰려면 명시적인 `--upgrade`가 필요하며 변경 전 파일을 백업합니다.

## 프로젝트에 맞추기

스킬은 기존 `AGENTS.md`, `CLAUDE.md`, README, 빌드·테스트 설정을 확인한 뒤 [단계별 셋업 질문](.agents/skills/long-running-agent/references/setup-interview.md)을 진행합니다. 선택이 필요한 항목은 답변을 기다리고, 답이 없는 상태에서 기본값으로 확정하지 않습니다. 기존 설정을 변경할 때는 현재 값을 보여주고 바꿀 부분만 확인합니다. 설치 스크립트가 임의로 업무 목적을 결정하거나 프로젝트 명령을 실행하지 않습니다.

```bash
python3 .agents/skills/long-running-agent/scripts/lra.py inspect --project /path/to/project
python3 .agents/skills/long-running-agent/scripts/lra.py setup --project /path/to/project --profile custom-profile.json
python3 .agents/skills/long-running-agent/scripts/lra.py doctor --project /path/to/project
```

`--profile`은 기존 설정에 필요한 값만 합칩니다. 배열은 명시한 값으로 교체하고, 지정하지 않은 값과 실행 상태는 유지합니다. [설정 필드와 예시](.agents/skills/long-running-agent/references/customization.md)를 참고하세요.

프로젝트에 이미 구현·리뷰·문서 작성 등의 전용 스킬이 있으면 `project.skills`에 연결할 수 있습니다. 전문 작업 방식은 해당 스킬이 맡고, 이 공통 스킬은 실행의 연속성과 기록을 관리합니다. 특정 외부 스킬을 필수 의존성으로 두지는 않습니다.

심층 검토에서는 [공통 심층 리뷰 지침](.agents/skills/long-running-agent/references/deep-review.md)에 따라 요구사항과 불변조건, 호출자·후속 처리, 실패 조건, 반증과 필요한 재현을 확인합니다. 새 설정은 이 지침을 Multi-ring의 각 단계에 적용합니다. 기존에 `deep-review`를 명시적으로 선택했거나 단계별 기록 없이 근거를 조사하는 방식을 요청했다면 그 설정을 보존합니다. 검토한 범위와 근거, 기각한 가설 및 남은 질문을 기록하며, 발견 개수나 테스트 개수를 깊이의 기준으로 삼지 않습니다. 브라우저 QA나 특정 시스템 연결은 해당 프로젝트의 규칙으로 정합니다.

개발 프로젝트는 해당 테스트·빌드와 인수 조건을, 문서·연구 프로젝트는 검증 가능한 산출물과 근거를 사용합니다. 코드 리뷰 전용 규칙이나 AI 원문 제출 요구는 실제 프로젝트에 필요할 때만 추가합니다.

## Multi-ring 코드 리뷰

셋업 대화에서 새 심층 검토를 구성하면 `extensions.review.protocol`을 `multi-ring`으로 지정합니다. 기본 흐름은 **영역별 심층 검토 → 반증 검토 → 근거 확인과 최종 정리**입니다. 단독 에이전트로도 수행할 수 있으며, 협업 여부는 별도로 선택합니다. 여러 에이전트의 동의만으로 문제를 확정하지 않고, 코드 근거와 반례를 확인합니다. 언어와 저장소에 맞게 검토 관점, 범위, 질문과 반복 한도를 바꿀 수 있습니다.

먼저 **요구사항과 기능 정확성, 런타임 안전성과 오류 복구, 데이터 정합성과 동시성, 보안과 개인정보, 호환성과 변경 영향, 성능과 자원 관리, 설계와 유지보수성, 테스트와 운영 준비도**의 8개 영역이 해당 변경과 관련 있는지 판단합니다. 관련 없는 영역은 제외 사유를 남기고, 관련 있는 영역은 검토 요청에 배정합니다. 여러 영역을 하나의 요청으로 묶을 수 있어 영역 수와 에이전트 수가 같을 필요는 없습니다.

자유 검토는 별도의 보조 검토로 유지합니다. 단독 실행의 기본 제안은 자유 검토 한 번이며, 협업에서는 관련 영역을 적절히 나눠 배정할 수 있습니다. 명명과 서식, 주석과 문서는 공통 품질 항목으로 확인합니다. 프로젝트에서 관점을 직접 지정하면 그 설정을 보존하며, 접근성 같은 추가 영역도 설정으로 확장할 수 있습니다.

```bash
python3 .agents/skills/long-running-agent/scripts/review.py plan --project /path/to/project
python3 .agents/skills/long-running-agent/scripts/review.py status --project /path/to/project --run <run-id>
```

`plan`은 먼저 `requests/triage.md`를 만들어 관련성 판단과 배정을 요청합니다. 판단을 `record --pass-id triage`로 기록하면 실제 검토 요청이 생성됩니다. 요청 파일과 단계별 근거를 저장해 중단 후 이어가며, 영역별 담당과 검토 근거·미검토 상태를 확인할 수 있습니다. 파일·라인·인용문을 실제 소스와 대조하고 중복의 출처와 판정 충돌도 보존합니다. 모델 호출과 PR 게시는 자동으로 하지 않습니다. 협업 시 기존 Codex·Claude 어댑터와 원본 로그 연결을 그대로 사용합니다.

[설정과 실행 절차](.agents/skills/long-running-agent/references/multi-ring-review.md), [논문·구현 참고 자료와 설계 판단](.agents/skills/long-running-agent/references/review-research.md)에 상세 내용을 정리했습니다. 이 저장소의 “multi-ring”은 여러 자료를 바탕으로 구성한 절차명이며 하나의 표준 알고리즘을 그대로 구현한 이름은 아닙니다.

## 실행과 재개

환경 설정만 요청하면 실제 작업은 시작하지 않습니다. 작업을 요청한 이후에는 에이전트가 계획 → 수행 → 필요한 검증 → 체크포인트를 반복합니다.

```bash
python3 .agents/skills/long-running-agent/scripts/lra.py checkpoint --project . \
  --status running --summary '완료한 작업과 확인 근거' --next '다음 구체적인 작업'
python3 .agents/skills/long-running-agent/scripts/lra.py status --project .
```

새 세션에서 "기존 장기 실행 기록을 읽고 이어서 진행해줘"라고 요청하면 됩니다. 상태 파일이 복구 기준이며 인수인계는 상태에서 생성합니다. 원자적 저장과 체크포인트 잠금, 선택적인 리비전 확인으로 동시 기록 충돌을 줄입니다.

이 프로젝트는 에이전트의 실행·재개 방식과 상태 저장을 제공합니다. 상시 실행 데몬, 무제한 재시도, 호스트의 권한·사용량 제한 우회 기능은 만들지 않습니다. 실제 장시간 실행은 사용 중인 Codex/Claude 세션과 그 환경에서 이뤄집니다.

## 선택적 협업과 로그

현재 세션이 조정자입니다. 필요하면 프로필에서 Claude 또는 Codex 동료를 활성화하고 명시한 범위의 독립 검토를 요청할 수 있습니다. 읽기 전용 CLI 어댑터와 원문 ZIP 준비 도구를 포함합니다. [협업·원문 보존 안내](.agents/skills/long-running-agent/references/collaboration.md)를 참고하세요.

부모·자식 연결은 `.long-running-agent/session-links.json`, 원본 대조 결과는 `sessions-manifest.json`에 기록합니다. 이 파일들은 색인이며 원본을 대신하지 않습니다. 호출 식별자와 부모 ID는 자식 CLI에 실제로 전달하는 입력에도 포함되므로, 두 도구의 원본 기록과 대조할 수 있습니다.

작업 세션에서 조정자의 원본을 먼저 등록합니다. Codex에서는 실제 `CODEX_THREAD_ID`가 있는 경우 아래처럼 등록하고, 다른 환경에서는 정확한 세션 ID나 원본 파일을 지정합니다.

```bash
python3 .agents/skills/long-running-agent/scripts/lra.py session-register --project . --provider codex
```

각 호출의 원본과 지원되는 서브에이전트 기록을 재귀적으로 찾고, 연결·누락을 검사합니다. 시간대나 같은 작업 폴더만으로 다른 대화를 포함하지 않습니다.

```bash
python3 .agents/skills/long-running-agent/scripts/lra.py sessions --project . --require-complete
```

**최종 수집은 작업 세션과 서브에이전트가 끝난 뒤 일반 터미널에서 실행**합니다. 작성 중인 자신의 마지막 응답까지 에이전트가 미리 ZIP에 넣을 수는 없습니다.

```bash
python3 .agents/skills/long-running-agent/scripts/lra.py bundle --project .
```

등록한 메인·호출 세션과 지원되는 하위 기록의 원본을 수정 없이 모으며, 알려진 누락이 있으면 기본적으로 ZIP 생성을 중단합니다. 실패한 호출도 수집 대상입니다. 프로젝트의 보조 실행 로그는 기본 ZIP에서 제외합니다. 원본 파일과 복사본의 해시를 함께 기록하지만, 이는 위변조 불가능한 증명이 아니라 복사 무결성 확인입니다. 도구 밖에서 시작한 별도 대화·호출이나 지원하지 않는 로그 형식은 자동 완전성을 보장하지 않으므로 추가 세션 등록과 누락 확인이 필요합니다.

모델·API 키·글로벌 설정은 설치 과정에서 바꾸지 않습니다. Python 3.10+ 표준 라이브러리로 동작하며 Git과 각 에이전트 CLI는 해당 기능을 쓸 때만 필요합니다. 기본 검사는 실제 모델을 호출하지 않습니다.

## 설치 파일 관리

기본은 `--visibility local`입니다. Git 저장소에서는 새 협업 파일을 로컬 제외 목록에 추가합니다. 기존에 추적 중인 AGENTS.md/CLAUDE.md 변경은 일반 diff에 표시됩니다. 팀과 버전 관리하려면 `--visibility tracked`를 사용합니다. 어떤 방식이든 세션 로그·내보내기·백업은 별도로 제외합니다.

다시 설치해도 기존 프로필과 진척을 보존합니다. 스킬 원본 변경을 설치본에 반영할 때는 `--upgrade`를 명시합니다. 기존 파일이 충돌하거나 관리 구역이 깨졌으면 덮어쓰지 않고 원인을 알려줍니다.

## 개발 확인

```bash
python3 -m unittest discover -s tests -v
```

테스트는 임시 프로젝트에서 문서 보존, 재설치, 경로 이동, 사용자 프로필, 체크포인트 충돌, 협업 로그와 ZIP 원본 보존을 확인합니다. 실제 모델이나 외부 서비스를 호출하지 않습니다.

스킬 검색과 명시적 호출 방식은 [Codex 공식 문서](https://learn.chatgpt.com/docs/build-skills), [Claude Code 공식 문서](https://code.claude.com/docs/en/skills)를 따릅니다.
