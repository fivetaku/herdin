# Changelog

## 0.3.2 — 2026-12-27
- **작업 폴더의 파이썬 파일을 첫 실행 설정이 실행하던 문제 수정.** `setup.sh`가 파이썬을 `-I -X utf8`로 띄워 작업 폴더의 `json.py` 같은 파일을 부르지 않는다.
- Codex에서는 첫 실행 설정이 아무것도 하지 않는다(다른 플러그인과 같은 규칙).
- "이 세션 Paseo 앱에 등록해서 이어서 하게 해줘"라고 하면 gaseo와 동점이 되어 아무 스킬도 안내되지 않던 문제 수정. "이 세션 Paseo로 옮겨줘"처럼 옮길 곳이 Paseo인 말에는 더는 herdin을 안내하지 않는다.

## 0.3.1 — 2026-12-07
- README 5개 언어에 히어로 이미지(`assets/herdin-hero-01.png`)를 넣었다.

## 0.3.0 — 2026-12-07
- **gptaku-plugins에 들어갔다.** 다른 플러그인과 같은 구조로 맞췄다: `/herdin` 명령(`here`·`all`·`config`), `routing.json`(gptaku-core 라우터), 첫 실행 설정(`setup/setup.sh`, 업데이트 알림), README 5개 언어. 자체 마켓 파일은 뺐다 — 설치는 `/plugin install herdin`(gptaku-plugins).
- 주석·도움말의 개인 별칭 예시를 일반 명령으로 바꿨다.

## 0.2.0 — 2026-12-04
- 개인 스킬에서 플러그인으로 바꿨다. 스킬 `herdin:all`(여러 세션을 골라서)·`herdin:here`(지금 세션 하나만).
- 옮길 곳을 고른다: Ovis 앱, Herdr 앱(`herdr-app`), 터미널 herdr. herdr가 꺼져 있으면 고른 터미널 앱(Ghostty·Terminal)으로 띄운 뒤 옮긴다.
- 고른 값(옮길 곳·터미널 앱·여는 방식)을 기억한다(`herdin.py config`).
- OMO·Grok·agy 세션도 찾는다. 이어 열기 명령은 `{id}` 틀로 도구마다 바꿀 수 있다.
- herdr-core·Herdr 앱에서도 "입력만 해 두기"가 된다(명령을 보여 주고 Enter를 기다리는 대기 화면).

## 0.1.0 — 2026-11-23
- Claude Code·Codex·Paseo 세션을 herdr·herdr-core·Ovis로 옮기는 개인 스킬과 세션 고르기 패널.
