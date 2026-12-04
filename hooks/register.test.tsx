import { expect, test } from 'claude-code/testing'

const PANE = {
  plugin: 'herdin',
  component: 'Pane',
  requestId: 'herdin',
  props: {
    title: 'herdin · 세션 옮기기',
    isFocused: false,
    bodyColumns: 90,
    placement: 'dock',
    scroll: { offset: 0, bodyRows: 40 },
    view: {},
  },
} as const

const ROWS = [
  { id: 'aaaaaaaa-1', kind: 'claude', group: 'pick', days: 0.2, title: '주차 해결 아이디어', cwd: '/w/a', folder: '~/a', flags: ['idle', '핀'], why: [], last: 'AI: 등록해 달라' },
  { id: 'bbbbbbbb-2', kind: 'codex', group: 'pick', days: 1.4, title: '릴레이 감시 끄기', cwd: '/w/a', folder: '~/a', flags: [], why: [], last: '' },
  { id: 'cccccccc-3', kind: 'claude', group: 'old', days: 9, title: '오래된 일', cwd: '/w/b', folder: '~/b', flags: [], why: [], last: '' },
  { id: 'eeeeeeee-5', kind: 'claude', group: 'attention', days: 36, title: '오래된 확인 필요', cwd: '/w/d', folder: '~/d', flags: ['closed', '주의'], why: [], last: '' },
  { id: 'dddddddd-4', kind: 'claude', group: 'excluded', days: 0, title: '스케줄', cwd: '/w/c', folder: '~/c', flags: [], why: ['스케줄 실행'], last: '' },
]
const doc: { target: string; days: number | null; start: string } = { target: 'ovis', days: 3, start: 'later' }
const REVIEW = 'python3 /x/scripts/herdin.py review --json --days 3 --target ovis --out /tmp/r.json'

function engine(on: any, calls: string[][], files: Record<string, string>, prompts: string[], placed = true) {
  doc.days = 3; doc.start = 'later'
  on('ui.open', () => ({ value: { isPlaced: placed } }))
  on('ui.toast', () => ({ value: undefined }))
  on('prompt.submit', (_: any, e: any) => { prompts.push(e.text); return { text: e.text } })
  on('fs.read', () => ({ value: JSON.stringify({ ...doc, rows: ROWS }) }))
  on('fs.write', (_: any, e: any) => { files[e.path] = e.text; return { value: undefined } })
  on('tool.call', () => {
    const text = JSON.stringify({ file: '/tmp/r.json', target: 'ovis', days: 3, counts: { pick: 2 } })
    return { result: { stdout: text, stderr: '' }, text }
  })
  on('process.run', (_: any, e: any) => {
    const args = e.argv.slice(e.argv.findIndex((x: string) => x.endsWith('herdin.py')) + 1)
    calls.push(args)
    const ok = (o: unknown) => ({ value: { exitCode: 0, stdout: JSON.stringify(o), stderr: '' } })
    if (args[0] === 'envs') return ok({ targets: [{ target: 'ovis', ready: true, note: '' }, { target: 'hc', ready: true, note: '' }] })
    if (args[0] === 'review') return ok({ target: 'ovis', days: 3, rows: ROWS })
    if (args[0] === 'hide') return ok({ hidden: 1 })
    if (args[0] === 'apply') return ok({ target: 'ovis', start: 'later', results: [{ id: 'aaaaaaaa-1', status: 'STAGED' }] })
    return { value: { exitCode: 1, stdout: '', stderr: 'unknown' } }
  })
}

for (const surface of ['terminal', 'desktop'] as const) {
  test(`/herdin의 세션 검토 단계에서 패널이 뜨고, 뺄 것만 해제해 옮긴다 (${surface})`, async ($, on) => {
    const calls: string[][] = []
    const files: Record<string, string> = {}
    const prompts: string[] = []
    engine(on, calls, files, prompts)

    // 스킬이 정리 명령을 실행하면 패널이 열렸다는 표시가 모델에게 붙는다
    const ran: any = await $.tool.call({ tool: 'Bash', command: REVIEW })
    expect((ran.context ?? []).join(' ')).toContain('HERDIN_PANEL_OPENED')

    const ui = await $.ui.mount({ ...PANE, surface })
    // 후보 두 줄이 기본으로 모두 체크돼 있다
    expect((await ui.find({ type: 'Button', key: 'go' }))?.text).toBe('Ovis(으)로 2개 옮기기')

    // 한 줄은 해제, 한 줄은 버림 — 버린 줄은 옮기는 수에서 빠진다
    await ui.press({ key: 'r:bbbbbbbb-2' })
    expect((await ui.find({ type: 'Button', key: 'go' }))?.text).toBe('Ovis(으)로 1개 옮기기')
    await ui.press({ key: 'h:bbbbbbbb-2' })
    expect(calls.some(c => c[0] === 'hide' && c.includes('bbbbbbbb-2'))).toBe(true)
    expect(await ui.find({ type: 'Text', text: /버린 세션 1개/ })).toBeDefined()

    // 옮기기: 남은 한 줄만 계획에 들어가고, 결과가 세션에 메시지로 돌아간다
    await ui.press({ key: 'go' })
    const apply = calls.find(c => c[0] === 'apply')!
    expect(apply.slice(-2)).toEqual(['--start', 'later'])
    const plan = JSON.parse(Object.values(files)[0]!)
    expect(plan.sessions.map((s: any) => s.id)).toEqual(['aaaaaaaa-1'])
    expect(prompts[0]).toContain('[herdin 패널] Ovis(으)로 옮기기를 마쳤습니다')
    expect(prompts[0]).toContain('명령 입력 1개')
    await ui.unmount()
  })
}

test('조건은 인터뷰 값을 보여 주기만 하고, 다시 읽어도 해제가 남고, 폴더 머리로 한꺼번에 켜고 끈다', async ($, on) => {
  const calls: string[][] = []
  engine(on, calls, {}, [])
  await $.tool.call({ tool: 'Bash', command: REVIEW })
  const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  expect(await ui.find({ type: 'Text', text: /조건: 최근 3일 · Ovis · 명령만 넣어 두기/ })).toBeDefined()
  expect(await ui.find({ type: 'Button', key: 'p:7' })).toBeUndefined()
  await ui.press({ key: 'r:aaaaaaaa-1' })
  // 대화에서 조건을 바꿔 다시 읽으면(1주·바로 시작) 조건 줄이 바뀌고, 해제한 세션은 해제된 채로 남는다
  doc.days = 7; doc.start = 'now'
  await $.tool.call({ tool: 'Bash', command: REVIEW.replace('--days 3', '--days 7 --start now') })
  expect(await ui.find({ type: 'Text', text: /조건: 최근 1주 · Ovis · 바로 시작/ })).toBeDefined()
  expect((await ui.find({ type: 'Button', key: 'go' }))?.text).toBe('Ovis(으)로 1개 옮기기')
  // 일부만 켜진 폴더는 머리를 누르면 모두 켜지고, 다시 누르면 모두 꺼진다
  await ui.press({ key: 'f:pick:~/a' })
  expect((await ui.find({ type: 'Button', key: 'go' }))?.text).toBe('Ovis(으)로 2개 옮기기')
  await ui.press({ key: 'f:pick:~/a' })
  expect((await ui.find({ type: 'Button', key: 'go' }))?.text).toBe('Ovis(으)로 0개 옮기기')
  await ui.press({ key: 'all' })
  expect((await ui.find({ type: 'Button', key: 'go' }))?.text).toBe('Ovis(으)로 2개 옮기기')
  await ui.unmount()
})

test('패널을 그릴 곳이 없으면 표시를 붙이지 않아 스킬이 정리표로 간다', async ($, on) => {
  engine(on, [], {}, [], false)
  const ran: any = await $.tool.call({ tool: 'Bash', command: REVIEW })
  expect((ran.context ?? []).join(' ')).not.toContain('HERDIN_PANEL_OPENED')
})

test('창이 좁으면 입력창 위 줄과 토스트로 알리고, [패널 열기]로 연다', async ($, on) => {
  const toasts: string[] = []
  let opens = 0
  on('ui.open', () => { opens += 1; return opens === 1 ? { value: { isPlaced: false, reason: 'unasked below 144 columns (now 120)' } } : { value: { isPlaced: true } } })
  on('ui.toast', (_: any, e: any) => { toasts.push(String(e.text ?? e)); return { value: undefined } })
  on('fs.read', () => ({ value: JSON.stringify({ target: 'ovis', days: 3, rows: ROWS }) }))
  on('tool.call', () => { const text = JSON.stringify({ file: '/tmp/r.json' }); return { result: { stdout: text, stderr: '' }, text } })
  on('process.run', () => ({ value: { exitCode: 0, stdout: '{"targets":[]}', stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }))
  const ran: any = await $.tool.call({ tool: 'Bash', command: REVIEW })
  expect((ran.context ?? []).join(' ')).toContain('패널 열기')
  expect(toasts.join(' ')).toContain('창이 좁아')
  const ui = await $.ui.mount({ plugin: 'herdin', surface: 'terminal', component: 'AbovePrompt', props: { maxRows: 4, bodyColumns: 100, scroll: { offset: 0, bodyRows: 4 }, view: {} } } as any)
  expect(await ui.find({ type: 'Text', text: /창이 좁아 패널이 가려짐/ })).toBeDefined()
  await ui.press({ key: 'band-open' })
  expect(opens).toBe(2)
  expect(await ui.find({ type: 'Button', key: 'band-open' })).toBeUndefined()
  await ui.unmount()
})

test('기간 밖 확인 필요 세션은 따로 접힌 칸에 체크 없이 나오고, 펼쳐 체크하면 옮길 수에 더해진다', async ($, on) => {
  engine(on, [], {}, [])
  await $.tool.call({ tool: 'Bash', command: REVIEW })
  const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  expect(await ui.find({ type: 'Text', text: /▸ 기간 밖이지만 확인 필요로 표시된 세션 1개 · 0개 선택/ })).toBeDefined()
  expect((await ui.find({ type: 'Button', key: 'go' }))?.text).toBe('Ovis(으)로 2개 옮기기')
  await ui.press({ key: 'g:attention' })
  await ui.press({ key: 'r:eeeeeeee-5' })
  expect((await ui.find({ type: 'Button', key: 'go' }))?.text).toBe('Ovis(으)로 3개 옮기기')
  await ui.unmount()
})

test('목록이 창보다 길면 스크롤바와 위치 줄이 그려지고, 버튼 줄은 늘 보인다', async ($, on) => {
  engine(on, [], {}, [])
  await $.tool.call({ tool: 'Bash', command: REVIEW })
  const small = { ...PANE, props: { ...PANE.props, scroll: { offset: 0, bodyRows: 12 } } }
  const ui = await $.ui.mount({ ...small, surface: 'terminal' } as any)
  // 머리(안내·조건 2줄·빈 줄)와 꼬리 버튼은 늘 보이고, 목록은 창 높이만큼만 보인다
  expect(await ui.find({ type: 'Text', text: /^↕ 1–/ })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: '┃' })).toBeDefined()
  expect(await ui.find({ type: 'Button', key: 'go' })).toBeDefined()
  await ui.unmount()
})

test('다른 Bash 명령은 건드리지 않는다', async ($, on) => {
  engine(on, [], {}, [])
  const ran: any = await $.tool.call({ tool: 'Bash', command: 'ls' })
  expect(ran.context ?? []).toEqual([])
})
