import type { EndpointEffect, EndpointGroup, EndpointOverrides, EndpointPermission } from '@/api/user/role-types'

const isObject = (value: unknown): value is Record<string, unknown> => !!value && typeof value === 'object' && !Array.isArray(value)
const strings = (value: unknown): value is string[] => Array.isArray(value) && value.every(item => typeof item === 'string')
export function parseEndpointPermissions(groups: unknown, overrides: unknown): { groups: EndpointGroup[]; overrides: EndpointOverrides } {
  if (!Array.isArray(groups) || !isObject(overrides)) throw new Error('接口权限格式异常，请重新加载')
  const result = groups.map(group => {
    if (!isObject(group) || typeof group.menu_key !== 'string' || !Array.isArray(group.endpoints)) throw new Error('接口分组格式异常')
    const endpoints = group.endpoints.map((value: unknown): EndpointPermission => {
      if (!isObject(value) || typeof value.id !== 'string' || !/^(http|mcp)\.[a-f0-9]{64}$/.test(value.id) ||
        (value.protocol !== 'http' && value.protocol !== 'mcp') || typeof value.name !== 'string' ||
        typeof value.method !== 'string' || typeof value.description !== 'string' ||
        typeof value.fixed !== 'boolean' || typeof value.fixed_enabled !== 'boolean' || typeof value.fixed_reason !== 'string' ||
        !strings(value.urls)) throw new Error('接口条目格式异常')
      const { id, protocol, name, method, description, fixed, fixed_enabled, fixed_reason, urls } = value
      return { ...value, id, protocol, name, method, description, fixed, fixed_enabled, fixed_reason, urls }
    })
    return { menu_key: group.menu_key, endpoints }
  })
  const entries = Object.entries(overrides)
  if (!entries.every((entry): entry is [string, EndpointEffect] =>
    /^(http|mcp)\.[a-f0-9]{64}$/.test(entry[0]) && (entry[1] === 'endpoint_allow' || entry[1] === 'endpoint_deny')
  )) throw new Error('接口覆盖格式异常')
  return { groups: result, overrides: Object.fromEntries(entries) }
}
