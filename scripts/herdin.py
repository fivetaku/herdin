#!/usr/bin/env python3
"""herdin — 이 컴퓨터의 AI 코딩 세션을 찾아 herdr / herdr-core / Ovis로 옮긴다.

  herdin.py envs                                   설치된 AI 도구와 옮길 수 있는 대상
  herdin.py review --stats [--target T]            기간(3일·1주·2주·전부)별 후보 개수
  herdin.py review --days N [--target T]           정리표(.md) 생성 — 사용자가 [x]로 고른다
  herdin.py apply --review X.md --target T [--start now|later] [--dry-run]
  herdin.py scan [--hours 48] [--all]              후보 세션 원자료 (JSON)
  herdin.py apply --plan plan.json [--dry-run]     JSON 계획(force_live·again 같은 강제 옵션은 여기서만)

plan.json:
  {"target": "herdr" | "herdr:<session>" | "hc" | "hc:<core>" | "ovis",
   "sessions": [{"id": "<세션 id>", "title": "<탭 제목>"}]}

세션 원본은 옮기지 않는다. 대상 터미널에서 `claude --resume <id>` /
`codex resume <id>`를 실행해 같은 세션을 이어 갈 뿐이다.
"""
import argparse, datetime, fcntl, json, os, re, shlex, sqlite3, subprocess, sys, tempfile, time, urllib.error, urllib.request
from pathlib import Path

HOME = Path.home()
CLAUDE = Path(os.environ.get("CLAUDE_CONFIG_DIR", HOME / ".claude"))
CODEX = Path(os.environ.get("CODEX_HOME", HOME / ".codex"))
PASEO = Path(os.environ.get("PASEO_HOME", HOME / ".paseo"))
ORCA = HOME / ".orca"
OVIS_DESKTOP = HOME / "Library/Application Support/Ovis/desktop.json"
CONF_DIR = Path(os.environ.get("HERDIN_HOME", HOME / ".config/herdin"))
STATE = CONF_DIR / "placed.json"
HIDDEN = CONF_DIR / "hidden.json"   # 사용자가 '버림'으로 고른 세션 id — 다음 정리부터 '버림' 칸으로 간다
TMP_PREFIXES = ("/tmp/", "/private/tmp/", "/private/var/folders/", "/var/folders/")
# 에이전트별 이어 열기 명령 틀. {id} 자리에 세션 id가 들어간다. config.json의 "commands"로 바꾼다
DEFAULT_CMDS = {"claude": "claude --resume {id}", "codex": "codex resume {id}", "omo": "omo --session {id}",
                "grok": "grok --resume {id}", "agy": "agy --conversation {id}"}
LEGACY_SUFFIX = {"claude": " --resume {id}", "codex": " resume {id}"}   # {id} 없는 옛 설정값(예: "myclaude")에 붙인다
TERMINALS = {"ghostty": ("Ghostty", "/Applications/Ghostty.app"), "terminal": ("Terminal", "/System/Applications/Utilities/Terminal.app")}
DEFAULTS = {"target": "ovis", "terminal": "ghostty", "start": "later"}
WINDOW_HOURS = 24 * 60   # review·apply가 읽는 범위. 핀 고정·실행 중 세션은 이 범위와 관계없이 포함


def canon(path):
    return os.path.realpath(path) if path else path


def parse_ts(v):
    try:
        return datetime.datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp()
    except Exception:
        return 0


def which(name):
    for d in os.environ.get("PATH", "").split(":") + [str(HOME / ".local/bin"), "/opt/homebrew/bin"]:
        p = Path(d) / name
        if p.is_file() and os.access(p, os.X_OK):
            return str(p)
    return None


def run(argv, env=None, timeout=20):
    e = dict(os.environ, **(env or {}))
    r = subprocess.run(argv, capture_output=True, text=True, env=e, timeout=timeout)
    return r.returncode, r.stdout, r.stderr


def jrun(argv, env=None):
    rc, out, err = run(argv, env)
    if rc != 0:
        raise RuntimeError(f"{' '.join(argv[:4])} 실패: {(err or out).strip()[:300]}")
    return json.loads(out)


def alive(pid):
    try:
        os.kill(int(pid), 0)
        return True
    except (ProcessLookupError, ValueError, TypeError):
        return False
    except PermissionError:
        return True


def config():
    try:
        d = json.loads((CONF_DIR / "config.json").read_text())
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def cmds():
    c = dict(DEFAULT_CMDS)
    for k, v in (config().get("commands") or {}).items():
        if isinstance(v, str) and v.strip():
            c[k] = v if "{id}" in v else v + LEGACY_SUFFIX.get(k, " {id}")
    return c


def defaults():
    d = dict(DEFAULTS)
    d.update({k: v for k, v in (config().get("defaults") or {}).items() if k in DEFAULTS and v})
    return d


def cmd_config(a):
    conf = config()
    for kv in a.set or []:
        k, _, v = kv.partition("=")
        if k in DEFAULTS:
            if k == "start" and v not in ("now", "later"):
                raise SystemExit("start는 now 또는 later")
            if k == "terminal" and v not in TERMINALS:
                raise SystemExit(f"terminal은 {', '.join(TERMINALS)} 중 하나")
            conf.setdefault("defaults", {})[k] = v
        elif k.startswith("commands."):
            conf.setdefault("commands", {})[k.split(".", 1)[1]] = v
        else:
            raise SystemExit(f"모르는 키: {k} (target·terminal·start·commands.<에이전트>)")
    if a.set:
        CONF_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
        tmp = CONF_DIR / "config.json.tmp"
        tmp.write_text(json.dumps(conf, ensure_ascii=False, indent=1))
        os.replace(tmp, CONF_DIR / "config.json")
    print(json.dumps({"defaults": defaults(), "commands": cmds(), "file": str(CONF_DIR / "config.json")}, ensure_ascii=False, indent=1))


def terminal_ok(name):
    t = TERMINALS.get(name)
    return bool(t) and (Path(t[1]).exists() or (HOME / "Applications" / Path(t[1]).name).exists())


def open_terminal(name, cmdline):
    # 고른 터미널 앱에 새 창을 열고 cmdline을 실행한다(macOS)
    if not terminal_ok(name):
        raise RuntimeError(f"터미널 앱 '{name}'이 이 컴퓨터에 없다")
    if name == "ghostty":
        rc, out, err = run(["open", "-na", "Ghostty", "--args", "-e", "zsh", "-lic", cmdline])
    else:
        esc = cmdline.replace("\\", "\\\\").replace('"', '\\"')
        rc, out, err = run(["osascript", "-e", f'tell application "Terminal" to do script "{esc}"', "-e", 'tell application "Terminal" to activate'])
    if rc != 0:
        raise RuntimeError(f"{TERMINALS[name][0]} 창을 열지 못했다: {(err or out)[:200]}")


def wait_cmd(cmd):
    # '입력만 해 두기'를 명령 입력을 못 받는 곳(herdr-core·Herdr 앱)에서 흉내 낸다: 명령을 보여 주고 Enter를 기다린 뒤 실행
    script = 'printf "\\n  %s\\n\\n  Enter를 누르면 이어서 엽니다 (Ctrl+C: 셸만 열기) " "$1"; if read _; then exec zsh -ic "$1"; else exec zsh -i; fi'
    return ["sh", "-c", script, "herdin", cmd]


# 에이전트·시험이 띄운 세션을 거르는 규칙. config.json의 "exclude"로 바꾼다(경로는 부분 문자열, 제목은 정규식)
DEFAULT_EXCLUDE = {"paths": ["/e2e/", "/sandbox/"], "titles": [r"^\[desk ", r"^test$"]}


def exclude_rules():
    r = dict(DEFAULT_EXCLUDE)
    try:
        r.update(json.loads((CONF_DIR / "config.json").read_text()).get("exclude", {}))
    except Exception:
        pass
    return r


def excluded_by_rule(s, rules):
    cwd = s.get("cwd") or ""
    for frag in rules.get("paths", []):
        if frag and frag in cwd:
            return f"시험 폴더({frag.strip('/')})"
    title = s.get("title") or s.get("first") or ""
    for pat in rules.get("titles", []):
        try:
            if re.search(pat, title):
                return "시험·에이전트 실행 제목"
        except re.error:
            continue
    return None


# 대상에 지금 실제로 열려 있는 터미널 주소. 기록(placed.json)만 믿으면 닫은 탭도 '이미 옮김'으로 남는다.
# 확인할 수 없으면 None(그때는 기록을 믿는다)
def live_addresses(key):
    try:
        name, _, arg = key.partition(":")
        if name == "ovis":
            core = ovis_state().get("core")
            if not core:
                return None
            d = jrun(["herdr-core", "ls", "--json"], {"HC_SESSION": core})
            return {t["address"] for t in d.get("terminals", [])}
        if name == "hc":
            env = None if arg in ("", "default") else {"HC_SESSION": arg}
            d = jrun(["herdr-core", "ls", "--json"], env)
            return {t["address"] for t in d.get("terminals", [])}
        if name == "herdr-app":
            d = jrun(["herdr-app", "ls"])
            return {t["terminal"] for sp in d.get("spaces", []) for tb in sp.get("tabs", []) for t in tb.get("terminals", [])}
        if name == "herdr":
            pre = ["herdr"] + ([] if arg in ("", "default") else ["--session", arg])
            d = jrun(pre + ["pane", "list"])
            return {p["pane_id"] for p in d["result"]["panes"]}
    except Exception:
        return None
    return None


def still_open(pl, key):
    """그 대상에 옮긴 세션 중 탭이 아직 열려 있는 세션 id. 닫힌 것은 기록에서 지운다."""
    ent = pl.get(key, {}).get("sessions", {})
    live = live_addresses(key)
    if live is None:
        return set(ent)
    keep = {sid for sid, w in ent.items() if (w.get("pane") or w.get("terminal")) in live}
    for sid in set(ent) - keep:
        ent.pop(sid, None)
    return keep


def whosup_url():
    for port in range(4790, 4800):
        try:
            st, h = http(port, "GET", "/api/health", timeout=1)
            if st == 200 and (h or {}).get("app") == "whosup":
                return f"http://127.0.0.1:{port}/"
        except Exception:
            continue
    return None


def cmd_whosup(_):
    print(json.dumps({"url": whosup_url()}))


def short(s, n=70):
    s = " ".join(str(s or "").split())
    return s[:n]


# ── 환경 감지 ────────────────────────────────────────────────────────
def ovis_port():
    try:
        return int(json.loads(OVIS_DESKTOP.read_text())["port"])
    except Exception:
        return None


def http(port, method, path, body=None, timeout=8):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=data, method=method,
                                 headers={"content-type": "application/json", "accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"null")
        except Exception:
            return e.code, None


def ovis_state():
    port = ovis_port()
    if not port:
        return {"installed": Path("/Applications/Ovis.app").exists() or (HOME / "Applications/Ovis.app").exists(), "running": False}
    try:
        st, h = http(port, "GET", "/api/health", timeout=3)
    except Exception:
        return {"installed": True, "running": False, "port": port}
    a = (h or {}).get("auth") or {}
    drive = (a.get("required") is False or a.get("authenticated") is True) and a.get("role") == "drive"
    return {"installed": True, "running": st == 200, "port": port, "drivable": drive,
            "version": (h or {}).get("version"), "core": ((h or {}).get("herdr_core") or {}).get("session")}


def herdr_state(session=None):
    if not which("herdr"):
        return {"installed": False}
    pre = ["herdr"] + (["--session", session] if session else [])
    rc, out, _ = run(pre + ["workspace", "list"], timeout=5)
    return {"installed": True, "running": rc == 0}


def hc_state(core=None):
    if not which("herdr-core"):
        return {"installed": False}
    env = {"HC_SESSION": core} if core else None
    rc, out, _ = run(["herdr-core", "server", "status", "--json"], env, timeout=5)
    try:
        d = json.loads(out)
        return {"installed": True, "running": bool(d.get("pid")), "core": (d.get("core") or {}).get("name"), "live": d.get("live")}
    except Exception:
        return {"installed": True, "running": False}


def cmd_envs(_):
    ov = ovis_state()
    hc_default = hc_state()
    sources = {
        "claude-code": {"found": (CLAUDE / "projects").is_dir(), "path": str(CLAUDE / "projects")},
        "codex": {"found": (CODEX / "state_5.sqlite").exists() or (CODEX / "sessions").is_dir(), "path": str(CODEX)},
        "paseo": {"found": (PASEO / "agents").is_dir(), "path": str(PASEO / "agents")},
        "orca": {"found": ORCA.is_dir(), "path": str(ORCA),
                 "note": "Orca가 띄운 claude·codex 세션은 각자의 기록에 남으므로 claude-code·codex 스캔에 포함된다"},
    }
    targets = []
    if which("herdr"):
        rc, out, _ = run(["herdr", "session", "list"], timeout=5)
        for line in out.splitlines()[1:]:
            parts = line.split()
            if len(parts) >= 2:
                name, status = parts[0], parts[1]
                targets.append({"target": "herdr" if name == "default" else f"herdr:{name}",
                                "ready": status == "running",
                                "note": f"herdr 세션 '{name}' ({status}) — 꺼져 있으면 `herdr{'' if name == 'default' else ' --session ' + name}`로 먼저 띄운다"})
    if hc_default["installed"]:
        targets.append({"target": "hc", "ready": True,
                        "note": "herdr-core 기본 코어 (꺼져 있으면 첫 실행에서 켜진다). Ovis가 켜져 있으면 Ovis 코어는 'hc:ovis'로도 닿는다"})
    if ov.get("installed"):
        targets.append({"target": "ovis", "ready": bool(ov.get("running") and ov.get("drivable")),
                        "note": f"Ovis 앱 (core={ov.get('core')}, port={ov.get('port')})" if ov.get("running") else "Ovis 앱이 꺼져 있음 — 앱을 켜면 사용 가능"})
    ha = herdr_app_state()
    if ha.get("installed"):
        targets.append({"target": "herdr-app", "ready": bool(ha.get("running")),
                        "note": "Herdr 앱 창 (폴더마다 공간, 세션마다 탭)" if ha.get("running") else "Herdr 앱이 꺼져 있음 — 앱을 켜면 사용 가능"})
    for k, fn in (("omo", "omo"), ("grok", "grok"), ("agy", "agy")):
        sources[k] = {"found": bool(which(fn))}
    terminals = [k for k in TERMINALS if terminal_ok(k)]
    herdr_on = bool(which("herdr"))
    # 사람에게 묻는 순서(후즈업 설치기와 같다): 데스크톱 앱인가 터미널인가 → 앱이면 어느 앱 / 터미널이면 어느 터미널 앱
    apps = [t for t in ("ovis", "herdr-app") if any(x["target"] == t for x in targets)]
    choices = {"app": [{"target": t, "ready": next(x["ready"] for x in targets if x["target"] == t)} for t in apps],
               "terminal": {"available": herdr_on, "herdr_sessions": [x["target"] for x in targets if x["target"].startswith("herdr") and x["target"] != "herdr-app"],
                            "terminal_apps": terminals}}
    print(json.dumps({"sources": sources, "targets": targets, "choices": choices, "defaults": defaults(),
                      "ovis": ov, "commands": cmds()}, ensure_ascii=False, indent=2))


# ── 세션 수집 ────────────────────────────────────────────────────────
def claude_live():
    live = {}
    d = CLAUDE / "sessions"
    if d.is_dir():
        for f in d.glob("*.json"):
            try:
                j = json.loads(f.read_text())
            except Exception:
                continue
            if j.get("sessionId") and alive(j.get("pid")):
                live[j["sessionId"]] = j
    return live


def read_claude(path):
    cwd = entry = first = None
    side = False
    with open(path, "rb") as h:
        head = h.read(300_000).decode("utf-8", "ignore").splitlines()
    for line in head:
        try:
            d = json.loads(line)
        except Exception:
            continue
        cwd = cwd or d.get("cwd")
        entry = entry or d.get("entrypoint")
        side = side or bool(d.get("isSidechain"))
        if first is None and d.get("type") == "user":
            c = (d.get("message") or {}).get("content", "")
            if isinstance(c, list):
                c = " ".join(x.get("text", "") for x in c if isinstance(x, dict))
            c = " ".join(str(c).split())
            if c and not c.startswith(("<", "Caveat:", "Base directory for this skill")):
                first = c
        if cwd and entry and first:
            break
    title = None
    size = os.path.getsize(path)
    with open(path, "rb") as h:
        h.seek(max(0, size - 200_000))
        for line in h.read().decode("utf-8", "ignore").splitlines():
            if '"custom-title"' in line or '"ai-title"' in line:
                try:
                    d = json.loads(line)
                    title = d.get("customTitle") or d.get("aiTitle") or d.get("title") or title
                except Exception:
                    pass
    return cwd, entry, first, side, title


def scan_claude(cutoff, live, include_all):
    out = []
    root = CLAUDE / "projects"
    if not root.is_dir():
        return out
    for proj in os.scandir(root):
        if not proj.is_dir():
            continue
        for f in os.scandir(proj.path):
            if not f.name.endswith(".jsonl"):
                continue
            sid = f.name[:-6]
            mt = f.stat().st_mtime
            if mt < cutoff and sid not in live:
                continue
            cwd, entry, first, side, title = read_claude(f.path)
            skip = None
            if side:
                skip = "subagent"
            elif cwd and cwd.startswith(str(HOME / ".claude-mem")):
                skip = "claude-mem observer"
            elif entry and entry.startswith("sdk") and sid not in live:
                skip = f"headless({entry})"
            elif not first:
                skip = "no user message"
            if skip and not include_all:
                continue
            l = live.get(sid)
            out.append({"id": sid, "kind": "claude", "origin": ["claude-code"], "cwd": cwd,
                        "updated": int(mt), "title": title, "first": short(first),
                        "live": bool(l), "live_name": (l or {}).get("name"), "skip": skip})
    return out


def scan_codex(cutoff, include_all):
    db = CODEX / "state_5.sqlite"
    out = []
    if not db.exists():
        return out
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    rows = con.execute("select id, cwd, title, name, first_user_message, source, originator, archived, "
                       "updated_at, rollout_path from threads where updated_at >= ?", (int(cutoff),)).fetchall()
    con.close()
    now = time.time()
    for tid, cwd, title, name, first, source, orig, archived, upd, rollout in rows:
        skip = None
        if archived:
            skip = "archived"
        elif source not in ("cli", "vscode"):
            skip = f"source={source[:30]}"
        if skip and not include_all:
            continue
        try:
            mt = os.path.getmtime(rollout)
        except Exception:
            mt = upd
        out.append({"id": tid, "kind": "codex", "origin": [f"codex({orig or source})"], "cwd": cwd,
                    "updated": int(mt), "title": name or None, "first": short(first or title),
                    "live": now - mt < 120, "live_guess": True, "skip": skip})
    return out


def paseo_pins():
    try:
        return json.loads((PASEO / "pin-sync-state.json").read_text()).get("pinned", {})
    except Exception:
        return {}


def scan_paseo(cutoff):
    out = []
    pins = paseo_pins()
    root = PASEO / "agents"
    if not root.is_dir():
        return out
    for f in root.glob("*/*.json"):
        try:
            a = json.loads(f.read_text())
        except Exception:
            continue
        if a.get("archivedAt"):
            continue
        p = a.get("persistence") or {}
        sid = p.get("nativeHandle") or p.get("sessionId")
        inner = (p.get("metadata") or {}).get("provider") or a.get("provider")
        kind = "claude" if inner == "claude" else "codex" if inner == "codex" else None
        upd = a.get("updatedAt") or a.get("lastActivityAt") or ""
        ts = parse_ts(upd)
        running = a.get("lastStatus") == "running"
        pinned = a.get("workspaceId") in pins
        if ts < cutoff and not running and not pinned:
            continue
        out.append({"id": sid, "kind": kind, "origin": [f"paseo({a.get('provider')})"], "cwd": a.get("cwd"),
                    "updated": int(ts), "title": a.get("title"), "first": None, "live": running,
                    "paseo_agent": a.get("id"), "pinned": pinned, "paseo_status": a.get("lastStatus"),
                    "workspace": a.get("workspaceId"), "attention": bool(a.get("requiresAttention")),
                    "schedule": (a.get("labels") or {}).get("paseo.schedule-id"),
                    "parent": (a.get("labels") or {}).get("paseo.parent-agent-id"), "skip": None if kind and sid else f"resume 미지원 provider={inner}"})
    return out


def scan_extra(cutoff, include_all):
    # OMO·Grok·agy 기록(scripts/extra_agents.py). 읽기 실패는 그 도구만 건너뛴다
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import extra_agents
        return extra_agents.scan_extra(cutoff, include_all)
    except Exception:
        return []


def collect(hours, include_all):
    cutoff = time.time() - hours * 3600
    live = claude_live()
    merged = {}
    for s in scan_claude(cutoff, live, include_all) + scan_codex(cutoff, include_all) + scan_extra(cutoff, include_all) + scan_paseo(cutoff):
        if not s["id"]:
            continue
        m = merged.get(s["id"])
        if not m:
            merged[s["id"]] = s
            continue
        m["origin"] = sorted(set(m["origin"] + s["origin"]))
        m["live"] = m["live"] or s["live"]
        m["title"] = m["title"] or s["title"]
        m["first"] = m["first"] or s["first"]
        m["cwd"] = m["cwd"] or s["cwd"]
        m["kind"] = m["kind"] or s["kind"]
        m["updated"] = max(m["updated"], s["updated"])
        if s.get("paseo_agent"):
            m["paseo_agent"] = s["paseo_agent"]
            m["pinned"] = s.get("pinned", False)
            for k in ("paseo_status", "workspace", "attention", "schedule", "parent"):
                m[k] = s.get(k)
        if m.get("skip") and not s.get("skip"):
            m["skip"] = None   # Paseo가 띄운 세션은 claude 쪽에서 headless로 보이지만 진짜 대화다
    me = os.environ.get("CLAUDE_CODE_SESSION_ID")
    rows = sorted(merged.values(), key=lambda s: (not s.get("pinned"), -s["updated"]))
    for s in rows:
        s["this_session"] = s["id"] == me
        s["cwd"] = canon(s["cwd"])
        if not s["cwd"]:
            s["skip"] = s.get("skip") or "cwd 없음"
        elif not Path(s["cwd"]).is_dir():
            s["skip"] = s.get("skip") or "cwd 없음"
        elif s["cwd"] and s["cwd"].startswith(TMP_PREFIXES):
            s["skip"] = s.get("skip") or "임시 폴더"
    return rows


def placed():
    if not STATE.exists():
        return {}
    try:
        d = json.loads(STATE.read_text())
        assert isinstance(d, dict)
        return d
    except Exception:
        raise SystemExit(json.dumps({"status": "ERROR", "why": f"{STATE}가 손상돼 중복 방지를 할 수 없다 — 파일을 확인하거나 {STATE}.bak로 되돌린 뒤 다시 실행"}, ensure_ascii=False))


def save_placed(pl):
    CONF_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    if STATE.exists():
        STATE.with_suffix(".json.bak").write_bytes(STATE.read_bytes())
    tmp = STATE.with_suffix(".json.tmp")
    with open(tmp, "w") as h:
        json.dump(pl, h, ensure_ascii=False, indent=1)
        h.flush()
        os.fsync(h.fileno())
    os.chmod(tmp, 0o600)
    os.replace(tmp, STATE)


def cmd_scan(a):
    rows = collect(a.hours, a.all)
    pl = placed()
    for s in rows:
        s["placed"] = sorted(t for t, m in pl.items() if s["id"] in m.get("sessions", {}))
    if not a.all:
        rows = [s for s in rows if not s.get("skip")]
    for s in rows:
        s["updated_at"] = time.strftime("%m-%d %H:%M", time.localtime(s["updated"]))
    print(json.dumps(rows, ensure_ascii=False, indent=1))


# ── 옮기기 ──────────────────────────────────────────────────────────
def resume_cmd(s):
    tpl = cmds().get(s["kind"])
    if not tpl:
        raise RuntimeError(f"resume 방법을 모름: {s['kind']}")
    return tpl.replace("{id}", shlex.quote(s["id"]))


class Herdr:
    # 워크스페이스는 폴더 이름이 아니라 실제 경로(cwd)로 묶는다. 같은 이름의 다른 폴더가 한 워크스페이스에 섞이지 않게
    # cwd→workspace_id를 상태 파일에 두고, 서버에 아직 있는 id만 다시 쓴다.
    def __init__(self, session, saved, terminal=None, dry=False):
        self.pre = ["herdr"] + (["--session", session] if session else [])
        self.key = "herdr:" + (session or "default")
        if not herdr_state(session)["running"]:
            launch = "herdr" + (" --session " + shlex.quote(session) if session else "")
            if not terminal or dry:
                raise RuntimeError(f"herdr 세션 '{session or 'default'}'이 꺼져 있다 — "
                                   + (f"{TERMINALS.get(terminal, ('',))[0]} 창으로 띄운 뒤 옮긴다(미리 보기라 띄우지 않음)" if terminal else f"--terminal을 주거나 `{launch}`를 먼저 띄운다"))
            open_terminal(terminal, launch)
            for _ in range(30):
                time.sleep(0.5)
                if herdr_state(session)["running"]:
                    break
            else:
                raise RuntimeError(f"{TERMINALS[terminal][0]} 창에서 herdr가 15초 안에 뜨지 않았다")
        live_ids = {w["workspace_id"] for w in jrun(self.pre + ["workspace", "list"])["result"]["workspaces"]}
        self.ws = {c: w for c, w in (saved or {}).items() if w in live_ids}

    def place(self, s, title, project, start):
        cmd = resume_cmd(s)
        wid = self.ws.get(s["cwd"])
        if wid:
            r = jrun(self.pre + ["tab", "create", "--workspace", wid, "--cwd", s["cwd"], "--label", title, "--no-focus"])["result"]
        else:
            r = jrun(self.pre + ["workspace", "create", "--cwd", s["cwd"], "--label", project, "--no-focus"])["result"]
            wid = self.ws[s["cwd"]] = r["workspace"]["workspace_id"]
            rc, out, err = run(self.pre + ["tab", "rename", r["tab"]["tab_id"], title])
            if rc != 0:
                raise RuntimeError(f"탭 이름 바꾸기 실패(워크스페이스 {wid}는 만들어짐): {(err or out)[:200]}")
        pane = r["root_pane"]["pane_id"]
        time.sleep(0.8)
        argv = ["pane", "run", pane, cmd] if start == "now" else ["pane", "send-text", pane, cmd]
        rc, out, err = run(self.pre + argv)
        if rc != 0:
            raise RuntimeError(f"명령 입력 실패(pane {pane}는 만들어짐): {(err or out)[:200]}")
        return {"pane": pane, "workspace": wid}


def hc_argv(cmd):
    # hc는 셸 없이 바로 실행한다. 첫 낱말이 PATH의 실행 파일이 아니면(예: zsh 함수) 대화형 zsh로 감싼다.
    argv = shlex.split(cmd)
    return argv if which(argv[0]) else ["zsh", "-ic", cmd]


class HC:
    def __init__(self, core, saved=None):
        if not which("herdr-core"):
            raise RuntimeError("herdr-core(hc)가 없다")
        self.env = {"HC_SESSION": core} if core else None
        # 코어는 HC_SESSION 이름으로 갈린다(server status의 core.name은 컴퓨터 이름이라 키로 쓰지 않는다).
        self.key = hc_key(core)

    def existing(self, sid):
        d = jrun(["herdr-core", "ls", "--all", "--json", "--label", f"sid={sid}"], self.env)
        return [t["address"] for t in d.get("terminals", [])]

    def place(self, s, title, project, start):
        ex = self.existing(s["id"])
        if ex:
            return {"terminal": ex[0], "already": True}
        argv = ["herdr-core", "run", "--bg", "--json", "--no-parent", "--outlive-parent", "--keep",
                "--cwd", s["cwd"], "--label", f"sid={s['id']}", "--label", f"project={project}",
                "--label", f"title={title}", "--label", f"origin={','.join(s['origin'])}",
                "--"] + (hc_argv(resume_cmd(s)) if start == "now" else wait_cmd(resume_cmd(s)))
        d = jrun(argv, self.env)
        return {"terminal": d.get("address") or d.get("terminal", {}).get("address") or d}


def herdr_app_state():
    if not which("herdr-app"):
        return {"installed": Path("/Applications/Herdr.app").exists() or (HOME / "Applications/Herdr.app").exists(), "running": False}
    rc, out, _ = run(["herdr-app", "status"], timeout=5)
    return {"installed": True, "running": rc == 0 and out.strip().startswith("{")}


class HerdrApp:
    # Herdr 데스크톱 앱 창. 폴더마다 공간(space), 세션마다 탭. 터미널은 앱의 herdr-core에서 돈다
    def __init__(self, saved=None):
        if not which("herdr-app"):
            raise RuntimeError("herdr-app 명령이 없다 — Herdr 앱을 설치·한 번 실행한다")
        if not herdr_app_state()["running"]:
            raise RuntimeError("Herdr 앱이 꺼져 있다 — 앱을 켠 뒤 다시 실행")
        self.key = "herdr-app"
        live = {sp["id"] for sp in jrun(["herdr-app", "ls"]).get("spaces", [])}
        self.ws = {c: w for c, w in (saved or {}).items() if w in live}

    def place(self, s, title, project, start):
        argv = json.dumps(hc_argv(resume_cmd(s)) if start == "now" else wait_cmd(resume_cmd(s)))
        wid = self.ws.get(s["cwd"])
        if wid:
            r = jrun(["herdr-app", "do", "tab.new", "--space", wid, "--name", title, "--folder", s["cwd"], "--argv", argv, "--focus", "false"])
        else:
            r = jrun(["herdr-app", "do", "space.new", "--name", project, "--folder", s["cwd"], "--tab", title, "--argv", argv, "--focus", "false"])
        if not r.get("terminal"):
            raise RuntimeError(f"Herdr 앱이 탭을 만들지 못했다: {str(r)[:200]}")
        self.ws[s["cwd"]] = r.get("space") or wid
        return {"terminal": r["terminal"], "tab": r.get("tab"), "workspace": self.ws[s["cwd"]]}


class Ovis:
    def __init__(self, saved=None):
        st = ovis_state()
        if not st.get("running"):
            raise RuntimeError("Ovis 앱이 꺼져 있다 — 앱을 켠 뒤 다시 실행")
        if not st.get("drivable"):
            raise RuntimeError("Ovis 서버가 토큰 없이는 조작을 받지 않는다")
        self.port, self.key = st["port"], "ovis"
        self.ws = dict(saved or {})

    def place(self, s, title, project, start):
        body = {"cwd": s["cwd"], "label": title[:80]}
        res = None
        wid = self.ws.get(s["cwd"])
        if wid:
            st, res = http(self.port, "POST", "/api/tab/create", dict(body, workspace_id=wid), timeout=20)
            if st == 404:
                res = None
            elif st != 200:
                raise RuntimeError(f"tab/create {st}: {res}")
        if res is None:
            st, res = http(self.port, "POST", "/api/workspace/create", {"cwd": s["cwd"], "label": project}, timeout=20)
            if st != 200:
                raise RuntimeError(f"workspace/create {st}: {res}")
            if res.get("workspace_id"):
                self.ws[s["cwd"]] = res["workspace_id"]
        pane = res["pane_id"]
        time.sleep(1.2)   # 셸 프롬프트가 뜨기 전 입력은 흘려진다
        st, r = http(self.port, "POST", "/api/pane/input", {"pane_id": pane, "text": resume_cmd(s) + ("\r" if start == "now" else "")})
        if st != 200 or not (r or {}).get("ok"):
            raise RuntimeError(f"명령 입력 실패(pane {pane}는 만들어짐) {st}: {r}")
        return {"pane": pane, "workspace": res.get("workspace_id"),
                "url": f"http://127.0.0.1:{self.port}/?pane={pane}&view=terminal"}


def backend(target, pl, terminal=None, dry=False):
    name, _, arg = target.partition(":")
    arg = None if arg in ("", "default") and name == "herdr" else (arg or None)
    if name == "herdr":
        key = "herdr:" + (arg or "default")
        return Herdr(arg, pl.get(key, {}).get("workspaces"), terminal, dry)
    if name == "herdr-app":
        return HerdrApp(pl.get("herdr-app", {}).get("workspaces"))
    if name == "hc":
        return HC(None if arg == "default" else arg)
    if name == "ovis":
        return Ovis(pl.get("ovis", {}).get("workspaces"))
    raise RuntimeError(f"모르는 대상: {target}")


def hc_key(core):
    return "hc:" + (core or os.environ.get("HC_SESSION") or "default")


def target_key(target):
    name, _, arg = target.partition(":")
    if name == "herdr":
        return "herdr:" + (arg or "default")
    if name == "hc":
        return hc_key(None if arg in ("", "default") else arg)
    return name


def last_line(s):
    """세션의 마지막 사람·어시스턴트 발화 한 줄(판정하지 않고 그대로 보여 주기만 한다)."""
    import glob
    path = None
    if s["kind"] == "claude":
        fs = glob.glob(str(CLAUDE / "projects" / "*" / f"{s['id']}.jsonl"))
        path = fs[0] if fs else None
    elif s["kind"] == "codex":
        fs = glob.glob(str(CODEX / "sessions" / "*" / "*" / "*" / f"*{s['id']}.jsonl"))
        path = fs[0] if fs else None
    if not path:
        return ""
    size = os.path.getsize(path)
    with open(path, "rb") as h:
        h.seek(max(0, size - 300_000))
        lines = h.read().decode("utf-8", "ignore").splitlines()
    for line in reversed(lines):
        try:
            d = json.loads(line)
        except Exception:
            continue
        if s["kind"] == "claude":
            if d.get("type") not in ("user", "assistant") or d.get("isSidechain"):
                continue
            c = (d.get("message") or {}).get("content", "")
            who = "나" if d["type"] == "user" else "AI"
        else:
            pl = d.get("payload") or {}
            if pl.get("type") != "message" or pl.get("role") not in ("user", "assistant"):
                continue
            c = pl.get("content", "")
            who = "나" if pl["role"] == "user" else "AI"
        if isinstance(c, list):
            c = " ".join(x.get("text", "") for x in c if isinstance(x, dict) and x.get("type") in ("text", "output_text", "input_text"))
        c = " ".join(str(c).split())
        if c and not c.startswith("<"):
            tail = c[-90:] if who == "AI" else c[:90]
            return f"{who}: {tail}"
    return ""


def hidden_ids():
    try:
        return set(json.loads(HIDDEN.read_text()))
    except Exception:
        return set()


def cmd_hide(a):
    ids = hidden_ids()
    ids = (ids - set(a.ids)) if a.undo else (ids | set(a.ids))
    CONF_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = HIDDEN.with_suffix(".tmp")
    tmp.write_text(json.dumps(sorted(ids)))
    os.replace(tmp, HIDDEN)
    print(json.dumps({"hidden": len(ids)}))


def cmd_review(a):
    rows = [s for s in collect(a.hours, False) if not s.get("this_session")]
    tkey = target_key(a.target) if a.target else None
    now = time.time()
    newest = {}
    for s in rows:
        w = s.get("workspace")
        if w and (w not in newest or s["updated"] > newest[w]["updated"]):
            newest[w] = s
    pl = placed()
    hid = hidden_ids()
    rules = exclude_rules()
    opened = still_open(pl, tkey) if tkey else set()
    out_rows = []
    for s in rows:
        days = (now - s["updated"]) / 86400
        why = []
        if s.get("schedule"): why.append("스케줄 실행")
        if s.get("parent"): why.append("하위 에이전트")
        w = s.get("workspace")
        if w and newest[w] is not s: why.append("같은 워크스페이스의 옛 세션")
        if s.get("skip"): why.append(s["skip"])
        if s["id"] in hid: why.append("버림")
        rule = excluded_by_rule(s, rules)
        if rule: why.append(rule)
        if s["id"] in opened: why.append("이미 열려 있음")
        elif s["live"]: why.append("지금 실행 중" + " (추정)" if s.get("live_guess") else "지금 실행 중")
        out_rows.append([None, days, s, why])
    # 후보(제외 이유 없는 것)를 '주의 필요' 먼저, 그다음 최근 순으로 줄 세운다. 몇 개 가져올지는 사용자가 정한다.
    cands = sorted([r for r in out_rows if not r[3]], key=lambda r: (not r[2].get("attention"), r[1]))
    periods = [("최근 3일", 3), ("최근 1주", 7), ("최근 2주", 14), (f"전부(최근 {WINDOW_HOURS // 24}일 + 핀 고정)", None)]
    if a.stats:
        opts = []
        for label, d in periods:
            n = sum(1 for r in cands if d is None or r[1] <= d)
            att = sum(1 for r in cands if r[2].get("attention") and d is not None and r[1] > d)
            opts.append({"label": label, "days": d, "count": n, "older_attention": att})
        print(json.dumps({"candidates": len(cands), "excluded": len(out_rows) - len(cands), "options": opts}, ensure_ascii=False))
        return
    # 고른 기간 안의 세션만 체크한다. 기간 밖이지만 Paseo가 '확인 필요'로 표시한 세션은 따로 모아 체크 없이 보여 준다
    sel = [r for r in cands if a.days is None or r[1] <= a.days]
    chosen = {id(r) for r in sel}
    for r in out_rows:
        r[0] = "제외" if r[3] else ("제안" if id(r) in chosen else "주의" if r[2].get("attention") else "확인")
    for r in out_rows:
        if "버림" in r[3]:
            r[0] = "버림"
    order = {"제안": 0, "주의": 1, "확인": 2, "제외": 3, "버림": 4}
    out_rows.sort(key=lambda r: (order[r[0]], r[1]))
    if a.json:
        GROUP = {"제안": "pick", "주의": "attention", "확인": "old", "제외": "excluded", "버림": "hidden"}
        items = []
        for g, days, s, why in out_rows:
            moved = [k for k, m in pl.items() if s["id"] in m.get("sessions", {}) and k != tkey]
            items.append({"id": s["id"], "kind": s["kind"], "group": GROUP[g], "days": round(days, 1),
                          "title": short(s.get("title") or s.get("first") or s["id"], 60), "cwd": s["cwd"],
                          "folder": (s["cwd"] or "?").replace(str(HOME), "~"),
                          "flags": [f for f in [s.get("paseo_status") or "", "핀" if s.get("pinned") else "",
                                                "주의" if s.get("attention") else ""] + [f"{k}에도 있음" for k in moved] if f],
                          "why": [w for w in why if w != "버림"],
                          "last": last_line(s) if g in ("제안", "주의", "확인") else ""})
        doc = {"target": tkey, "days": a.days, "start": a.start, "rows": items}
        if a.out:
            # 패널(mod)이 파일을 읽는다. 모델에게는 요약 한 줄만 보인다
            Path(a.out).write_text(json.dumps(doc, ensure_ascii=False))
            cnt = {}
            for it in items:
                cnt[it["group"]] = cnt.get(it["group"], 0) + 1
            print(json.dumps({"file": a.out, "target": tkey, "days": a.days, "start": a.start, "counts": cnt}, ensure_ascii=False))
        else:
            print(json.dumps(doc, ensure_ascii=False))
        return
    span = "전부" if a.days is None else f"최근 {a.days:g}일"
    heads = {"제안": f"## 옮길 세션 — {span} 안에 움직인 세션 (체크돼 있음)",
             "주의": f"## 기간 밖이지만 확인 필요로 표시된 세션 — {span}보다 오래됨 (옮길 것만 [x])",
             "확인": f"## 기간 밖 — {span}보다 오래됨 (옮길 것만 [x])",
             "제외": "## 기계적으로 제외 — 이유가 표시됨 (옮기려면 [x])"}
    lines = ["# herdin 정리표", "",
             "옮길 줄은 `[x]`, 뺄 줄은 `[ ]`로 둔다. `「…」` 안 제목은 고쳐도 된다(탭 제목이 된다).",
             "판정은 하지 않았다 — 경과일·상태·표시·마지막 한 줄은 기록에서 그대로 옮긴 것이다.", ""]
    n = 0
    heads["버림"] = "## 버림 — 사용자가 버린 세션 (되살리려면 hide --undo)"
    for g in ("제안", "주의", "확인", "제외", "버림"):
        part = [r for r in out_rows if r[0] == g]
        lines += [heads[g] + f" · {len(part)}개", ""]
        byf = {}
        for r in part:
            byf.setdefault(r[2]["cwd"] or "?", []).append(r)
        for folder, rs in sorted(byf.items(), key=lambda kv: kv[1][0][1]):
            lines.append(f"### {folder.replace(str(HOME), '~')} ({len(rs)})")
            for _, days, s, why in rs:
                n += 1
                mark = "x" if g == "제안" else " "
                moved = [k for k, m in pl.items() if s["id"] in m.get("sessions", {}) and k != tkey]
                flags = [s.get("paseo_status") or "", "핀" if s.get("pinned") else "",
                         "주의" if s.get("attention") else ""] + [f"{k}에도 있음" for k in moved] + why
                title = short(s.get("title") or s.get("first") or s["id"], 40).replace("」", "")
                ll = last_line(s).replace("\n", " ")
                lines.append(f"- [{mark}] {n:>3} · {days:.0f}일 · {s['kind']} · 「{title}」 · {', '.join(f for f in flags if f)} · `{s['id']}`")
                if ll:
                    lines.append(f"      └ {ll}")
            lines.append("")
    path = Path(a.out or f"/tmp/herdin-review-{time.strftime('%Y%m%d-%H%M')}.md")
    path.write_text("\n".join(lines))
    cnt = {g: sum(1 for r in out_rows if r[0] == g) for g in order}
    print(json.dumps({"file": str(path), "counts": cnt}, ensure_ascii=False))


def plan_from_review(path, target):
    items, bad, seen = [], [], set()
    for line in Path(path).read_text().splitlines():
        if not re.match(r"\s*- \[[xX]\]", line):
            continue
        sid = re.findall(r"`([0-9A-Za-z-]{8,})`", line)
        title = re.search(r"「(.*)」", line)
        if not sid:
            bad.append(line.strip()[:80])
            continue
        if sid[-1] in seen:
            continue
        seen.add(sid[-1])
        items.append({"id": sid[-1], "title": title.group(1) if title else None})
    if bad:
        raise SystemExit(json.dumps({"status": "ERROR", "why": "[x]로 체크됐는데 세션 id를 못 읽은 줄이 있다 — 줄 끝의 `id`를 지우지 말 것", "lines": bad}, ensure_ascii=False))
    if not items:
        raise SystemExit(json.dumps({"status": "ERROR", "why": "체크된 세션이 0개다"}, ensure_ascii=False))
    return {"target": target, "sessions": items}


def cmd_apply(a):
    if a.review:
        if not a.target:
            raise SystemExit("--review에는 --target이 필요하다")
        plan = plan_from_review(a.review, a.target)
    else:
        plan = json.loads(Path(a.plan).read_text())
    if a.target:
        plan["target"] = a.target
    target = plan.get("target") or defaults()["target"]
    a.start = a.start or defaults()["start"]
    terminal = getattr(a, "terminal", None) or defaults()["terminal"]
    CONF_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    lock = open(CONF_DIR / "apply.lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise SystemExit(json.dumps({"status": "ERROR", "why": "다른 herdin apply가 실행 중이다 — 끝난 뒤 다시 실행"}, ensure_ascii=False))
    by_id = {s["id"]: s for s in collect(a.hours, True)}
    pl = placed()
    results = []
    try:
        be = backend(target, pl, terminal, a.dry_run)   # dry-run에서도 대상이 살아 있는지·조작 가능한지 먼저 확인한다(읽기만 한다)
    except Exception as e:
        print(json.dumps({"target": target, "status": "ERROR", "why": str(e)[:300]}, ensure_ascii=False, indent=1))
        sys.exit(1)
    key = be.key
    ent = pl.setdefault(key, {})
    done = ent.setdefault("sessions", {})
    still_open(pl, key)   # 대상에서 닫힌 탭은 기록에서 지워, 다시 옮길 수 있게 한다
    for item in plan["sessions"]:
        sid = item["id"]
        s = by_id.get(sid)
        title = short(item.get("title") or (s or {}).get("title") or (s or {}).get("first") or sid, 60)
        if not s:
            results.append({"id": sid, "status": "SKIP", "why": f"최근 {a.hours}시간 안에서 못 찾음 (--hours를 늘린다)"})
            continue
        if s.get("skip") and s["skip"] not in ("headless(sdk-cli)", "headless(sdk-ts)", "headless(sdk-py)"):
            results.append({"id": sid, "status": "SKIP", "why": s["skip"]})
            continue
        if s["live"] and not item.get("force_live"):
            results.append({"id": sid, "status": "SKIP", "why": "원래 자리에서 실행 중 — 먼저 끄거나 force_live:true"})
            continue
        if sid in done and not item.get("again"):
            results.append({"id": sid, "status": "ALREADY", "where": done[sid]})
            continue
        project = Path(s["cwd"]).name or s["cwd"]
        note = {"paseo_agent": s["paseo_agent"]} if s.get("paseo_agent") else {}
        if a.dry_run:
            results.append({"id": sid, "status": "PLAN", "target": key, "project": project, "title": title,
                            "cwd": s["cwd"], "cmd": resume_cmd(s), "start": a.start, **note})
            continue
        try:
            where = be.place(s, title, project, a.start)
            status = "ALREADY" if where.pop("already", False) else ("STARTED" if a.start == "now" else "STAGED")
            results.append({"id": sid, "status": status, "title": title, "project": project, **where, **note})
            done[sid] = dict(where, title=title, start=a.start, at=int(time.time()))
        except Exception as e:
            results.append({"id": sid, "status": "ERROR", "why": str(e)[:300]})
        if getattr(be, "ws", None) is not None:
            ent["workspaces"] = be.ws
        save_placed(pl)   # 한 건마다 저장한다 — 중간에 멈춰도 옮긴 세션은 다음 실행에서 ALREADY가 된다
    out = {"target": key, "start": a.start, "results": results}
    if any(r.get("paseo_agent") and r["status"] in ("STARTED", "STAGED") for r in results):
        out["note"] = "paseo_agent가 붙은 세션은 Paseo에도 그대로 남아 있다. Paseo 앱에서 그 세션을 다시 열면 같은 세션이 두 곳에서 동시에 돈다 — 옮긴 뒤에는 Paseo 쪽을 열지 않거나 보관한다."
    print(json.dumps(out, ensure_ascii=False, indent=1))
    sys.exit(1 if any(r["status"] == "ERROR" for r in results) else 0)


def cmd_here(a):
    """지금 이 세션 하나만 옮긴다. id는 --id > CLAUDE_CODE_SESSION_ID > CODEX_THREAD_ID > PASEO_AGENT_ID > 이 폴더의 가장 최근 codex 세션."""
    rows = collect(a.hours, True)
    sid, how = a.id, "--id"
    if not sid:
        for var in ("CLAUDE_CODE_SESSION_ID", "CODEX_THREAD_ID", "CODEX_SESSION_ID"):
            if os.environ.get(var):
                sid, how = os.environ[var], var
                break
    if not sid and os.environ.get("PASEO_AGENT_ID"):
        hit = [r for r in rows if r.get("paseo_agent") == os.environ["PASEO_AGENT_ID"]]
        if hit:
            sid, how = hit[0]["id"], "PASEO_AGENT_ID"
    if not sid:
        cwd = canon(os.getcwd())
        hit = [r for r in rows if r.get("kind") not in ("claude", None) and r.get("cwd") == cwd]
        if hit:
            best = max(hit, key=lambda r: (bool(r.get("live")), r["updated"]))
            sid, how = best["id"], f"이 폴더의 가장 최근 {best['kind']} 세션(추정)"
    if not sid:
        raise SystemExit(json.dumps({"status": "ERROR", "why": "지금 세션 id를 못 찾았다 — --id <세션 id>로 넘긴다"}, ensure_ascii=False))
    plan = {"target": a.target or defaults()["target"], "sessions": [{"id": sid, "title": a.title, "force_live": True, "again": a.again}]}
    tmp = Path(tempfile.mkstemp(prefix="herdin-here-", suffix=".json")[1])
    tmp.write_text(json.dumps(plan, ensure_ascii=False))
    print(json.dumps({"here": sid, "found_by": how}, ensure_ascii=False))
    a.plan, a.review = str(tmp), None
    cmd_apply(a)


def main():
    p = argparse.ArgumentParser(prog="herdin")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("envs")
    sp = sub.add_parser("scan")
    sp.add_argument("--hours", type=float, default=48)
    sp.add_argument("--all", action="store_true", help="걸러낸 세션(서브에이전트·exec·헤드리스)도 보인다")
    ap = sub.add_parser("apply")
    ap.add_argument("--plan")
    ap.add_argument("--review", help="review가 만든 정리표(.md) — [x] 줄만 옮긴다")
    ap.add_argument("--target")
    rp = sub.add_parser("review")
    rp.add_argument("--hours", type=float, default=WINDOW_HOURS)
    rp.add_argument("--target", help="대상별로 '이미 옮김'을 판정한다")
    rp.add_argument("--stats", action="store_true", help="기간 선택지(3일·1주·2주·전부)별 개수만 출력")
    rp.add_argument("--days", type=float, help="이 기간 안에 움직인 세션(+'주의 필요')을 체크. 빼면 전부")
    rp.add_argument("--out")
    rp.add_argument("--json", action="store_true", help="정리표 대신 행 목록 JSON (herdin 패널이 읽는다)")
    rp.add_argument("--start", choices=["now", "later"], default="later", help="인터뷰에서 고른 여는 방식 — 패널이 그대로 쓴다")
    sub.add_parser("whosup")
    hp = sub.add_parser("hide")
    hp.add_argument("ids", nargs="+")
    hp.add_argument("--undo", action="store_true")
    ap.add_argument("--hours", type=float, default=WINDOW_HOURS)
    ap.add_argument("--terminal", choices=list(TERMINALS), help="herdr가 꺼져 있을 때 띄울 터미널 앱")
    ap.add_argument("--start", choices=["now", "later"],
                    help="now: 바로 실행 / later: 명령을 입력만 해 두고 Enter는 사용자가 (기본)")
    ap.add_argument("--dry-run", action="store_true")
    hr = sub.add_parser("here", help="지금 이 세션 하나만 옮긴다")
    hr.add_argument("--target", help="옮길 곳 (없으면 config 기본값)")
    hr.add_argument("--terminal", choices=list(TERMINALS), help="herdr가 꺼져 있을 때 띄울 터미널 앱")
    hr.add_argument("--id", help="세션 id (없으면 환경변수로 찾는다)")
    hr.add_argument("--title", help="탭 제목 (없으면 세션 제목)")
    hr.add_argument("--again", action="store_true", help="이미 옮긴 세션이어도 다시 연다")
    hr.add_argument("--hours", type=float, default=WINDOW_HOURS)
    hr.add_argument("--start", choices=["now", "later"])
    hr.add_argument("--dry-run", action="store_true")
    cp = sub.add_parser("config", help="기본값 보기·바꾸기")
    cp.add_argument("--set", action="append", metavar="KEY=VALUE", help="target=ovis · terminal=ghostty · start=later · commands.claude='claude --resume {id}'")
    a = p.parse_args()
    {"config": cmd_config, "here": cmd_here, "envs": cmd_envs, "scan": cmd_scan, "apply": cmd_apply, "review": cmd_review, "hide": cmd_hide, "whosup": cmd_whosup}[a.cmd](a)


if __name__ == "__main__":
    main()
