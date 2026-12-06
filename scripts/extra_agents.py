#!/usr/bin/env python3
"""herdin 보조 스캐너: OMO(omo)·Grok CLI(grok)·Antigravity CLI(agy)의 로컬 세션 기록을 읽는다.

참고 로직: whosup(fivetaku/whosup) src/runtime/sessions.mjs (폴더 규칙·실행 중 판정).
읽기 전용이다. 쓰기·삭제를 하지 않고 sqlite는 mode=ro uri로 연다. 표준 라이브러리만 쓴다(Python 3.9+).

이어 열 명령은 herdin 쪽에서 만든다(id가 아래 명령에 맞는 값이다 — whosup settings.mjs 기본 틀과 대조함):
    omo  --session {id}
    grok --resume {id}
    agy  --conversation {id}
"""
import glob
import json
import os
import re
import sqlite3
import subprocess
import time
from datetime import datetime, timezone
from urllib.parse import unquote, urlparse

UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)
LIVE_GUESS_SEC = 120          # 확신이 없을 때 "최근 2분 이내 수정"을 실행 중으로 본다
START_TOL_MS = 1500           # whosup과 같은 프로세스 시작 시각 허용 오차
_MON = {m: i + 1 for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())}


# ── 공통 도구 ──
def _home():
    return os.path.expanduser("~")


def _one_line(s, n=70):
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    return (s[: n - 1] + "…") if len(s) > n else (s or None)


def _read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _mtime(path):
    try:
        return os.stat(path).st_mtime
    except OSError:
        return 0.0


def _pid_alive(pid):
    try:
        os.kill(int(pid), 0)
        return True
    except PermissionError:
        return True
    except Exception:
        return False


def _proc_starts():
    """pid -> 시작 시각(UTC epoch ms). ps를 못 돌리면 None. (lstart는 UTC 글자로 읽는다 — whosup 실측)"""
    try:
        env = dict(os.environ, TZ="UTC", LC_ALL="C")
        out = subprocess.run(["/bin/ps", "-axo", "pid=,lstart="], capture_output=True, text=True,
                             timeout=5, env=env).stdout
    except Exception:
        return None
    res = {}
    for line in out.splitlines():
        m = re.match(r"^\s*(\d+)\s+[A-Za-z]{3}\s+([A-Za-z]{3})\s+(\d{1,2})\s+(\d{1,2}):(\d{2}):(\d{2})\s+(\d{4})\s*$", line)
        if not m or m.group(2) not in _MON:
            continue
        try:
            dt = datetime(int(m.group(7)), _MON[m.group(2)], int(m.group(3)), int(m.group(4)),
                          int(m.group(5)), int(m.group(6)), tzinfo=timezone.utc)
            res[int(m.group(1))] = int(dt.timestamp() * 1000)
        except Exception:
            continue
    return res


def _iso_epoch(s):
    """'2026-11-28T15:10:58.088385Z' / '2026-12-04 03:22:12.535968+00:00' -> epoch 초. 실패 시 None."""
    if not s:
        return None
    t = str(s).strip().replace(" ", "T").replace("Z", "+00:00")
    t = re.sub(r"(\.\d{6})\d+", r"\1", t)
    t = re.sub(r"\.(\d{1,5})(?=[+-]|$)", lambda m: "." + m.group(1).ljust(6, "0"), t)
    try:
        d = datetime.fromisoformat(t)
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        return d.timestamp()
    except Exception:
        return None


def _text_of(content):
    """메시지 content(문자열 또는 블록 리스트)에서 텍스트만."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    return ""


def _item(sid, kind, cwd, updated, title, first, live, skip, live_guess=False):
    d = {"id": sid, "kind": kind, "origin": [kind], "cwd": cwd, "updated": int(updated or 0),
         "title": title, "first": first, "live": bool(live), "skip": skip}
    if live_guess:
        d["live_guess"] = True
    return d


# ── omo ──
def _omo_dir():
    base = (os.environ.get("OMO_CODING_AGENT_DIR") or os.environ.get("SENPI_CODING_AGENT_DIR")
            or os.environ.get("PI_CODING_AGENT_DIR") or os.path.join(_home(), ".omo", "agent"))
    return os.path.join(base, "sessions")


def _omo_parse(path):
    """-> (cwd, title, first_user_text). 머리줄 cwd, 마지막 session_info.name, 첫 사람 입력(확장 주입 제외)."""
    cwd = title = first = None
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for i, line in enumerate(f):
                if i == 0:
                    try:
                        h = json.loads(line)
                    except Exception:
                        return None, None, None
                    if h.get("type") != "session":
                        return None, None, None
                    c = h.get("cwd")
                    cwd = c if isinstance(c, str) and c.startswith("/") else None
                    continue
                # 빠른 걸러내기: 필요한 줄만 JSON 파싱
                if '"session_info"' not in line and (first is not None or '"role":"user"' not in line):
                    continue
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                if o.get("type") == "session_info" and o.get("name"):
                    title = o["name"]
                elif (first is None and o.get("type") == "message" and o.get("inputSource") != "extension"
                      and (o.get("message") or {}).get("role") == "user"):
                    t = re.sub(r"<system-reminder>[\s\S]*?</system-reminder>", "", _text_of(o["message"].get("content"))).strip()
                    if t:
                        first = t
    except Exception:
        pass
    return cwd, title, first


def _omo_live_ids(root, starts):
    """session-holders/<id>/<pid>.json 중 pid가 살아 있고 시작 시각이 맞는 대화 id 집합."""
    live = set()
    for hf in glob.glob(os.path.join(root, "*", "session-holders", "*", "*.json")):
        sid = os.path.basename(os.path.dirname(hf))
        if not UUID.match(sid):
            continue
        o = _read_json(hf)
        if not isinstance(o, dict) or not isinstance(o.get("pid"), int):
            continue
        if not _pid_alive(o["pid"]):
            continue
        st = (starts or {}).get(o["pid"])
        if starts is not None:
            # 시작 시각이 맞아야 한다(다른 프로세스가 pid를 물려받은 경우 제외)
            if st is None or not isinstance(o.get("processStartedAtMs"), (int, float)):
                continue
            if abs(st - o["processStartedAtMs"]) > START_TOL_MS:
                continue
        live.add(sid)
    return live


def _scan_omo(cutoff, include_all, starts):
    root = _omo_dir()
    if not os.path.isdir(root):
        return []
    live_ids = _omo_live_ids(root, starts)
    out = []
    now = time.time()
    for path in glob.glob(os.path.join(root, "*", "*.jsonl")):
        try:
            m = re.match(r"^.*_([0-9a-f-]{36})\.jsonl$", os.path.basename(path), re.I)
            if not m or not UUID.match(m.group(1)):
                continue
            sid = m.group(1)
            mt = _mtime(path)
            live = sid in live_ids
            guess = False
            if starts is None and not live and now - mt < LIVE_GUESS_SEC:
                live, guess = True, True
            if mt < cutoff and not live:
                continue
            cwd, title, first = _omo_parse(path)
            skip = None
            if cwd is None and first is None and title is None:
                skip = "머리줄을 읽지 못함"
            elif first is None:
                skip = "빈 대화(사람 입력 없음)"
            if skip and not include_all and not live:
                continue
            out.append(_item(sid, "omo", cwd, mt, _one_line(title, 120), _one_line(first), live, skip, guess))
        except Exception:
            continue
    return out


# ── grok ──
def _grok_home():
    return os.environ.get("GROK_HOME") or os.path.join(_home(), ".grok")


def _grok_first(chat_path):
    """chat_history.jsonl 의 첫 <user_query>. 합성(system_reminder 등) 입력은 건너뛴다."""
    try:
        with open(chat_path, encoding="utf-8", errors="replace") as f:
            for line in f:
                if '"user"' not in line or "<user_query>" not in line:
                    continue
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                if o.get("type") != "user" or o.get("synthetic_reason"):
                    continue
                t = _text_of(o.get("content"))
                m = re.search(r"<user_query>\s*([\s\S]*?)\s*(?:</user_query>|$)", t)
                if m and m.group(1).strip():
                    return m.group(1).strip()
    except Exception:
        pass
    return None


def _grok_live_ids(home, starts):
    ents = _read_json(os.path.join(home, "active_sessions.json"))
    live = set()
    if not isinstance(ents, list):
        return live
    for e in ents:
        try:
            sid, pid, ps = e.get("session_id"), e.get("pid"), e.get("pid_start")
            if not (UUID.match(sid or "") and isinstance(pid, int) and pid > 0 and _pid_alive(pid)):
                continue
            if starts is not None:
                st = starts.get(pid)
                if st is None or not isinstance(ps, (int, float)) or abs(int(ps // 1000) - st) > START_TOL_MS:
                    continue
            live.add(sid)
        except Exception:
            continue
    return live


_GROK_TITLE_HELPER = re.compile(r"^다음은 한 작업 세션에서 사용자가 보낸 메시지들이다")


def _scan_grok(cutoff, include_all, starts):
    root = os.path.join(_grok_home(), "sessions")
    if not os.path.isdir(root):
        return []
    live_ids = _grok_live_ids(_grok_home(), starts)
    out = []
    now = time.time()
    for sdir in glob.glob(os.path.join(root, "*", "*")):
        try:
            sid = os.path.basename(sdir)
            if not UUID.match(sid):
                continue
            sj = os.path.join(sdir, "summary.json")
            ch = os.path.join(sdir, "chat_history.jsonl")
            mt = max(_mtime(sj), _mtime(ch))
            live = sid in live_ids
            guess = False
            if starts is None and not live and now - mt < LIVE_GUESS_SEC:
                live, guess = True, True
            if mt < cutoff and not live:
                continue
            s = _read_json(sj) or {}
            info = s.get("info") if isinstance(s.get("info"), dict) else {}
            cwd = info.get("cwd") if isinstance(info.get("cwd"), str) and info["cwd"].startswith("/") else None
            if cwd is None:  # 폴더 이름이 URL 인코딩된 cwd
                c = unquote(os.path.basename(os.path.dirname(sdir)))
                cwd = c if c.startswith("/") else None
            updated = _iso_epoch(s.get("last_active_at") or s.get("updated_at")) or mt
            title = s.get("generated_title") or s.get("session_summary") or None
            first = _grok_first(ch)
            skip = None
            if first is None:
                skip = "빈 대화(사용자 요청 없음)"
            elif _GROK_TITLE_HELPER.match(first):
                skip = "제목 생성용 보조 세션"
            elif cwd and cwd.startswith(("/private/var/folders", "/var/folders")):
                skip = "헤드리스 임시 폴더 세션"
            if skip and not include_all and not live:
                continue
            out.append(_item(sid, "grok", cwd, updated, _one_line(title, 120), _one_line(first), live, skip, guess))
        except Exception:
            continue
    return out


# ── agy ──
def _agy_dir():
    return os.environ.get("AGY_CLI_DIR") or os.path.join(_home(), ".gemini", "antigravity-cli")


def _agy_held_ids(base):
    """presence/*.lock 을 지금 연 프로세스가 있는 대화 id 집합. lsof 를 못 돌리면 None.
    주의: lsof 에 -b 를 붙이면 이 lock 파일에서 'status error ... Resource temporarily unavailable'이 난다(실측) — 붙이지 않는다."""
    locks = glob.glob(os.path.join(base, "presence", "*.lock"))
    if not locks:
        return set()
    try:
        r = subprocess.run(["lsof", "-nPw", "-Fpn", "--"] + locks, capture_output=True, text=True, timeout=10)
    except Exception:
        return None
    if r.returncode not in (0, 1):
        return None
    held = set()
    for line in r.stdout.splitlines():
        m = re.search(r"/presence/([0-9a-f-]{36})\.lock$", line, re.I)
        if line.startswith("n") and m and UUID.match(m.group(1)):
            held.add(m.group(1))
    return held


def _scan_agy(cutoff, include_all):
    base = _agy_dir()
    dbp = os.path.join(base, "conversation_summaries.db")
    if not os.path.isfile(dbp):
        return []
    held = _agy_held_ids(base)
    rows = []
    try:
        con = sqlite3.connect("file:" + os.path.abspath(dbp) + "?mode=ro", uri=True, timeout=2)
        try:
            rows = con.execute(
                "SELECT conversation_id, title, preview, step_count, last_modified_time, last_user_input_time, "
                "workspace_uris, parent_conversation_id, nesting_depth, agent_name FROM conversation_summaries").fetchall()
        finally:
            con.close()
    except Exception:
        return []
    out = []
    now = time.time()
    for r in rows:
        try:
            sid, title, preview, steps, lm, lu, uris, parent, depth, agent = r
            if not UUID.match(sid or ""):
                continue
            dbf = os.path.join(base, "conversations", sid + ".db")
            mt = max(_iso_epoch(lm) or 0, _iso_epoch(lu) or 0)
            live, guess = False, False
            if held is not None:
                live = sid in held
            elif now - max(mt, _mtime(dbf), _mtime(dbf + "-wal")) < LIVE_GUESS_SEC:
                live, guess = True, True
            if mt < cutoff and not live:
                continue
            cwd = None
            try:
                for u in json.loads(uris or "[]"):
                    if isinstance(u, str) and u.startswith("file://"):
                        cwd = unquote(urlparse(u).path) or None
                        break
            except Exception:
                pass
            skip = None
            if parent or (depth or 0) > 0:
                skip = "서브에이전트 대화(부모 있음)"
            elif not os.path.isfile(dbf):
                skip = "대화 파일(conversations/<id>.db) 없음"
            elif not (steps or 0):
                skip = "빈 대화(단계 0)"
            if skip and not include_all and not live:
                continue
            out.append(_item(sid, "agy", cwd, mt, _one_line(title, 120), _one_line(preview), live, skip, guess))
        except Exception:
            continue
    return out


# ── 진입점 ──
def scan_extra(cutoff, include_all):
    """OMO·Grok·agy 세션 목록. cutoff(epoch 초)보다 오래됐어도 실행 중이면 포함한다. 예외는 던지지 않는다."""
    try:
        starts = _proc_starts()
    except Exception:
        starts = None
    res = []
    for fn in (lambda: _scan_omo(cutoff, include_all, starts),
               lambda: _scan_grok(cutoff, include_all, starts),
               lambda: _scan_agy(cutoff, include_all)):
        try:
            res.extend(fn())
        except Exception:
            continue
    res.sort(key=lambda x: x["updated"], reverse=True)
    return res


if __name__ == "__main__":
    import sys
    days = float(sys.argv[1]) if len(sys.argv) > 1 else 14
    for x in scan_extra(time.time() - days * 86400, False):
        print(json.dumps(x, ensure_ascii=False))
