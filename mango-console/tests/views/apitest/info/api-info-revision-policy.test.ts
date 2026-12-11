import { getApiInfoVersionLabel, getApiInfoRequestSnapshot } from '../../../../src/views/apitest/info/utils/api-info-version'

function assertEqual(actual: unknown, expected: unknown, message: string) {
  const actualJson = JSON.stringify(actual)
  const expectedJson = JSON.stringify(expected)
  if (actualJson !== expectedJson) {
    throw new Error(`${message}: expected ${expectedJson}, received ${actualJson}`)
  }
}

const version = {
  id: 3, api_info: 1, version_no: null, version_label: '未发布版本', status: 'frozen' as const,
  parent_version: null, create_time: '', published_by: null, published_by_name: null, published_at: null,
}
assertEqual(getApiInfoVersionLabel(version), '未发布版本', 'frozen version label')
assertEqual(
  getApiInfoVersionLabel({
    ...version, version_no: 1, version_label: 'V1', status: 'published',
  }),
  'V1（当前已发布）',
  'release label'
)
assertEqual(
  getApiInfoRequestSnapshot({
    method: 1,
    url: '/open-apis/orders',
    headers: { 'X-Trace': '${trace_id}' },
    params: { tenantId: '${tenant_id}' },
    body_type: 'json',
    body_config: { json: { name: '${order_name}' } },
    ass_schema: { type: 'object' },
    ignored: true,
  }),
  {
    method: 1,
    url: '/open-apis/orders',
    headers: { 'X-Trace': '${trace_id}' },
    params: { tenantId: '${tenant_id}' },
    body_type: 'json',
    body_config: { json: { name: '${order_name}' } },
    ass_schema: { type: 'object' },
  },
  'comparison only shows executable request contract fields'
)
