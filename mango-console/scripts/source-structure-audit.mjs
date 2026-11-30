import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs'
import path from 'node:path'
import ts from 'typescript'
import { parse } from '@vue/compiler-sfc'

const root = path.resolve('src')
const issues = []
const extensions = ['', '.ts', '.tsx', '.js', '.mjs', '.vue', '.json', '.d.ts', '/index.ts', '/index.js', '/index.vue']

function files(directory) {
  return readdirSync(directory, { withFileTypes: true }).flatMap(entry => {
    const target = path.join(directory, entry.name)
    return entry.isDirectory() ? files(target) : [target]
  })
}

function checkReference(file, reference) {
  if (!reference.startsWith('@/') && !reference.startsWith('.')) return
  const pathname = reference.split('?')[0]
  const target = pathname.startsWith('@/')
    ? path.join(root, pathname.slice(2))
    : path.resolve(path.dirname(file), pathname)
  if (!extensions.some(extension => existsSync(target + extension) && statSync(target + extension).isFile())) {
    issues.push(`${path.relative(process.cwd(), file)}: unresolved ${reference}`)
  }
}

const componentNames = new Map()
for (const file of files(root)) {
  if (/\.(?:js|jsx|mjs|cjs)$/.test(file)) issues.push(`${path.relative(root, file)}: application source must use TypeScript`)
  if (!/\.(?:vue|ts|tsx|js|mjs)$/.test(file)) continue
  const content = readFileSync(file, 'utf8')
  let blocks = [content]
  if (file.endsWith('.vue')) {
    const { descriptor, errors } = parse(content, { filename: file })
    for (const script of [descriptor.script, descriptor.scriptSetup].filter(Boolean)) {
      if (!['ts', 'tsx'].includes(script.lang)) issues.push(`${path.relative(root, file)}: Vue scripts must declare lang="ts"`)
    }
    for (const error of errors) issues.push(`${path.relative(root, file)}: ${error.message || error}`)
    blocks = [descriptor.script, descriptor.scriptSetup].filter(Boolean).map(block => block.content)
    // Global registration uses the basename; moving a component must not introduce collisions.
    if (file.startsWith(path.join(root, 'components') + path.sep)) {
      const name = path.basename(file, '.vue')
      if (componentNames.has(name)) issues.push(`Duplicate global component ${name}: ${componentNames.get(name)}, ${file}`)
      componentNames.set(name, file)
    }
  }
  for (const block of blocks) {
    const tree = ts.createSourceFile(file, block, ts.ScriptTarget.Latest, true)
    function visit(node) {
      if ((ts.isImportDeclaration(node) || ts.isExportDeclaration(node)) && node.moduleSpecifier && ts.isStringLiteral(node.moduleSpecifier)) {
        checkReference(file, node.moduleSpecifier.text)
      }
      if (ts.isImportTypeNode(node) && ts.isLiteralTypeNode(node.argument) && ts.isStringLiteral(node.argument.literal)) {
        checkReference(file, node.argument.literal.text)
      }
      if (ts.isCallExpression(node) && node.arguments.length && ts.isStringLiteral(node.arguments[0])) {
        if (node.expression.kind === ts.SyntaxKind.ImportKeyword || (ts.isIdentifier(node.expression) && node.expression.text === 'require')) {
          checkReference(file, node.arguments[0].text)
        }
      }
      ts.forEachChild(node, visit)
    }
    visit(tree)
  }
}

for (const directory of ['hooks', 'components/business']) {
  for (const entry of readdirSync(path.join(root, directory), { withFileTypes: true })) {
    if (entry.isFile()) issues.push(`${directory}/${entry.name}: shared capabilities must have a category`)
  }
}

console.log(`Source structure issues: ${issues.length}`)
for (const issue of issues) console.error(issue)
if (issues.length) process.exitCode = 1
