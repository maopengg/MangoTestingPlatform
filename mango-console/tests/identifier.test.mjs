import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import ts from 'typescript'

const source = readFileSync(new URL('../src/utils/identifier.ts', import.meta.url), 'utf8')
const { outputText } = ts.transpileModule(source, {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
})

function loadUuid(crypto) {
  const exports = {}
  new Function('exports', 'globalThis', outputText)(exports, { crypto })
  return exports.uuid
}

test('uses the native UUID method when the browser exposes it', () => {
  const native = '00000000-0000-4000-8000-000000000001'
  const crypto = {
    randomUUID() {
      assert.equal(this, crypto)
      return native
    },
  }
  assert.equal(loadUuid(crypto)(), native)
})

test('on HTTP, fills all 16 bytes with browser randomness and sets the UUID v4 bits', () => {
  const crypto = {
    getRandomValues(bytes) {
      assert.equal(this, crypto)
      assert.ok(bytes instanceof Uint8Array)
      assert.equal(bytes.length, 16)
      bytes.set([0, 1, 2, 3, 4, 5, 0xf6, 7, 0xff, 9, 10, 11, 12, 13, 14, 15])
      return bytes
    },
  }
  assert.equal(loadUuid(crypto)(), '00010203-0405-4607-bf09-0a0b0c0d0e0f')
})
