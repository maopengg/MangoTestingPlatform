interface ToastStorage { getItem(key: string): string | null; setItem(key: string, value: string): void }

// 只保存事件摘要和时间，不保存通知正文、用户凭据或执行结果。
export function claimFeedbackToast(storage: ToastStorage, scope: string, digest: string, now = Date.now()) {
  const key = `mango:feedback-toast:${scope}`
  try {
    const saved: unknown = JSON.parse(storage.getItem(key) || '[]')
    const entries: [string, number][] = Array.isArray(saved) ? saved.filter(entry =>
      Array.isArray(entry) && typeof entry[0] === 'string' && /^[a-f0-9]{64}$/.test(entry[0]) &&
      typeof entry[1] === 'number' && entry[1] <= now && now - entry[1] < 30 * 60_000) : []
    if (entries.some(([id]) => id === digest)) return false
    storage.setItem(key, JSON.stringify([...entries.slice(-199), [digest, now]]))
  } catch { /* 存储不可用时保留当前页反馈；不影响消息中心或业务链路。 */ }
  return true
}
