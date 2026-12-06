---
name: herdin
description: "Move AI coding sessions into Ovis, the Herdr app, or herdr and resume them there"
argument-hint: "[here | all | config]"
allowed-tools:
  - Bash
  - Read
---

# /herdin Command

Move AI coding sessions (Claude Code, Codex, Paseo, OMO, Grok, agy) into the Ovis app, the Herdr
app, or herdr in a terminal, and resume the same conversation there.

Run the first-run setup once:

```bash
bash "${CLAUDE_PLUGIN_ROOT}/setup/setup.sh" ask autoupdate
```

If that prints `STAR_ASK <lang>`, ask the GitHub-star question once via
AskUserQuestion in the language given, then record the answer with
`setup.sh star yes|no`. Otherwise say nothing about it.

If the output contains a line `AUTOUPDATE_ASK <lang>`: ask the user ONCE with AskUserQuestion, written in the language the user is using in this conversation (fall back to <lang> — ko/ja/en — only if the conversation gives no signal). Question: gptaku-plugins can update itself automatically so you always get fixes without running /plugin manually. Turn on auto-update? Options (2): "Turn on auto-update" / "Not now".
- "Turn on auto-update" → run `bash "${CLAUDE_PLUGIN_ROOT}/setup/setup.sh" autoupdate yes` (prints `AUTOUPDATE_SET <status>`; on `on`/`already` say it is enabled, otherwise say it could not be changed and point to /plugin → Marketplaces → gptaku-plugins → Turn on auto-update).
- "Not now" → run `bash "${CLAUDE_PLUGIN_ROOT}/setup/setup.sh" autoupdate no`.
If both STAR_ASK and AUTOUPDATE_ASK appear, put both questions in ONE AskUserQuestion call (two questions).

## Parse Arguments

| Argument | Action |
|----------|--------|
| `here` | Move only the session you are in now. Follow `${CLAUDE_PLUGIN_ROOT}/skills/here/SKILL.md` — it is the instruction sheet, not reference material. |
| (none) or `all` | Find recent sessions and move the ones the user keeps. Follow `${CLAUDE_PLUGIN_ROOT}/skills/all/SKILL.md`. |
| `config` | Run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/herdin.py" config` and show the saved defaults (where to move, terminal app, how to open) in one line each. To change one, run it again with `--set key=value`. |
| anything else | If it names the current session ("this one", "이 세션", "지금 하던 거"), treat it as `here`; otherwise `all`. A target in the words (Ovis, Herdr app, herdr, Ghostty, Terminal) is passed through as the target. |
