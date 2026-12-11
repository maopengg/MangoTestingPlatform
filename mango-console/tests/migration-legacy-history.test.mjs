import assert from 'node:assert/strict'
import test from 'node:test'
import { ref } from 'vue'
import { harness, method } from './helpers/case-details-harness.mjs'
import path from 'node:path'

test('当前配置结果读取排除迁移前历史，并保留所选版本隔离', async () => {
  for (const releaseId of [null,77]) {
    let query
    const latest = method('getLatestCaseExecutionResult', {
      apiCaseId: ref(1), selectedExecutionVersion: ref(releaseId ? {releaseId} : null),
      getExecutionResultList: async value => { query=value; return {data:[]} },
    })
    assert.equal(await latest(), null)
    assert.equal(query.current_configuration_only, 1)
    if (releaseId) assert.equal(query.release_id, releaseId)
    else assert.equal(query.api_case_editing, 1)
  }
})

test('历史记录在版本无法确认时显示版本未记录', () => {
  const filename=path.resolve('src/components/reports/ApiTestReport.vue')
  const h=harness('ApiTestReport','activeTab',{filename,props:{resultData:{status:1}}})
  try {
    const {historyRecords,historyVersionText}=h.load('../../../../components/business/execution/execution-history.ts')
    const result=historyRecords({code:200,data:[{id:1,target_type:'api_case',target_id:1,
      revision_id:null,release_id:null,migration_legacy:true}]})[0]
    assert.equal(historyVersionText(result),'版本未记录')
  } finally {h.close()}
})
