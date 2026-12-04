# herdin

Claude Code·Codex·Paseo·OMO·Grok·agy에서 하던 AI 코딩 세션을 **Ovis 앱**, **Herdr 앱**, **herdr(터미널)** 중 고른 곳으로 옮겨 같은 대화를 이어 엽니다. 세션 원본은 복사하지 않습니다. 고른 곳에 그 세션의 폴더로 탭을 만들고 이어 열기 명령(`claude --resume <id>` 등)을 넣습니다.

| 스킬 | 하는 일 | 이렇게 말하면 |
|---|---|---|
| `herdin:here` | 지금 쓰는 세션 하나만 옮긴다 | "이 세션 오비스로 보내줘" |
| `herdin:all` | 기간 안의 세션을 패널·정리표로 골라 한꺼번에 옮긴다 | "세션들 오비스로 옮겨줘" |

## 고르는 것

후즈업(whosup) 설치기와 같은 순서로 묻고, 이 컴퓨터에 없는 선택지는 감춥니다. 고른 값은 기본값으로 저장해 다음부터는 묻지 않습니다.

1. 어디로: Ovis 앱 · Herdr 앱 · 터미널(herdr)
2. 터미널 앱(herdr일 때): Ghostty · Terminal — herdr가 꺼져 있으면 이 앱 창으로 띄운 뒤 옮깁니다
3. 여는 방식: 입력만 해 두기(Enter를 칠 때 시작) · 바로 실행

기본값 보기·바꾸기: `python3 scripts/herdin.py config --set target=herdr-app --set terminal=ghostty`
이어 열기 명령 바꾸기: `--set commands.claude='claude --dangerously-skip-permissions --resume {id}'`

## 설치

```
claude plugin marketplace add fivetaku/herdin
claude plugin install herdin@herdin
```

macOS 전용입니다. Python 3.9 이상이 필요합니다. 옮길 곳(Ovis·Herdr 앱·herdr)은 따로 설치해야 합니다.

## 지키는 것

- 원래 세션은 끄거나 지우지 않습니다.
- 켜져 있는 herdr·Ovis·Herdr 앱을 재시작하지 않습니다.
- 옮긴 기록은 `~/.config/herdin/placed.json`에 남아 같은 세션이 두 번 열리지 않게 합니다.

MIT License · [DISCLAIMER](./DISCLAIMER.md)
