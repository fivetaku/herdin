import { atom, read, update } from 'claude-code'
import type { Register } from 'claude-code'

import type { Data, Group, Opts, Result, Row } from '../types'

// herdin 스킬의 세션 고르기 패널. /herdin이 세션 검토 단계에서 `herdin.py review --json --out <파일>`을
// 실행하면 이 mod가 그 호출을 보고 오른쪽 pane을 연다. 데이터·이관은 플러그인의 scripts/herdin.py가
// 하고, 이 mod는 그 결과를 그려 사람이 뺄 것만 해제하게 한다. AI는 판정하지 않는다.
const PANE = 'herdin'
const TITLE = 'herdin · 세션 옮기기'
const MARK = 'HERDIN_PANEL_OPENED'

const opts = atom({ plugin: 'herdin', key: 'opts' } as const, { days: 3, target: 'ovis', start: 'later' } as Opts)
const data = atom({ plugin: 'herdin', key: 'data' } as const, { status: 'idle', rows: [], error: '', days: null, target: '' } as Data)
const off = atom({ plugin: 'herdin', key: 'off' } as const, [] as string[])
const extra = atom({ plugin: 'herdin', key: 'extra' } as const, [] as string[])
const open = atom({ plugin: 'herdin', key: 'open' } as const, ['g:pick'] as string[])
const result = atom({ plugin: 'herdin', key: 'result' } as const, null as Result | null)
const band = atom({ plugin: 'herdin', key: 'band' } as const, { show: false, placed: false })
const top = atom({ plugin: 'herdin', key: 'top' } as const, 0)
// 마지막으로 그린 목록 크기 — 스크롤 이벤트가 범위를 맞출 때 쓴다(다시 그릴 때마다 갱신)
let lastList = { total: 0, height: 1 }

// 패널을 연다. 창이 좁아 자리를 못 잡으면 입력창 위 줄에 알리고 토스트로도 알린다
async function openPane($: any, why: 'start' | 'rows' | 'press') {
  let placed = false
  let narrow = false
  try {
    const r = await $.ui.open({ id: PANE, title: TITLE })
    placed = !!r?.isPlaced
    // 좁은 창이면 reason이 칸 수를 말한다. 그 밖(Paseo·헤드리스처럼 패널을 그리는 곳이 없음)은 줄도 띄우지 않는다
    narrow = !placed && /column/i.test(String(r?.reason ?? ''))
  } catch { placed = false }
  await update($, band, () => ({ show: placed || narrow, placed }))
  if (narrow && why !== 'press') $.ui.toast('창이 좁아 herdin 패널이 가려졌습니다. 입력창 위 herdin 줄에서 [패널 열기]를 누르세요.')
  return placed
}

const SECTION: Record<Group, string> = {
  pick: '옮길 세션',
  attention: '기간 밖이지만 확인 필요로 표시된 세션',
  old: '기간보다 오래된 세션',
  excluded: '자동으로 뺀 세션',
  hidden: '버린 세션',
}
const LABEL: Record<string, string> = { STAGED: '명령 입력', STARTED: '시작', ALREADY: '이미 옮김', SKIP: '건너뜀', ERROR: '실패' }
// 화면에 보이는 이름: 대상·도구·Paseo 상태를 사람이 읽는 말로
const TARGET_NAME = (t: string) => (t === 'ovis' ? 'Ovis' : t === 'herdr-app' ? 'Herdr 앱' : t === 'hc' ? 'herdr-core' : t.startsWith('hc:') ? `herdr-core(${t.slice(3)})` : t.startsWith('herdr:') ? `herdr(${t.slice(6)})` : t)
const START_NAME = (s: 'later' | 'now') => (s === 'later' ? '명령만 넣어 두기' : '바로 시작')
const KIND_NAME: Record<string, string> = { claude: 'Claude', codex: 'Codex', omo: 'OMO', grok: 'Grok', agy: 'agy' }
const FLAG_NAME: Record<string, string> = { idle: '대기', closed: '종료', error: '오류', running: '실행 중', 핀: '핀 고정', 주의: '확인 필요' }
const spanName = (d: number | null) => (d === null ? '전체 기간' : d === 7 ? '최근 1주' : d === 14 ? '최근 2주' : `최근 ${d}일`)
const ago = (days: number) => (days < 1 ? '오늘' : `${Math.round(days)}일 전`)
const tagName = (t: string) => FLAG_NAME[t] ?? t.replace(/^(.+)에도 있음$/, (_, k) => `${TARGET_NAME(k)}에도 있음`)
const noop = () => {}

// 플러그인 안의 herdin.py를 부른다(설치 위치는 $.plugin.root)
async function herdin($: any, args: string[], timeoutMs = 120000) {
  const r = await $.process.run(
    ['python3', `${$.plugin.root}/scripts/herdin.py`, ...args],
    { timeoutMs },
  )
  return r as { exitCode: number; stdout: string; stderr: string }
}

function errText(r: { stdout: string; stderr: string }) {
  try {
    const j = JSON.parse(r.stdout)
    if (j && j.why) return String(j.why)
  } catch { /* JSON이 아니면 stderr를 쓴다 */ }
  return (r.stderr || r.stdout || '알 수 없는 오류').trim().split('\n').slice(-1)[0]?.slice(0, 200) ?? ''
}

// 지금 옮길 세션: 후보 칸에서 해제하지 않은 것 + 다른 칸에서 따로 체크한 것
function selected(rows: Row[], offIds: string[], extraIds: string[]) {
  const o = new Set(offIds)
  const x = new Set(extraIds)
  return rows.filter(r => (r.group === 'pick' ? !o.has(r.id) : r.group !== 'hidden' && x.has(r.id)))
}

async function setRows($: any, rows: Row[], days: number | null, target: string) {
  await update($, top, () => 0)
  await update($, data, () => ({ status: 'ready' as const, rows, error: '', days, target }))
}

async function loadRows($: any) {
  const o = await read($, opts)
  await update($, data, d => ({ ...d, status: 'loading' as const, error: '' }))
  try {
    const args = ['review', '--json', '--target', o.target, '--start', o.start, ...(o.days === null ? [] : ['--days', String(o.days)])]
    const r = await herdin($, args)
    if (r.exitCode !== 0) throw new Error(errText(r))
    await setRows($, (JSON.parse(r.stdout) as { rows: Row[] }).rows, o.days, o.target)
  } catch (err: any) {
    await update($, data, d => ({ ...d, status: 'error' as const, error: String(err?.message ?? err).slice(0, 200) }))
  }
}

// 체크된 세션을 JSON 계획으로 써서 herdin.py apply에 넘기고, 결과를 세션에 알려 스킬이 이어서 보고하게 한다
async function applySelected($: any) {
  const d = await read($, data)
  const o = await read($, opts)
  const rows = selected(d.rows, await read($, off), await read($, extra))
  if (rows.length === 0) { $.ui.toast('옮길 세션을 하나 이상 체크하세요.'); return }
  await update($, result, () => ({ status: 'running' as const, lines: [`세션 ${rows.length}개를 ${TARGET_NAME(o.target)}(으)로 옮기는 중입니다…`] }))
  try {
    const file = `/tmp/herdin-plan-${Date.now()}.json`
    await $.fs.write(file, JSON.stringify({ target: o.target, sessions: rows.map(x => ({ id: x.id, title: x.title })) }))
    const r = await herdin($, ['apply', '--plan', file, '--start', o.start], 600000)
    let j: any = null
    try { j = JSON.parse(r.stdout) } catch { j = null }
    if (!j || !Array.isArray(j.results)) throw new Error(errText(r))
    const count: Record<string, number> = {}
    for (const x of j.results) count[x.status] = (count[x.status] ?? 0) + 1
    const head = Object.entries(count).map(([k, n]) => `${LABEL[k] ?? k} ${n}개`).join(' · ')
    const bad = j.results.filter((x: any) => x.status === 'ERROR' || x.status === 'SKIP')
      .map((x: any) => `${x.status === 'ERROR' ? '실패' : '건너뜀'} ${String(x.id).slice(0, 8)}: ${x.why}`)
    const lines = [head, ...bad.slice(0, 8), ...(j.note ? ['Paseo에 남아 있는 원래 세션은 열지 마세요. 열면 같은 세션이 두 곳에서 동시에 돌아갑니다.'] : [])]
    await update($, result, () => ({ status: 'done' as const, lines }))
    await update($, off, () => [])
    await update($, extra, () => [])
    if ((count.STAGED ?? 0) + (count.STARTED ?? 0) > 0) void openWhosup($)
    void $.prompt.submit({
      text: `[herdin 패널] ${TARGET_NAME(o.target)}(으)로 옮기기를 마쳤습니다(${START_NAME(o.start)}): ${head}` +
        (bad.length ? `\n${bad.join('\n')}` : '') + `\n옮긴 기록: ~/.config/herdin/placed.json`,
    }).catch(noop)
    await loadRows($)
  } catch (err: any) {
    await update($, result, () => ({ status: 'error' as const, lines: [String(err?.message ?? err).slice(0, 200)] }))
  }
}

// 터미널 칸 수로 자른다(한글·전각은 2칸). Button 안 Text는 줄바꿈되므로 직접 맞춘다
function cells(ch: string) {
  const c = ch.codePointAt(0) ?? 0
  return c >= 0x1100 && (c <= 0x115f || (c >= 0x2e80 && c <= 0xa4cf) || (c >= 0xac00 && c <= 0xd7a3) ||
    (c >= 0xf900 && c <= 0xfaff) || (c >= 0xfe30 && c <= 0xfe4f) || (c >= 0xff00 && c <= 0xff60) ||
    (c >= 0xffe0 && c <= 0xffe6) || c >= 0x1f300) ? 2 : 1
}
function fit(text: string, width: number) {
  let w = 0
  let out = ''
  for (const ch of text) {
    const n = cells(ch)
    if (w + n > width - 1) return out + '…'
    out += ch
    w += n
  }
  return out
}

// 후즈업이 떠 있으면 옮긴 직후 대시보드를 연다
async function openWhosup($: any) {
  try {
    const r = await herdin($, ['whosup'], 15000)
    const url = JSON.parse(r.stdout)?.url
    if (!url) return
    await $.process.run(['open', url], { timeoutMs: 10000 })
    $.ui.toast('후즈업 대시보드를 열었습니다.')
  } catch { /* 후즈업이 없으면 조용히 넘어간다 */ }
}

function foldersOf(rows: Row[]) {
  const map = new Map<string, Row[]>()
  for (const x of rows) {
    const list = map.get(x.folder)
    if (list) list.push(x)
    else map.set(x.folder, [x])
  }
  return [...map.entries()]
}

export const register: Register = on => {
  // /herdin을 사람이 입력하면 그 자리에서 패널을 연다. 사람의 입력에 답해 연 패널은 창 폭과 관계없이 자리를 잡는다
  // (도구 실행 중 mod가 스스로 연 패널은 144칸 이상에서만 뜬다). 목록은 세션 검토 단계에서 채운다.
  on('prompt.submit', async ($, e, next) => {
    if (/^\s*\/herdin(\s|$)/.test(e.text ?? '')) {
      try {
        await update($, data, () => ({ status: 'idle' as const, rows: [], error: '', days: null, target: '' }))
        await update($, result, () => null)
        await update($, off, () => [])
        await update($, extra, () => [])
        void openPane($, 'start')
      } catch { /* 패널 없이도 스킬은 정리표로 돈다 */ }
    }
    return next(e)
  })

  // /herdin 스킬이 세션 검토 단계에서 `herdin.py review --json --out <파일>`을 돌리면 그 결과로 패널을 연다.
  // 모델에게는 패널이 열렸다는 표시를 붙여, 정리표 md를 만들지 않고 사람이 패널에서 고르기를 기다리게 한다.
  on('tool.call', { tool: 'Bash' }, async ($, e, next) => {
    const cmd = e.command ?? ''
    const isReview = /herdin\.py["']?\s+review\b/.test(cmd) && /--json\b/.test(cmd) && /--out\b/.test(cmd) && !/--stats\b/.test(cmd)
    const ran = await next(e)
    if (!isReview || ran.deny !== undefined || ran.isError) return ran
    try {
      const head = JSON.parse(ran.text ?? '') as { file: string; target: string; days: number | null }
      const doc = JSON.parse(await $.fs.read(head.file)) as { rows: Row[]; target: string; days: number | null; start?: 'later' | 'now' }
      const target = doc.target.replace(/^herdr:default$/, 'herdr')
      // 조건(기간·옮길 곳·여는 방식)은 인터뷰에서 고른 값을 그대로 받는다. 패널에서는 다시 고르지 않는다
      const start: Opts['start'] = doc.start === 'now' ? 'now' : 'later'
      await update($, opts, () => ({ days: doc.days, target, start }))
      await setRows($, doc.rows, doc.days, target)
      await update($, result, () => null)
      const isPlaced = await openPane($, 'rows')
      const hasBand = (await read($, band)).show
      // 패널을 그릴 곳이 아예 없으면(Paseo·헤드리스) 스킬의 정리표 흐름으로 간다
      if (!isPlaced && !hasBand) return ran
      return {
        ...ran,
        context: [...(ran.context ?? []),
          `${MARK}: herdin 패널이 오른쪽에 열렸다. 사용자가 패널에서 뺄 세션만 해제하고 '옮기기'를 누른다. ` +
          '정리표 md를 만들지 말고, 패널에서 고르라고 한 줄만 안내한 뒤 기다려라. 결과는 [herdin 패널] 메시지로 온다.' +
          (isPlaced ? '' : ' 지금은 창이 좁아 패널이 숨어 있다: 입력창 위 herdin 줄의 [패널 열기]를 누르면 열린다고 함께 안내하라.')],
      }
    } catch {
      return ran
    }
  })

  on('ui.close', async ($, e, next) => {
    if (e.id === PANE) await update($, band, b => ({ ...b, placed: false }))
    return next(e)
  })

  // 입력창 위 한 줄: 창 폭과 관계없이 늘 보인다. [패널 열기]는 사람이 누른 것이라 좁은 창에서도 패널이 열린다
  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    const stored = await read($, band)
    if (!stored.show) return next(e)
    // 창을 좁히거나 넓히면 패널이 숨거나 다시 뜬다 — 기록이 아니라 지금 배치를 묻는다
    let live: boolean | null = null
    try {
      const pane = (await $.ui.panes()).find(p => p.id === PANE)
      live = pane ? !!pane.isPlaced : false
    } catch { live = null }
    const b = { ...stored, placed: live ?? stored.placed }
    const { Box, Text, Button } = $.ui.resolve(e)
    const d = await read($, data)
    const o = await read($, opts)
    const res = await read($, result)
    const n = selected(d.rows, await read($, off), await read($, extra)).length
    const state = res?.status === 'running' ? '옮기는 중…'
      : res?.status === 'done' ? `완료 — ${res.lines[0] ?? ''}`
      : d.status === 'loading' ? '세션 목록을 읽는 중…'
      : d.rows.length ? `${d.rows.filter(x => x.group === 'pick').length}개 중 ${n}개 선택`
      : '기간과 옮길 곳을 고르면 목록이 나옵니다'
    const span = spanName(o.days)
    return (
      <Box flexDirection="column">
        <Box key="hb" flexDirection="row">
          <Text key="ht" color={b.placed ? undefined : 'yellow'} dimColor={b.placed} wrap="truncate-end">
            {`herdin · ${span} · ${TARGET_NAME(o.target)} · ${START_NAME(o.start)} · ${state}${b.placed ? '' : ' · 창이 좁아 패널이 가려짐'} `}
          </Text>
          {b.placed ? null : <Button key="band-open" label="패널 열기" variant="primary" onPress={() => openPane($, 'press')} />}
          <Text key="hs"> </Text>
          <Button key="band-close" label="닫기" dimColor onPress={async () => { await update($, band, v => ({ ...v, show: false })); await $.ui.close({ id: PANE }).catch(noop) }} />
        </Box>
        {await next(e)}
      </Box>
    )
  })

  on('ui.press', async ($, e, next) => {
    if (e.plugin !== 'herdin' || e.requestId !== PANE) return next(e)
    const k = e.element
    const busy = (await read($, result))?.status === 'running'
    if (k === 'close') { await $.ui.close({ id: PANE }); return { element: k } }
    if (k === 'reload') { void loadRows($); return { element: k } }
    if (k === 'go') { if (!busy) void applySelected($); return { element: k } }
    if (k === 'all') { await update($, off, () => []); return { element: k } }
    const [kind, ...rest] = k.split(':')
    const arg = rest.join(':')
    const rowsNow = (await read($, data)).rows
    const groupOf = (id: string) => rowsNow.find(x => x.id === id)?.group
    const toggle = async (id: string) => {
      if (groupOf(id) === 'pick') await update($, off, l => (l.includes(id) ? l.filter(x => x !== id) : [...l, id]))
      else await update($, extra, l => (l.includes(id) ? l.filter(x => x !== id) : [...l, id]))
    }
    if (kind === 'r') {
      await toggle(arg)
    } else if (kind === 'g') {
      await update($, open, list => (list.includes(k) ? list.filter(x => x !== k) : [...list, k]))
    } else if (kind === 'f') {
      // f:<group>:<folder> — 그 폴더가 다 켜져 있으면 다 끄고, 아니면 다 켠다
      const [group, ...fp] = rest
      const folder = fp.join(':')
      const ids = rowsNow.filter(x => x.group === group && x.folder === folder).map(x => x.id)
      if (group === 'pick') {
        await update($, off, l => (ids.some(id => l.includes(id)) ? l.filter(x => !ids.includes(x)) : [...new Set([...l, ...ids])]))
      } else {
        await update($, extra, l => (ids.every(id => l.includes(id)) ? l.filter(x => !ids.includes(x)) : [...new Set([...l, ...ids])]))
      }
    } else if (kind === 'h' || kind === 'u') {
      // 버림 / 되살리기: herdin.py hide에 기록해 다음 정리에도 반영된다
      const r = await herdin($, ['hide', ...(kind === 'u' ? ['--undo'] : []), arg], 30000)
      if (r.exitCode !== 0) { $.ui.toast(`버리기를 기록하지 못했습니다: ${errText(r)}`); return { element: k } }
      await update($, extra, l => l.filter(x => x !== arg))
      await update($, data, d => ({
        ...d,
        rows: d.rows.map(x => (x.id === arg ? { ...x, group: (kind === 'h' ? 'hidden' : x.why.length ? 'excluded' : 'old') as Group } : x)),
      }))
    } else {
      try { return await next(e) } catch { return { element: k } }
    }
    return { element: k }
  })

  on('ui.scroll', async ($, e, next) => {
    if (e.component !== 'Pane' || e.requestId !== PANE || !Number.isFinite(e.by) || e.by === 0) return next(e)
    const max = Math.max(0, lastList.total - lastList.height)
    const big = Math.abs(e.by) >= Math.max(e.bodyRows, 2)   // Page·Home·End는 한 화면씩
    await update($, top, t => Math.min(max, Math.max(0, t + (big ? Math.sign(e.by) * lastList.height : e.by))))
    return next({ ...e, offset: 0 })   // 엔진 창은 맨 위에 두고, 목록만 움직인다
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { Box, Text, Button } = $.ui.resolve(e)
    const o = await read($, opts)
    const d = await read($, data)
    const offIds = await read($, off)
    const extraIds = await read($, extra)
    const opened = new Set(await read($, open))
    const res = await read($, result)
    const busy = res?.status === 'running'
    const chosen = new Set(selected(d.rows, offIds, extraIds).map(x => x.id))
    const cols = e.props.bodyColumns ?? 80
    const listCols = Math.max(20, cols - 2)    // 오른쪽 한 칸은 스크롤바
    const rowWidth = Math.max(16, listCols - 13)   // 줄 끝 [ 버리기 ] 버튼과 여백 자리


    type Line = { key: string; node: any }
    const lines: Line[] = []
    const push = (key: string, node: any) => lines.push({ key, node })
    for (const g of (d.rows.length ? ['pick', 'attention', 'old', 'excluded', 'hidden'] : []) as Group[]) {
      const rows = d.rows.filter(x => x.group === g)
      const gk = `g:${g}`
      const isOpen = opened.has(gk)
      const n = rows.filter(x => chosen.has(x.id)).length
      if (lines.length) push(`sp:${g}`, <Text key={`sp:${g}`}> </Text>)
      push(gk, (
        <Button key={gk} plain onPress={noop}>
          <Text bold>{fit(`${isOpen ? '▾' : '▸'} ${SECTION[g]} ${rows.length}개${g === 'hidden' ? '' : ` · ${n}개 선택`}`, listCols)}</Text>
        </Button>
      ))
      if (!isOpen) continue
      for (const [folder, list] of foldersOf(rows)) {
        const fk = `f:${g}:${folder}`
        push(fk, (
          <Button key={fk} plain onPress={noop}>
            <Text color="cyan">{fit(`  ${folder} · ${list.filter(x => chosen.has(x.id)).length}/${list.length}개 선택`, listCols)}</Text>
          </Button>
        ))
        for (const x of list) {
          const isOn = chosen.has(x.id)
          const mark = x.group === 'hidden' ? '–' : isOn ? '✓' : ' '
          const tags = [...x.flags, ...x.why].map(tagName).join(', ')
          const line = fit(`[${mark}] ${ago(x.days)} · ${KIND_NAME[x.kind] ?? x.kind} · ${x.title}${tags ? ` · ${tags}` : ''}`, rowWidth)
          push(`l:${x.id}`, (
            <Box key={`l:${x.id}`} flexDirection="row">
              {x.group === 'hidden' ? (
                <Text key={`n:${x.id}`} dimColor>{line}</Text>
              ) : (
                <Button key={`r:${x.id}`} plain onPress={noop}>
                  <Text bold={isOn} dimColor={!isOn}>{line}</Text>
                </Button>
              )}
              <Text key={`s:${x.id}`}> </Text>
              <Button key={`${x.group === 'hidden' ? 'u' : 'h'}:${x.id}`} label={x.group === 'hidden' ? '되살리기' : '버리기'} dimColor onPress={noop} />
            </Box>
          ))
          if (x.last) push(`t:${x.id}`, <Text key={`t:${x.id}`} dimColor>{fit(`      └ ${x.last}`, listCols)}</Text>)
        }
      }
    }

    // 고정 머리(안내·조건·상태)와 고정 꼬리(결과·버튼) 사이에 목록 창을 둔다
    const status = d.status === 'loading' ? <Text key="ld" color="yellow">{fit('세션 목록을 읽는 중입니다… (20초쯤 걸립니다)', cols)}</Text>
      : d.status === 'error' ? <Text key="er" color="red">{fit(`목록을 읽지 못했습니다: ${d.error}`, cols)}</Text>
      : d.status === 'idle' && !d.rows.length ? <Text key="id" color="yellow">{fit('왼쪽 대화에서 기간·옮길 곳·여는 방식을 고르면 여기에 세션 목록이 나옵니다.', cols)}</Text>
      : null
    const headRows = 1 + (d.target ? 2 : 0) + (status ? 1 : 0) + 1
    const barRows = cols >= 64 ? 1 : 2
    const footRows = (res ? res.lines.length : 0) + 1 + barRows + 1
    const height = Math.max(3, (e.props.scroll?.bodyRows ?? 30) - headRows - footRows)
    const total = lines.length
    const maxTop = Math.max(0, total - height)
    const t = Math.min(await read($, top), maxTop)
    lastList = { total, height }
    const view = lines.slice(t, t + height)
    const canScroll = total > height
    const thumb = canScroll ? Math.max(1, Math.round((height * height) / total)) : 0
    const thumbAt = canScroll ? Math.round((t / maxTop) * (height - thumb)) : 0
    const bar = Array.from({ length: Math.min(height, Math.max(total, 1)) }, (_, i) =>
      !canScroll ? ' ' : i >= thumbAt && i < thumbAt + thumb ? '┃' : '│')

    return (
      <Box flexDirection="column">
        <Text key="help" dimColor>{fit('옮길 세션은 모두 체크돼 있습니다. 빼고 싶은 세션만 눌러 체크를 푸세요. [버리기]를 누른 세션은 다음부터 목록에 나오지 않습니다.', cols)}</Text>
        {d.target ? <Text key="cv" bold>{fit(`조건: ${spanName(o.days)} · ${TARGET_NAME(o.target)} · ${START_NAME(o.start)}`, cols)}</Text> : null}
        {d.target ? <Text key="ch" dimColor>{fit('조건을 바꾸려면 대화창에 말하세요. 예: "1주로 다시 보여 줘", "바로 시작으로 바꿔 줘"', cols)}</Text> : null}
        {status}
        <Text key="gap1"> </Text>
        <Box key="list" flexDirection="row">
          <Box key="rows" flexDirection="column" width={listCols}>
            {view.map(l => l.node)}
          </Box>
          <Box key="bar" flexDirection="column" width={1}>
            {bar.map((ch, i) => <Text key={`sb${i}`} dimColor={ch === '│'} color={ch === '┃' ? 'cyan' : undefined}>{ch}</Text>)}
          </Box>
        </Box>
        <Text key="pos" dimColor>{canScroll ? fit(`↕ ${t + 1}–${Math.min(total, t + height)} / ${total}줄 · 마우스 휠이나 PgUp·PgDn으로 스크롤`, cols) : ' '}</Text>
        {res ? res.lines.map((l, i) => (
          <Text key={`rl${i}`} color={res.status === 'error' ? 'red' : res.status === 'running' ? 'yellow' : 'green'}>{fit(l, cols)}</Text>
        )) : null}
        <Box key="btns" flexDirection="row" flexWrap="wrap">
          <Button key="go" label={busy ? '옮기는 중…' : `${TARGET_NAME(o.target)}(으)로 ${chosen.size}개 옮기기`} variant="primary" onPress={noop} />
          <Text key="g1"> </Text>
          <Button key="all" label="모두 다시 체크" onPress={noop} />
          <Text key="g2"> </Text>
          <Button key="reload" label="새로고침" onPress={noop} />
          <Text key="g3"> </Text>
          <Button key="close" label="✕ 닫기" role="dismiss" onPress={noop} />
        </Box>
      </Box>
    )
  })
}
