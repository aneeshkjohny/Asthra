/// <reference types="vite/client" />
import ts from 'typescript'
import { expect, test } from 'vitest'

const FILES = import.meta.glob<string>('./**/*.tsx', { query: '?raw', import: 'default', eager: true })

// Title case is for what names something: buttons, menus, tabs, headings, fields and tips.
// Whole sentences (hints, messages, placeholders) are written like sentences.
const NAMES_SOMETHING = /^(button|h[1-6]|label|legend|dt)$|\b(btn|tip|conv-group-label|convmenu-label|skill-panel-head)\b/
const EXPLAINS = /\b(hint|skill-panel-sub|skills-row-desc|model-about)\b/
const SMALL = new Set(['a', 'an', 'and', 'as', 'at', 'but', 'by', 'for', 'from', 'in', 'of', 'on', 'or', 'the', 'to', 'with'])

function wrong(text: string, whole: boolean): boolean {
  const words = text.trim().split(/[\s(]+/).filter(Boolean)
  if (/\.$/.test(text.trim())) return false // a sentence
  return words.some((word, i) => /^[a-z]/.test(word) && (!SMALL.has(word) || (whole && (i === 0 || i === words.length - 1))))
}

function labels(file: string, source: string): string[] {
  const tree = ts.createSourceFile(file, source, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX)
  const found: string[] = []
  const check = (node: ts.Node, text: string, whole: boolean) => {
    if (wrong(text, whole)) found.push(`${file}:${tree.getLineAndCharacterOfPosition(node.getStart()).line + 1} ${text.trim()}`)
  }
  const strings = (node: ts.Node | undefined): void => {
    if (!node) return
    if (ts.isStringLiteral(node) || ts.isNoSubstitutionTemplateLiteral(node)) check(node, node.text, true)
    else if (ts.isTemplateExpression(node)) [node.head, ...node.templateSpans.map(s => s.literal)].forEach(part => check(part, part.text, false))
    else if (ts.isConditionalExpression(node)) [node.whenTrue, node.whenFalse].forEach(strings)
    else if (ts.isJsxExpression(node) || ts.isParenthesizedExpression(node)) strings(node.expression)
  }
  const visit = (node: ts.Node, named: boolean): void => {
    if (ts.isJsxElement(node)) {
      const { tagName, attributes } = node.openingElement
      const what = [tagName.getText(), /className="([^"]*)"/.exec(attributes.getText())?.[1] ?? '']
      if (what.some(w => NAMES_SOMETHING.test(w))) named = true
      if (what.some(w => EXPLAINS.test(w))) named = false
      if (named) node.children.forEach(child => ts.isJsxText(child) ? check(child, child.text, node.children.length === 1) : strings(child))
    }
    if (ts.isJsxAttribute(node) && /^(title|aria-label)$/.test(node.name.getText())) strings(node.initializer)
    if (ts.isPropertyAssignment(node) && node.name.getText() === 'title') strings(node.initializer)
    ts.forEachChild(node, child => visit(child, named))
  }
  visit(tree, false)
  return found
}

test('it can tell title case from other text', () => {
  const page = (inside: string) => labels('x.tsx', `const x = <div>${inside}</div>`)
  expect(page('<button>New Chat</button><h2>About Your Data</h2><button title="Back to the Chat" /><div className="hint">Kept as it is</div>')).toEqual([])
  expect(page('<button>New chat</button>')).toEqual(['x.tsx:1 New chat'])
  expect(page('<button><span>{a ? "Save changes" : "Move to"}</span></button>')).toHaveLength(2)
  expect(page('<i aria-label={`Delete the ${name} project`} />')).toHaveLength(1)
})

test('what names something is in title case', () => {
  expect(Object.entries(FILES).flatMap(([file, source]) => labels(file, source))).toEqual([])
})
