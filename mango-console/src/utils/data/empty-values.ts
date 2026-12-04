export function convertEmptyStringToNull(obj: Record<string, unknown>): Record<string, unknown> {
  for (const key in obj) {
    if (obj[key] === '') {
      obj[key] = null
    }
  }
  return obj
}
