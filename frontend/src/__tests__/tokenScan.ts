import { readdirSync, readFileSync } from 'node:fs'
import { join, relative } from 'node:path'

const SRC = `${process.cwd()}/src`
const SCALE = new Set(['0', '4px', '8px', '12px', '16px', '24px', '32px'])

const walk = (dir: string): string[] =>
  readdirSync(dir, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? (e.name === '__tests__' ? [] : walk(join(dir, e.name))) : [join(dir, e.name)]))

/** Every .vue file under src (tests excluded), as paths relative to src. */
export const vueFiles = () => walk(SRC).filter((f) => f.endsWith('.vue')).map((f) => relative(SRC, f)).sort()

/** Declarations from every <style> block, comments removed, last declaration without a semicolon included. */
function declarations(text: string): { prop: string; value: string }[] {
  return [...text.matchAll(/<style[^>]*>([\s\S]*?)<\/style>/g)].flatMap((block) =>
    [...block[1]!.replace(/\/\*[\s\S]*?\*\//g, '').matchAll(/([a-z-]+)\s*:\s*([^;{}]+)(?:;|(?=\}))/g)].map((m) => ({ prop: m[1]!, value: m[2]!.trim() })),
  )
}

/** Token violations in a file's styles: color literals, off-scale font sizes and spacing. */
export const violations = (file: string) => violationsIn(readFileSync(`${SRC}/${file}`, 'utf8'))

/** Same check over component source text (style blocks only). */
export function violationsIn(text: string): string[] {
  const out: string[] = []
  for (const { prop, value } of declarations(text)) {
    const at = `${prop}: ${value}`
    if (/#[0-9a-fA-F]{3,8}\b|\b(rgb|rgba|hsl|hsla)\(/.test(value)) out.push(`color literal: ${at}`)
    if (prop === 'font-size' && !/^(var\(--text-(xs|sm|md|lg|xl|2xl)\)|inherit)$/.test(value)) out.push(`font size: ${at}`)
    if (prop === 'border-radius' && !/^(var\(--[a-z-]+\)|0|50%|inherit)( (var\(--[a-z-]+\)|0|50%))*$/.test(value)) out.push(`radius: ${at}`)
    if (prop === 'font' && /\d(px|rem|em|%)/.test(value)) out.push(`font shorthand: ${at}`)
    if (/^(margin|padding|gap|row-gap|column-gap)(-|$)/.test(prop)) {
      const literals = value.replace(/var\([^)]*\)/g, ' ').split(/\s+/).filter((t) => /\d/.test(t))
      if (literals.some((t) => !SCALE.has(t))) out.push(`spacing: ${at}`)
    }
  }
  return out
}
