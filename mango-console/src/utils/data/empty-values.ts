export function convertEmptyStringToNull(obj: any): any {
  for (const key in obj) {
    if (obj[key] === '') {
      obj[key] = null
    }
  }
  return obj
}
