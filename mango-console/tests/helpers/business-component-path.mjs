import { readdirSync } from 'node:fs'
import path from 'node:path'

function walk(directory) {
  return readdirSync(directory, { withFileTypes: true }).flatMap(entry => {
    const file = path.join(directory, entry.name)
    return entry.isDirectory() ? walk(file) : [file]
  })
}

const files = walk(path.resolve('src/components/business'))
export function businessComponentPath(name) {
  const matches = files.filter(file => path.basename(file) === `${name}.vue`)
  if (matches.length !== 1) throw Error(`Expected one business component for ${name}, found ${matches.length}`)
  return matches[0]
}
