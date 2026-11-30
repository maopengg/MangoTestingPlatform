export interface UiElementCheckSession {
  start(elementId: string | number, workspaceId?: string): number
  bindCheckId(token: number, checkId: string | number): boolean
  accept(result: Record<string, unknown> | null | undefined): boolean
  cancel(token?: number): boolean
  isActive(token?: number): boolean
}

interface ActiveCheck {
  token: number
  elementId: string
  workspaceId: string
  checkId: string
}

export function createUiElementCheckSession(): UiElementCheckSession {
  let sequence = 0
  let current: ActiveCheck | null = null

  function start(elementId: string | number, workspaceId = '') {
    current = {
      token: ++sequence,
      elementId: String(elementId ?? ''),
      workspaceId: String(workspaceId ?? ''),
      checkId: '',
    }
    return current.token
  }

  function bindCheckId(token: number, checkId: string | number) {
    if (!current || current.token !== token) return false
    current.checkId = String(checkId || '')
    return true
  }

  function accept(result: Record<string, unknown> | null | undefined) {
    if (!current || !result) return false
    if (
      current.workspaceId &&
      result.workspace_id &&
      String(result.workspace_id) !== current.workspaceId
    ) {
      return false
    }
    if (
      current.elementId &&
      String(result.element_id ?? '') !== current.elementId
    ) {
      return false
    }
    if (current.checkId && String(result.check_id || '') !== current.checkId) {
      return false
    }
    current = null
    return true
  }

  function cancel(token?: number) {
    if (!current || (token != null && current.token !== token)) return false
    current = null
    return true
  }

  function isActive(token?: number) {
    return Boolean(current && (token == null || current.token === token))
  }

  return {
    start,
    bindCheckId,
    accept,
    cancel,
    isActive,
  }
}
