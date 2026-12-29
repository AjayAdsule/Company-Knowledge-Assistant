import type { ReactNode } from 'react'

type MarkdownContentProps = {
  content: string
}

type ListBlock = {
  type: 'ul' | 'ol'
  items: { text: string; children: ListBlock[] }[]
}

type Block =
  | { type: 'heading'; level: 1 | 2 | 3 | 4; text: string }
  | { type: 'paragraph'; text: string }
  | { type: 'blockquote'; lines: string[] }
  | { type: 'hr' }
  | ListBlock

const LIST_ITEM_RE = /^(\s*)([-*•]|\d+[.)])\s+(.*)$/
const HEADING_RE = /^(#{1,4})\s+(.*)$/
const HR_RE = /^(\*{3,}|-{3,}|_{3,})\s*$/
const BLOCKQUOTE_RE = /^>\s?(.*)$/

function renderInline(text: string, keyPrefix: string): ReactNode[] {
  const nodes: ReactNode[] = []
  let remaining = text
  let idx = 0

  // Match **bold**, __bold__, `code`, *italic*, or _italic_
  const tokenRe = /(\*\*[^*\n]+?\*\*|__[^_\n]+?__|`[^`\n]+?`|\*[^*\n]+?\*|_[^_\n]+?_)/

  while (remaining.length > 0) {
    const match = tokenRe.exec(remaining)
    if (!match) {
      nodes.push(remaining)
      break
    }

    if (match.index > 0) {
      nodes.push(remaining.slice(0, match.index))
    }

    const token = match[0]
    const key = `${keyPrefix}-${idx++}`

    if (
      (token.startsWith('**') && token.endsWith('**')) ||
      (token.startsWith('__') && token.endsWith('__'))
    ) {
      nodes.push(<strong key={key}>{renderInline(token.slice(2, -2), key)}</strong>)
    } else if (token.startsWith('`') && token.endsWith('`')) {
      nodes.push(
        <code key={key} className="md-inline-code">
          {token.slice(1, -1)}
        </code>,
      )
    } else if (
      (token.startsWith('*') && token.endsWith('*')) ||
      (token.startsWith('_') && token.endsWith('_'))
    ) {
      nodes.push(<em key={key}>{renderInline(token.slice(1, -1), key)}</em>)
    } else {
      nodes.push(token)
    }

    remaining = remaining.slice(match.index + token.length)
  }

  return nodes
}

function parseList(
  lines: string[],
  startIndex: number,
  baseIndent: number,
): { block: ListBlock; nextIndex: number } {
  const firstMatch = LIST_ITEM_RE.exec(lines[startIndex])!
  const listType: 'ul' | 'ol' = /^\d/.test(firstMatch[2]) ? 'ol' : 'ul'
  const items: { text: string; children: ListBlock[] }[] = []
  let i = startIndex

  while (i < lines.length) {
    const raw = lines[i]
    if (!raw.trim()) {
      // Allow a single blank line only if the next non-blank line continues the same list
      let lookahead = i + 1
      while (lookahead < lines.length && !lines[lookahead].trim()) {
        lookahead++
      }
      const nextMatch = lookahead < lines.length ? LIST_ITEM_RE.exec(lines[lookahead]) : null
      if (nextMatch && nextMatch[1].length >= baseIndent) {
        i = lookahead
        continue
      }
      break
    }

    const match = LIST_ITEM_RE.exec(raw)
    if (!match) {
      // Continuation line for the current list item
      if (items.length > 0 && raw.startsWith(' '.repeat(baseIndent + 2))) {
        items[items.length - 1].text += ` ${raw.trim()}`
        i++
        continue
      }
      break
    }

    const indent = match[1].length
    const itemType: 'ul' | 'ol' = /^\d/.test(match[2]) ? 'ol' : 'ul'

    if (indent > baseIndent && items.length > 0) {
      const nested = parseList(lines, i, indent)
      items[items.length - 1].children.push(nested.block)
      i = nested.nextIndex
      continue
    }

    if (indent < baseIndent || itemType !== listType) {
      break
    }

    items.push({ text: match[3].trim(), children: [] })
    i++
  }

  return { block: { type: listType, items }, nextIndex: i }
}

function parseBlocks(content: string): Block[] {
  const lines = content.replace(/\r\n/g, '\n').split('\n')
  const blocks: Block[] = []
  let i = 0

  while (i < lines.length) {
    const line = lines[i]
    const trimmed = line.trim()

    if (!trimmed) {
      i++
      continue
    }

    if (HR_RE.test(trimmed)) {
      blocks.push({ type: 'hr' })
      i++
      continue
    }

    const headingMatch = HEADING_RE.exec(trimmed)
    if (headingMatch) {
      const level = Math.min(headingMatch[1].length, 4) as 1 | 2 | 3 | 4
      blocks.push({ type: 'heading', level, text: headingMatch[2].trim() })
      i++
      continue
    }

    const blockquoteMatch = BLOCKQUOTE_RE.exec(trimmed)
    if (blockquoteMatch) {
      const quoteLines: string[] = []
      while (i < lines.length) {
        const bq = BLOCKQUOTE_RE.exec(lines[i].trim())
        if (!bq) break
        quoteLines.push(bq[1])
        i++
      }
      blocks.push({ type: 'blockquote', lines: quoteLines })
      continue
    }

    const listMatch = LIST_ITEM_RE.exec(line)
    if (listMatch) {
      const parsed = parseList(lines, i, listMatch[1].length)
      blocks.push(parsed.block)
      i = parsed.nextIndex
      continue
    }

    const paraLines: string[] = []
    while (i < lines.length) {
      const curr = lines[i]
      const currTrim = curr.trim()
      if (
        !currTrim ||
        HR_RE.test(currTrim) ||
        HEADING_RE.test(currTrim) ||
        BLOCKQUOTE_RE.test(currTrim) ||
        LIST_ITEM_RE.test(curr)
      ) {
        break
      }
      paraLines.push(currTrim)
      i++
    }
    if (paraLines.length > 0) {
      blocks.push({ type: 'paragraph', text: paraLines.join(' ') })
    }
  }

  return blocks
}

function renderList(block: ListBlock, keyPrefix: string): ReactNode {
  const ListTag = block.type
  return (
    <ListTag key={keyPrefix} className={`md-list md-${block.type}`}>
      {block.items.map((item, idx) => {
        const itemKey = `${keyPrefix}-li-${idx}`
        return (
          <li key={itemKey} className="md-list-item">
            {renderInline(item.text, itemKey)}
            {item.children.map((child, childIdx) =>
              renderList(child, `${itemKey}-sub-${childIdx}`),
            )}
          </li>
        )
      })}
    </ListTag>
  )
}

export function MarkdownContent({ content }: MarkdownContentProps) {
  const blocks = parseBlocks(content)

  if (blocks.length === 0) {
    return null
  }

  return (
    <div className="md-content">
      {blocks.map((block, idx) => {
        const key = `md-${idx}`
        switch (block.type) {
          case 'heading': {
            const Tag = `h${block.level}` as 'h1' | 'h2' | 'h3' | 'h4'
            return (
              <Tag key={key} className={`md-heading md-h${block.level}`}>
                {renderInline(block.text, key)}
              </Tag>
            )
          }
          case 'paragraph':
            return (
              <p key={key} className="md-paragraph">
                {renderInline(block.text, key)}
              </p>
            )
          case 'blockquote':
            return (
              <blockquote key={key} className="md-blockquote">
                {block.lines.map((line, lineIdx) => (
                  <p key={`${key}-q-${lineIdx}`}>{renderInline(line, `${key}-q-${lineIdx}`)}</p>
                ))}
              </blockquote>
            )
          case 'hr':
            return <hr key={key} className="md-hr" />
          case 'ul':
          case 'ol':
            return renderList(block, key)
        }
      })}
    </div>
  )
}
