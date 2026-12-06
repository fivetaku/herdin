[English](README.md) | 한국어 | [中文](README.zh.md) | [日本語](README.ja.md) | [Español](README.es.md)

# herdin (허더인)

<p align="center">
  <img src="assets/herdin-hero-01.png" alt="herdin" width="320">
</p>

> **여기저기 흩어진 AI 코딩 세션, 한 곳으로 몰아서 그대로 이어 쓰세요.**

Claude Code는 터미널에서, Codex는 다른 창에서, 어떤 건 Paseo 앱에서 돌리다 보면 세션이 여러 하네스에 흩어집니다. 한 곳에 모아 보고 싶어 Ovis나 Herdr 같은 앱으로 옮기려 해도, 세션마다 폴더를 찾아가 `--resume <긴 id>`를 손으로 쳐야 합니다. `herdin`은 이 일을 대신합니다. "이 세션 오비스로 보내줘" 한마디면 지금 대화가 Ovis에 탭으로 생기고, "세션들 오비스로 옮겨줘"라고 하면 최근 세션을 정리표로 보여 준 뒤 고른 것만 한꺼번에 옮깁니다.

[빠른 시작](#빠른-시작) • [왜 herdin인가](#왜-herdin인가) • [작동 방식](#작동-방식) • [주요 기능](#주요-기능) • [명령어](#명령어) • [알아둘 점](#알아둘-점) • [요구사항](#요구사항)

---

## 빠른 시작

### 1. 마켓플레이스 추가

```
/plugin marketplace add https://github.com/fivetaku/gptaku_plugins.git
```

### 2. 설치

```
/plugin install herdin
```

### 3. Claude Code 재시작

(새 커맨드와 패널은 재시작해야 등록됩니다.)

### 4. 옮기기

```
/herdin here
```

말로 해도 됩니다:

- "이 세션 오비스로 보내줘"
- "지금 하던 거 Herdr 앱에서 이어서 할래"
- "최근 1주 세션들 오비스로 옮겨줘"
- "진행 중인 세션 herdr로 가져와, Ghostty로"

처음 한 번은 어디로 옮길지(Ovis 앱 · Herdr 앱 · 터미널)를 묻고, 그 답을 기억해 다음부터는 묻지 않습니다.

---

## 왜 herdin인가

**세션 원본은 그대로 둡니다.** 대화 기록을 복사하거나 옮기지 않습니다. 옮길 곳에 그 세션의 폴더로 탭을 만들고, 각 도구의 이어 열기 명령(`claude --resume`, `codex resume` 등)을 넣을 뿐입니다. 원래 세션은 끄지도 지우지도 않습니다.

**한 번에 하나도, 여럿도 됩니다.** 지금 쓰는 세션 하나만 옮기는 `herdin:here`와, 기간 안의 세션을 모아 고르는 `herdin:all`이 따로 있습니다.

**AI가 대신 판정하지 않습니다.** 어떤 세션이 끝났는지, 중요한지 AI가 고르지 않습니다. 기록에 있는 사실(마지막 활동, 실행 중 여부, 핀 고정)만 보여 주고, 무엇을 옮길지는 사람이 체크합니다. 스케줄 실행·하위 에이전트·이미 옮긴 세션처럼 기계적으로 가려지는 것만 이유를 붙여 빼 둡니다.

**같은 대화가 두 곳에서 돌지 않게 합니다.** 기본은 "입력만 해 두기"입니다. 탭에 이어 열기 명령이 대기하고, 원래 자리의 세션을 끝낸 뒤 Enter를 눌러야 시작합니다. 한 번 옮긴 세션은 기록해 두었다가 다시 옮기려 하면 "이미 옮김"으로 막습니다.

---

## 작동 방식

```
여러 하네스의 세션 기록 (Claude Code · Codex · Paseo · OMO · Grok · agy)
        ↓  읽기만 함
세션 후보 (폴더 · 제목 · 마지막 활동 · 실행 중 여부)
        ↓  here: 지금 세션 하나  /  all: 기간 선택 → 패널·정리표에서 체크
옮길 곳 선택 (Ovis 앱 · Herdr 앱 · 터미널 herdr + Ghostty/Terminal)
        ↓
폴더마다 워크스페이스, 세션마다 탭 → 이어 열기 명령 입력
```

| 옮길 곳 | 어떻게 여는가 |
|---|---|
| Ovis 앱 | 앱의 로컬 API로 워크스페이스와 탭을 만들고 명령을 입력합니다 |
| Herdr 앱 | `herdr-app`으로 공간(space)과 탭을 만듭니다. 탭에는 명령을 보여 주고 Enter를 기다리는 대기 화면이 뜹니다 |
| 터미널(herdr) | herdr 세션에 워크스페이스와 탭을 만듭니다. herdr가 꺼져 있으면 고른 터미널 앱(Ghostty 또는 Terminal) 창으로 띄운 뒤 옮깁니다 |

---

## 주요 기능

| 기능 | 설명 |
|---|---|
| 지금 세션 하나 옮기기 | `herdin:here`가 지금 세션의 id를 스스로 찾습니다(Claude Code·Paseo는 정확히, Codex·OMO·Grok·agy는 이 폴더의 최근 세션으로 추정하고 확인받음) |
| 여러 세션 골라 옮기기 | `herdin:all`이 최근 3일·1주·2주·전부 중 고른 기간의 세션을 오른쪽 패널에 전부 체크해 띄우고, 뺄 것만 해제하면 됩니다. 패널을 그릴 수 없는 곳에서는 정리표(.md)로 확인합니다 |
| 6개 도구의 세션 | Claude Code, Codex, Paseo, OMO, Grok, agy(Antigravity CLI) |
| 고른 값 기억 | 옮길 곳·터미널 앱·여는 방식을 저장해 다음부터는 묻지 않습니다 |
| 이어 열기 명령 바꾸기 | `commands.claude='claude --dangerously-skip-permissions --resume {id}'`처럼 도구별 명령 틀을 바꿀 수 있습니다 |
| 중복 방지 | 대상에 탭이 실제로 열려 있으면 다시 열지 않고, 탭을 닫으면 다음 정리 때 다시 후보가 됩니다 |

---

## 명령어

| 명령 | 하는 일 |
|---|---|
| `/herdin here` | 지금 세션 하나만 옮깁니다 |
| `/herdin` 또는 `/herdin all` | 최근 세션을 골라 한꺼번에 옮깁니다 |
| `/herdin config` | 저장된 기본값을 보고 바꿉니다 |

### 자연어 트리거

- "이 세션 오비스로 보내줘", "지금 하던 거 Herdr 앱에서 이어서" → `herdin:here`
- "세션들 오비스로 옮겨줘", "paseo 세션들 Herdr 앱으로", "진행 중인 세션 herdr로 가져와" → `herdin:all`

---

## 알아둘 점

- 옮긴 뒤 원래 자리(터미널·Paseo)의 세션을 다시 열면 같은 대화가 두 곳에서 동시에 돕니다. 옮긴 다음에는 원래 쪽을 닫아 두세요.
- 켜져 있는 Ovis·Herdr 앱·herdr를 재시작하지 않습니다. 앱이 꺼져 있으면 켜 달라고 안내합니다. 꺼진 herdr 세션만 고른 터미널 앱으로 새로 띄웁니다.
- 옮긴 기록은 `~/.config/herdin/placed.json`, 기본값은 `~/.config/herdin/config.json`에 있습니다. 기록 파일을 지우면 중복 방지가 사라집니다.
- Codex·OMO·Grok·agy는 지금 세션 id를 알려 주는 환경변수가 없을 수 있어, `herdin:here`가 이 폴더의 가장 최근 세션으로 추정할 때는 맞는지 먼저 묻습니다.

---

## 요구사항

- [Claude Code](https://docs.anthropic.com/claude-code) CLI (패널은 mod를 지원하는 빌드에서 뜹니다)
- macOS, Python 3.9 이상
- 옮길 곳 하나 이상: [Ovis](https://github.com/devswha/ovis) 앱, [Herdr](https://herdr.dev) 앱, 또는 [herdr](https://herdr.dev)

---

## 라이선스

MIT — [LICENSE](LICENSE), [DISCLAIMER.md](DISCLAIMER.md) 참고.

---

<div align="center">

**세션은 그대로, 자리만 옮깁니다.**

</div>
