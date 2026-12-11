import { defineStore } from 'pinia'

export const pinnedBackgroundTasksId = 'mango-pinned-background-tasks'

export interface BackgroundTaskPanelPosition {
  x: number
  y: number
}

interface PanelPreference {
  pinned: boolean
  position: BackgroundTaskPanelPosition | null
}

function readPreference(owner: string): PanelPreference | null {
  try {
    const saved: unknown = JSON.parse(sessionStorage.getItem(`${pinnedBackgroundTasksId}:${owner}`) ?? 'null')
    if (!saved || typeof saved !== 'object' || !('pinned' in saved) || typeof saved.pinned !== 'boolean') return null
    const position = 'position' in saved ? saved.position : null
    if (position && typeof position === 'object' &&
      'x' in position && typeof position.x === 'number' && Number.isFinite(position.x) &&
      'y' in position && typeof position.y === 'number' && Number.isFinite(position.y)) {
      return { pinned: saved.pinned, position: { x: position.x, y: position.y } }
    }
    return { pinned: saved.pinned, position: null }
  } catch {
    return null
  }
}

export const useBackgroundTaskPanel = defineStore('background-task-panel', {
  state: () => ({ owner: '', preference: null as PanelPreference | null }),
  getters: {
    isPinned: (state) => state.preference?.pinned === true,
    position: (state) => state.preference?.position ?? null,
  },
  actions: {
    setOwner(owner: string) {
      this.owner = owner
      this.preference = owner ? readPreference(owner) : null
    },
    setPinned(pinned: boolean) {
      this.savePreference({ pinned, position: this.position })
    },
    rememberPosition(position: BackgroundTaskPanelPosition) {
      if (this.isPinned) this.savePreference({ pinned: true, position })
    },
    savePreference(preference: PanelPreference) {
      if (!this.owner) return
      this.preference = preference
      try {
        sessionStorage.setItem(`${pinnedBackgroundTasksId}:${this.owner}`, JSON.stringify(preference))
      } catch {
        // 会话存储不可用时，固定和拖动仍在当前页面生效。
      }
    },
  },
})
