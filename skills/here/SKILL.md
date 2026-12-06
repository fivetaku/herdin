---
name: here
description: 지금 쓰고 있는 이 세션 하나만 Ovis 앱·Herdr 앱·herdr(터미널)로 넘겨 같은 대화를 이어 열어 준다. Claude Code·Codex·Paseo·OMO·Grok·agy 어디서 돌던 세션이든 된다. 트리거 — "/herdin:here", "이 세션 오비스로 보내줘", "지금 하던 거 Herdr 앱에서 이어서", "이거 하나만 오비스로", "현재 세션 herdr로 옮겨줘". 여러 세션을 골라 한꺼번에 옮기는 일은 herdin:all, Paseo 앱에 등록하는 일은 gaseo:gaseo다.
---

# herdin:here

**Step 0 — 한 번, 조용히:** `bash "${CLAUDE_PLUGIN_ROOT}/setup/setup.sh" >/dev/null 2>&1 || true` — 결과를 말하지 말고 바로 아래로 넘어간다.

세션 원본은 복사하지 않는다. 대상에 이 세션의 폴더로 탭을 만들고 이어 열기 명령을 넣는다.

스크립트: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/herdin.py" here` (아래 `H here`). 셸 변수에 담지 말고 전체 경로로 실행한다. Codex에서는 `${CLAUDE_PLUGIN_ROOT}`를 이 SKILL.md에서 두 단계 위 폴더로 바꿔 읽는다.

## 절차

1. **어디로 정하기**: 사용자가 말했으면 그대로 쓴다 — "오비스" → `ovis`, "Herdr 앱"·"허더 앱" → `herdr-app`, "터미널"·"herdr" → `herdr`(이름을 말하면 `herdr:<이름>`), "Ghostty"·"터미널 앱" 지정은 `--terminal ghostty|terminal`. 말하지 않았으면 묻지 않고 저장된 기본값을 쓴다(`--target`을 빼면 된다). 기본값이 아직 없으면(`H config`의 `defaults`가 초기값 그대로이고 사용자가 처음 쓰는 것 같으면) `H envs`의 `choices`로 쓸 수 있는 것만 골라 AskUserQuestion 한 번에 "어디로(Ovis 앱 · Herdr 앱 · 터미널)"와, 터미널이면 "터미널 앱(Ghostty · Terminal)"을 묻고 `H config --set target=… --set terminal=…`로 저장한다.
2. **탭 제목**: gaseo 규칙대로 `<대상> <한 일>` 명사구 15~30자로 지금 대화를 요약한다(예: `herdin 단건 이전 기능 추가`).
3. `H here [--target <대상>] [--terminal <앱>] --title "<제목>" --dry-run` — 찾은 세션 id(`found_by`)와 폴더·명령을 확인한다. `found_by`가 "(추정)"이면 그 id가 맞는지 사용자에게 한 줄로 확인받는다(Codex·OMO·Grok·agy는 세션 id를 알려 주는 환경변수가 없을 수 있어 이 폴더의 가장 최근 세션으로 추정한다). 다르면 `--id <세션 id>`로 넘긴다.
4. 같은 명령을 `--dry-run` 없이 실행한다.
5. 결과를 한두 줄로 보고한다:
   - `STAGED`: "<대상>의 <프로젝트> 워크스페이스에 탭을 만들어 두었습니다. 여기서 이 세션을 끝낸 뒤 그 탭에서 Enter를 누르면 같은 대화가 이어집니다."
   - `ALREADY`: 이미 그 대상에 열려 있다. 다시 열려면 `--again`.
   - `ERROR`·`SKIP`: `why`를 그대로 전한다. 앱이 꺼져 있으면 켜 달라고 하고, 상태는 `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/herdin.py" envs`로 확인한다.
   - 결과에 `note`(Paseo 에이전트 중복 경고)가 있으면 반드시 전한다.

## 지키는 것

- 지금 세션은 살아 있는 상태라 `force_live`로 연다. 같은 세션이 두 곳에서 동시에 돌면 기록이 꼬이므로 기본은 입력만 해 두고, 이 세션을 끝낸 뒤 Enter를 누르게 한다. 사용자가 "바로 실행"을 고르면(`--start now`) 이 점을 한 줄로 알린다.
- 이 세션이나 Paseo 에이전트를 직접 끄거나 지우지 않는다. 끝내는 건 사용자가 한다.
- 켜져 있는 herdr·Ovis·Herdr 앱을 재시작하지 않는다. 꺼진 herdr 세션만 고른 터미널 앱으로 새로 띄운다.
- 기록(`~/.config/herdin/placed.json`)·잠금·중복 방지·기본값(`config.json`)은 herdin:all과 공유한다.
