import { readApiOptionResponse } from '@/api/option-response'
import { deleted, get, post, put } from '@/api/http'
import type { RoleCreate, RoleId, RoleOption, RolePermissionSelection, RolePermissionSnapshot, RolePermissionUpdate, RoleQuery, RoleRecord, RoleUpdate } from './role-types'

export function getUserAllRole() {
  return get<RoleOption[]>({
    url: '/user/role/all',
    data: () => {
      return {}
    },
  }).then(readApiOptionResponse)
}

export function getUserRoleList(data: RoleQuery) {
  return get<RoleRecord[]>({
    url: '/user/role',
    data: () => {
      return data
    },
  })
}

export function postUserRoleList(data: RoleCreate) {
  return post<RoleRecord>({
    url: '/user/role',
    data: () => {
      return data
    },
  })
}

export function putUserRoleList(data: RoleUpdate) {
  return put<RoleRecord>({
    url: '/user/role',
    data: () => {
      return data
    },
  })
}

export function deleteUserRoleList(id: number | string | string[] | number[]) {
  return deleted<null>({
    url: '/user/role',
    data: () => {
      return {
        id: id,
      }
    },
  })
}

export function getUserRolePermission(roleId: RoleId) {
  return get<RolePermissionSnapshot>({
    url: '/user/role/permission',
    data: () => {
      return {
        role_id: roleId,
      }
    },
  })
}

export function putUserRolePermission(data: RolePermissionUpdate) {
  return put<RolePermissionSelection>({
    url: '/user/role/permission',
    data: () => {
      return data
    },
  })
}
