interface Group {
  title: string
  key: number
}

// 根据title的文字获取key的值
export function getKeyByTitle(groups: Group[], title: string): number {
  const group = groups.find((group) => group.title === title)
  if (group) {
    return group.key
  } else {
    throw new Error(`找不到title为${title}的group`)
  }
}

// 根据key的值获取title

export function getTitleByKey(groups: Group[], key: number): string {
  const group = groups.find((group) => group.key === key)
  if (group) {
    return group.title
  } else {
    throw new Error(`找不到key为${key}的group`)
  }
}
