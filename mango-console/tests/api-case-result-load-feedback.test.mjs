import assert from 'node:assert/strict'
import test from 'node:test'
import { method } from './helpers/case-details-harness.mjs'

test('结果读取失败提示明确错误，静默轮询保持静默，过期失败不提示', async () => {
  for (const [silent, current, expected] of [[false, true, 1], [true, true, 0], [false, false, 0]]) {
    const messages = []
    const refresh = method('refreshSelectedRuntimeResult', {
      nextExecutionResultLoadToken: () => 1,
      isCurrentExecutionResultLoad: () => current,
      latestExecutionResultData: null,
      selectedExecutionResultSummary: { value: null },
      caseSteps: { value: [] }, scenarios: { value: [] },
      getLatestCaseExecutionResult: async () => { throw Error('content unavailable') },
      Message: { error: message => messages.push(message) },
    })
    await refresh(silent)
    assert.equal(messages.length, expected)
    if (expected) assert.match(messages[0], /执行结果读取失败.*历史结果/)
  }
})
