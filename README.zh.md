[English](README.md) | [한국어](README.ko.md) | 中文 | [日本語](README.ja.md) | [Español](README.es.md)

# herdin (허더인)

<p align="center">
  <img src="assets/herdin-hero-01.png" alt="herdin" width="320">
</p>

> **散落各处的 AI 编码会话，一键聚到一处，原样接着用。**

Claude Code 在终端里跑，Codex 在另一个窗口里跑，有的还在 Paseo 应用里跑，会话就这样散落在多个工具里。想把它们集中到 Ovis 或 Herdr 之类的应用里查看，也得逐个找到会话所在的文件夹，再手敲 `--resume <很长的 id>`。`herdin` 帮你代劳这件事。只要说一句"把这个会话发到 Ovis"，当前对话就会在 Ovis 里变成一个标签页；说"把会话们迁到 Ovis"，它会先把最近的会话整理成一张清单，等你勾选后一次性迁移所选的会话。

[快速开始](#快速开始) • [为什么选择 herdin](#为什么选择-herdin) • [工作方式](#工作方式) • [主要功能](#主要功能) • [命令](#命令) • [注意事项](#注意事项) • [系统要求](#系统要求)

---

## 快速开始

### 1. 添加插件市场

```
/plugin marketplace add https://github.com/fivetaku/gptaku_plugins.git
```

### 2. 安装

```
/plugin install herdin
```

### 3. 重启 Claude Code

（新命令和面板需要重启后才会注册。）

### 4. 迁移

```
/herdin here
```

也可以直接用自然语言说：

- "把这个会话发到 Ovis"（韩文示例：이 세션 오비스로 보내줘）
- "我想在 Herdr 应用里接着做刚才的事"（韩文示例：지금 하던 거 Herdr 앱에서 이어서 할래）
- "把最近一周的会话迁到 Ovis"（韩文示例：최근 1주 세션들 오비스로 옮겨줘）
- "把进行中的会话拿到 herdr，用 Ghostty"（韩文示例：진행 중인 세션 herdr로 가져와, Ghostty로）

第一次会询问要迁到哪里（Ovis 应用 · Herdr 应用 · 终端），并记住你的选择，之后不再询问。

---

## 为什么选择 herdin

**会话原件原封不动。** 不会复制或移动对话记录。只是在目标位置以该会话所在的文件夹新建一个标签页，再填入各工具的接续命令（`claude --resume`、`codex resume` 等）。原来的会话既不会被关闭，也不会被删除。

**一次迁一个，也能迁多个。** 只迁当前会话的 `herdin:here`，和按时间范围汇总会话供你挑选的 `herdin:all`，是两个独立的入口。

**不让 AI 替你做判断。** 哪个会话已经结束、哪个重要，AI 不会替你挑。它只展示记录里的事实（最后活动时间、是否正在运行、是否置顶），要迁哪些由你自己勾选。计划任务、子代理、已迁移过的会话这类可以机械判断的情况，会附上理由直接排除。

**避免同一段对话在两处同时运行。** 默认只"输入、不执行"。标签页里会放好待执行的接续命令，需要你先结束原位置的会话，再按 Enter 才会开始。迁过一次的会话会被记录下来，再次迁移时会以"已迁移"为由拦下。

---

## 工作方式

```
多个工具的会话记录（Claude Code · Codex · Paseo · OMO · Grok · agy）
        ↓  只读取
会话候选（文件夹 · 标题 · 最后活动 · 是否运行中）
        ↓  here：当前这一个会话  /  all：选择时间范围 → 在面板·清单中勾选
选择迁移目标（Ovis 应用 · Herdr 应用 · 终端 herdr + Ghostty/Terminal）
        ↓
每个文件夹一个工作区，每个会话一个标签页 → 输入接续命令
```

| 迁移目标 | 打开方式 |
|---|---|
| Ovis 应用 | 通过应用的本地 API 创建工作区和标签页，并输入命令 |
| Herdr 应用 | 用 `herdr-app` 创建空间（space）和标签页。标签页会显示命令，并停在等待 Enter 的待机界面 |
| 终端（herdr） | 在 herdr 会话中创建工作区和标签页。如果 herdr 没有运行，会先用你选的终端应用（Ghostty 或 Terminal）窗口把它启动，再进行迁移 |

---

## 主要功能

| 功能 | 说明 |
|---|---|
| 迁移当前这一个会话 | `herdin:here` 会自行找出当前会话的 id（Claude Code·Paseo 能精确定位，Codex·OMO·Grok·agy 则推测为该文件夹下最近的会话并请你确认） |
| 挑选并迁移多个会话 | `herdin:all` 会在最近 3 天·1 周·2 周·全部中选择时间范围，把该范围内的会话全部勾选好显示在右侧面板，你只需取消不想迁的。在无法绘制面板的环境里，则用清单（.md）来确认 |
| 支持 6 种工具的会话 | Claude Code、Codex、Paseo、OMO、Grok、agy（Antigravity CLI） |
| 记住所选内容 | 保存迁移目标·终端应用·打开方式，之后不再询问 |
| 自定义接续命令 | 可按工具修改命令模板，例如 `commands.claude='claude --dangerously-skip-permissions --resume {id}'` |
| 防止重复 | 目标位置的标签页确实已打开时不会再次打开；标签页被关闭后，下次整理时会重新成为候选 |

---

## 命令

| 命令 | 作用 |
|---|---|
| `/herdin here` | 只迁移当前这一个会话 |
| `/herdin` 或 `/herdin all` | 挑选最近的会话，一次性迁移 |
| `/herdin config` | 查看并修改已保存的默认值 |

### 自然语言触发

- "把这个会话发到 Ovis"、"在 Herdr 应用里接着做刚才的事" → `herdin:here`
  （韩文参考：이 세션 오비스로 보내줘, 지금 하던 거 Herdr 앱에서 이어서）
- "把会话们迁到 Ovis"、"把 paseo 的会话迁到 Herdr 应用"、"把进行中的会话拿到 herdr" → `herdin:all`
  （韩文参考：세션들 오비스로 옮겨줘, paseo 세션들 Herdr 앱으로, 진행 중인 세션 herdr로 가져와）

---

## 注意事项

- 迁移之后如果再次打开原位置（终端·Paseo）的会话，同一段对话会在两处同时运行。迁移完成后，请把原来那边关掉。
- 不会重启正在运行的 Ovis·Herdr 应用·herdr。应用没开时会提示你先打开。只有已关闭的 herdr 会话，才会用你选的终端应用重新启动。
- 迁移记录保存在 `~/.config/herdin/placed.json`，默认值保存在 `~/.config/herdin/config.json`。删除记录文件会让防重复功能失效。
- Codex·OMO·Grok·agy 可能没有能告知当前会话 id 的环境变量，所以 `herdin:here` 在推测为该文件夹最近的会话时，会先问你对不对。

---

## 系统要求

- [Claude Code](https://docs.anthropic.com/claude-code) CLI（面板需在支持 mod 的版本中才会显示）
- macOS，Python 3.9 或更高版本
- 至少一个迁移目标：[Ovis](https://github.com/devswha/ovis) 应用、[Herdr](https://herdr.dev) 应用，或 [herdr](https://herdr.dev)

---

## 许可证

MIT — 参见 [LICENSE](LICENSE)、[DISCLAIMER.md](DISCLAIMER.md)。

---

<div align="center">

**会话原样不动，只换个位置。**

</div>
