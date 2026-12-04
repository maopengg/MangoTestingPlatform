import { post, type Response } from '@/api/http'

export interface PermissionMenuRoute {
  parentPath?: string
  menuUrl: string
  menuName?: string
  routeName?: string
  hidden?: boolean
  outLink?: string
  affix?: boolean
  cacheable?: boolean
  isRootPath?: boolean
  iconPrefix?: string
  icon?: string
  isBeta?: boolean
  isSingle?: boolean
  localFilePath?: string
  permissionKey?: string
  menuKey?: string
  actions?: Array<{
    permissionKey: string
    permissionName: string
    permissionDescription: string
    permissionType: string
  }>
  children?: Array<PermissionMenuRoute>
}

export interface PermissionMenuSnapshot {
  menus: PermissionMenuRoute[]
  permissions: string[]
  is_super_admin: boolean
}

export function getPermissionMenu(): Promise<Response<PermissionMenuSnapshot>> {
  return post<PermissionMenuSnapshot>({ url: '/menu', data: {} })
}
