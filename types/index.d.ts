export type Group = 'pick' | 'attention' | 'old' | 'excluded' | 'hidden'

export type Row = {
  id: string
  kind: string
  group: Group
  days: number
  title: string
  cwd: string | null
  folder: string
  flags: string[]
  why: string[]
  last: string
}

export type Target = { target: string; ready: boolean; note: string }

export type Opts = { days: number | null; target: string; start: 'later' | 'now' }

export type Data = {
  status: 'idle' | 'loading' | 'ready' | 'error'
  rows: Row[]
  error: string
  /** 이 목록을 만든 기간·대상 */
  days: number | null
  target: string
}

export type Result = {
  status: 'running' | 'done' | 'error'
  lines: string[]
}

declare module 'claude-code' {
  interface PluginState {
    herdin: {
      opts: Opts
      data: Data
      /** 후보 칸에서 사람이 해제한 세션 — 다시 읽어도 해제로 남는다 */
      off: string[]
      /** 후보 밖 칸에서 사람이 체크한 세션 */
      extra: string[]
      open: string[]
      result: Result | null
      /** 입력창 위 한 줄: show = /herdin 진행 중, placed = 패널이 지금 화면에 그려지는가 */
      band: { show: boolean; placed: boolean }
      /** 목록 창의 맨 윗줄(패널이 직접 스크롤한다) */
      top: number
    }
  }
}
