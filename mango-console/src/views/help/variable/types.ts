import type { MethodCatalogGroup, MethodCatalogItem } from '@/api/system/operations/system'

export type MethodParameter = Pick<NonNullable<MethodCatalogItem['parameter']>[number], 'f' | 'n' | 'v'>

export interface MethodItem extends Pick<MethodCatalogItem, 'label' | 'value'> {
  parameter: MethodParameter[]
}

export type MethodClassGroup = MethodCatalogGroup<MethodItem>
export type MethodTypeGroup = MethodCatalogGroup<MethodClassGroup>

export interface MethodMenuGroup extends MethodClassGroup {
  menuKey: string
  typeValue: string
  typeLabel: string
}
