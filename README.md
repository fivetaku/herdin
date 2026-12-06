English | [한국어](README.ko.md) | [中文](README.zh.md) | [日本語](README.ja.md) | [Español](README.es.md)

# herdin (허더인)

<p align="center">
  <img src="assets/herdin-hero-01.png" alt="herdin" width="320">
</p>

> **Round up your scattered AI coding sessions into one place and keep working right where you left off.**

You run Claude Code in a terminal, Codex in another window, and some sessions in the Paseo app, so your sessions end up spread across several harnesses. Even if you want to gather them in an app like Ovis or Herdr, you have to go to each session's folder and type `--resume <long id>` by hand. `herdin` does that for you. Say "send this session to Ovis" and the current conversation shows up as a tab in Ovis. Say "move my sessions to Ovis" and it shows your recent sessions in a summary table, then moves only the ones you pick, all at once.

[Quick Start](#quick-start) • [Why herdin](#why-herdin) • [How It Works](#how-it-works) • [Features](#features) • [Commands](#commands) • [Good to Know](#good-to-know) • [Requirements](#requirements)

---

## Quick Start

### 1. Add the marketplace

```
/plugin marketplace add https://github.com/fivetaku/gptaku_plugins.git
```

### 2. Install

```
/plugin install herdin
```

### 3. Restart Claude Code

(New commands and the panel only register after a restart.)

### 4. Move a session

```
/herdin here
```

You can also just say it:

- "Send this session to Ovis" (이 세션 오비스로 보내줘)
- "I want to continue what I'm doing in the Herdr app" (지금 하던 거 Herdr 앱에서 이어서 할래)
- "Move my sessions from the last week to Ovis" (최근 1주 세션들 오비스로 옮겨줘)
- "Bring my in-progress sessions into herdr, using Ghostty" (진행 중인 세션 herdr로 가져와, Ghostty로)

The first time, it asks where to move them (Ovis app, Herdr app, or terminal), then remembers your answer and doesn't ask again.

---

## Why herdin

**Your original sessions stay untouched.** It does not copy or move conversation history. It only creates a tab at the destination in that session's folder and types in each tool's resume command (`claude --resume`, `codex resume`, and so on). The original session is never closed or deleted.

**One at a time or many at once.** `herdin:here` moves just the session you are using right now, and `herdin:all` gathers the sessions within a time range for you to pick from.

**AI does not make the call for you.** AI does not decide which sessions are finished or important. It only shows facts from the records (last activity, whether it is running, pinned or not), and you check what to move. Only things that can be filtered mechanically, such as scheduled runs, sub-agents, and sessions you already moved, are left out, each with a stated reason.

**The same conversation never runs in two places.** By default it only types the command in without running it. The resume command waits in the tab, and it starts only after you end the session at the original location and press Enter. Once a session is moved, it is recorded, and trying to move it again is blocked as "already moved".

---

## How It Works

```
Session records from several harnesses (Claude Code · Codex · Paseo · OMO · Grok · agy)
        ↓  read-only
Session candidates (folder · title · last activity · running or not)
        ↓  here: the current session  /  all: pick a time range → check in the panel or summary table
Choose a destination (Ovis app · Herdr app · terminal herdr + Ghostty/Terminal)
        ↓
One workspace per folder, one tab per session → type the resume command
```

| Destination | How it opens |
|---|---|
| Ovis app | Creates workspaces and tabs through the app's local API and types in the command |
| Herdr app | Creates a space and tabs with `herdr-app`. Each tab shows the command and a waiting screen that holds for Enter |
| Terminal (herdr) | Creates workspaces and tabs in a herdr session. If herdr is off, it launches it in the terminal app you chose (Ghostty or Terminal) and then moves the sessions |

---

## Features

| Feature | Description |
|---|---|
| Move the current session | `herdin:here` finds the current session's id on its own (exact for Claude Code and Paseo; for Codex, OMO, Grok, and agy it infers the most recent session in this folder and asks you to confirm) |
| Pick and move many sessions | `herdin:all` shows the sessions in the range you choose (last 3 days, 1 week, 2 weeks, or all) in the right-hand panel with everything checked, and you only uncheck what to leave out. Where the panel cannot be drawn, you confirm in a summary table (.md) |
| Sessions from 6 tools | Claude Code, Codex, Paseo, OMO, Grok, agy (Antigravity CLI) |
| Remembers your choices | Saves the destination, terminal app, and how to open, so it stops asking |
| Change the resume command | You can change the per-tool command template, for example `commands.claude='claude --dangerously-skip-permissions --resume {id}'` |
| Duplicate prevention | If a tab is actually open at the destination, it does not open it again; close the tab and the session becomes a candidate again at the next sweep |

---

## Commands

| Command | What it does |
|---|---|
| `/herdin here` | Moves only the current session |
| `/herdin` or `/herdin all` | Picks recent sessions and moves them all at once |
| `/herdin config` | Shows and changes the saved defaults |

### Natural-language triggers

- "Send this session to Ovis", "Continue what I'm doing in the Herdr app" (이 세션 오비스로 보내줘, 지금 하던 거 Herdr 앱에서 이어서) → `herdin:here`
- "Move my sessions to Ovis", "Paseo sessions to the Herdr app", "Bring my in-progress sessions into herdr" (세션들 오비스로 옮겨줘, paseo 세션들 Herdr 앱으로, 진행 중인 세션 herdr로 가져와) → `herdin:all`

---

## Good to Know

- If you reopen the session at its original place (terminal or Paseo) after moving it, the same conversation runs in two places at once. After moving, close the original side.
- It never restarts a running Ovis, Herdr app, or herdr. If an app is off, it tells you to turn it on. Only a herdr session that is off is launched fresh in the terminal app you chose.
- The record of moved sessions lives in `~/.config/herdin/placed.json`, and the defaults live in `~/.config/herdin/config.json`. If you delete the record file, duplicate prevention is lost.
- Codex, OMO, Grok, and agy may not have an environment variable that reports the current session id, so when `herdin:here` infers the most recent session in this folder, it asks whether that is correct first.

---

## Requirements

- [Claude Code](https://docs.anthropic.com/claude-code) CLI (the panel appears in builds that support mods)
- macOS, Python 3.9 or later
- At least one destination: the [Ovis](https://github.com/devswha/ovis) app, the [Herdr](https://herdr.dev) app, or [herdr](https://herdr.dev)

---

## License

MIT. See [LICENSE](LICENSE) and [DISCLAIMER.md](DISCLAIMER.md).

---

<div align="center">

**Sessions stay put; only their seat changes.**

</div>
