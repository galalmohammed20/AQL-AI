/** Deliberately limited Markdown. No HTML parsing, hyperlinks, images or external resources. */
export type Inline = { kind: 'text' | 'strong' | 'em' | 'code'; text: string }
export type Block =
  | { kind: 'paragraph' | 'heading'; text: string; level?: number }
  | { kind: 'code'; text: string; language: string }
  | { kind: 'list'; ordered: boolean; items: string[] }

export function parseInline(text: string): Inline[] {
  const tokens: Inline[] = []
  const pattern = /`([^`\n]+)`|\*\*([^*\n]+)\*\*|\*([^*\n]+)\*/g
  let offset = 0
  for (const match of text.matchAll(pattern)) {
    const start = match.index ?? 0
    if (start > offset) tokens.push({ kind: 'text', text: text.slice(offset, start) })
    if (match[1] !== undefined) tokens.push({ kind: 'code', text: match[1] })
    else if (match[2] !== undefined) tokens.push({ kind: 'strong', text: match[2] })
    else tokens.push({ kind: 'em', text: match[3] })
    offset = start + match[0].length
  }
  if (offset < text.length) tokens.push({ kind: 'text', text: text.slice(offset) })
  return tokens
}

export function parseMarkdown(source: string): Block[] {
  const blocks: Block[] = []
  const lines = source.replace(/\r\n?/g, '\n').split('\n')
  let paragraph: string[] = []
  let list: Extract<Block, { kind: 'list' }> | null = null
  function flush() {
    if (paragraph.length) blocks.push({ kind: 'paragraph', text: paragraph.join('\n') })
    paragraph = []
    if (list) blocks.push(list)
    list = null
  }
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i]
    const fence = /^ {0,3}```([\w+-]{0,32})\s*$/.exec(line)
    if (fence) {
      flush()
      const code: string[] = []
      while (i + 1 < lines.length && !/^ {0,3}```\s*$/.test(lines[i + 1])) {
        code.push(lines[++i])
      }
      if (i + 1 < lines.length) i++
      blocks.push({ kind: 'code', text: code.join('\n'), language: fence[1] || '' })
      continue
    }
    if (!line.trim()) { flush(); continue }
    const heading = /^(#{1,6})\s+(.+)$/.exec(line)
    if (heading) {
      flush()
      blocks.push({ kind: 'heading', text: heading[2], level: heading[1].length })
      continue
    }
    const bullet = /^\s*(?:([-+*])|(\d+)\.)\s+(.+)$/.exec(line)
    if (bullet) {
      const ordered = Boolean(bullet[2])
      if (!list || list.ordered !== ordered) {
        flush()
        list = { kind: 'list', ordered, items: [] }
      }
      list.items.push(bullet[3])
      continue
    }
    if (list) flush()
    paragraph.push(line)
  }
  flush()
  return blocks
}
