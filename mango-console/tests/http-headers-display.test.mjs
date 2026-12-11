import assert from 'node:assert/strict'
import test from 'node:test'
import * as jsonc from 'jsonc-parser'
import { loadModule } from './helpers/auth-config-harness.mjs'

const lossless = loadModule('src/utils/serialization/lossless-json.ts', { 'jsonc-parser': jsonc })
const { readHttpHeaders, formatHttpHeaderValue } = loadModule('src/components/display/http-headers.ts', {
  '@/utils/serialization/lossless-json': lossless,
})

test('header values render as text while copying preserves original JSON values and types', () => {
  const display = readHttpHeaders('{"x-id":9007199254740993,"x-empty":"","x-values":["a","b"]}')
  assert.deepEqual(display.rows.map(row => row.name), ['x-id', 'x-empty', 'x-values'])
  assert.deepEqual(display.rows.map(row => formatHttpHeaderValue(row.value)), ['9007199254740993', '""', 'a\nb'])
  assert.equal(lossless.stringifyLosslessJson(display.payload), '{"x-id":9007199254740993,"x-empty":"","x-values":["a","b"]}')
})

test('ordered header lists retain repeated names and their original JSON array', () => {
  const source = [['set-cookie', 'a=1'], { name: 'set-cookie', value: 'b=2' }]
  const display = readHttpHeaders(source)
  assert.deepEqual(display.rows, [{ name: 'set-cookie', value: 'a=1' }, { name: 'set-cookie', value: 'b=2' }])
  assert.equal(lossless.stringifyLosslessJson(display.payload), JSON.stringify(source))
})

test('empty headers and opaque historical text remain distinguishable', () => {
  for (const input of [null, undefined, '', '  ', '{}', '{}\n', []]) {
    const display = readHttpHeaders(input)
    assert.deepEqual(display.rows, [])
    assert.equal(display.raw, '')
  }
  const display = readHttpHeaders('old raw header text')
  assert.equal(display.raw, 'old raw header text')
  assert.equal(lossless.stringifyLosslessJson(display.payload), '"old raw header text"')
})
