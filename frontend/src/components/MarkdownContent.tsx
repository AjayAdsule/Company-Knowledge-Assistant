import { useState, type ReactNode } from 'react'
import type { Citation, FusedChunk } from '../types'

type MarkdownContentProps = {
  content: string
  citations?: Citation[]
  chunks?: FusedChunk[]
}

function resolveRef(
  refNum: number,
  citations?: Citation[],
  chunks?: FusedChunk[],
): { source: string; page: number } | null {
  const chunk = chunks?.[refNum - 1]
  if (chunk) return { source: chunk.source, page: chunk.page }
  const citation = citations?.[refNum - 1]
  if (citation) return { source: citation.source, page: citation.page }
  return null
}

function InlineCiteGroup({
  refs,
  citations,
  chunks,
}: {
  refs: number[]
  citations?: Citation[]
  chunks?: FusedChunk[]
}) {
  const [expanded, setExpanded] = useState(false)
  const validRefs = refs.filter((num) => resolveRef(num, citations, chunks) !== null)
  if (validRefs.length === 0) return null

  const needsCollapse = validRefs.length > 2 && !expanded
  const visible = needsCollapse ? validRefs.slice(0, 2) : validRefs
  const hiddenCount = validRefs.length - visible.length

  return (
    <span className="md-cite-group" aria-label="Inline citations">
      {visible.map((num, idx) => {
        const ref = resolveRef(num, citations, chunks)!
        const label = `${ref.source} — p. ${ref.page}`
        return (
          <span
            key={`${num}-${idx}`}
            className="md-cite-pill"
            title={label}
            aria-label={`Citation ${num}: ${label}`}
          >
            {num}
          </span>
        )
      })}
      {needsCollapse && (
        <button
          type="button"
          className="md-cite-pill md-cite-more"
          onClick={() => setExpanded(true)}
          title={`Show ${hiddenCount} more ${hiddenCount === 1 ? 'citation' : 'citations'}`}
          aria-label={`Show ${hiddenCount} more citations`}
        >
          …
        </button>
      )}
    </span>
  )
}

type ListBlock = {
  type: 'ul' | 'ol'
  items: { text: string; children: ListBlock[] }[]
}

type Block =
  | { type: 'heading'; level: 1 | 2 | 3 | 4; text: string }
  | { type: 'paragraph'; text: string }
  | { type: 'blockquote'; lines: string[] }
  | { type: 'table'; headers: string[]; rows: string[][] }
  | { type: 'hr' }
  | ListBlock

const LIST_ITEM_RE = /^(\s*)([-*•]|\d+[.)])\s+(.*)$/
const HEADING_RE = /^(#{1,4})\s+(.*)$/
const HR_RE = /^(\*{3,}|-{3,}|_{3,})\s*$/
const BLOCKQUOTE_RE = /^>\s?(.*)$/
const TABLE_SEP_RE = /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)+\|?\s*$/

function splitTableRow(line: string): string[] {
  const trimmed = line.trim().replace(/^\|/, '').replace(/\|$/, '')
  return trimmed.split('|').map((cell) => cell.trim())
}

function renderInline(
  text: string,
  keyPrefix: string,
  citations?: Citation[],
  chunks?: FusedChunk[],
): ReactNode[] {
  const nodes: ReactNode[] = []
  let remaining = text
  let idx = 0
  const hasRefs = Boolean(citations?.length || chunks?.length)

  // Match **bold**, __bold__, `code`, *italic*, _italic_, or consecutive [1] [2] citation markers
  const tokenRe = hasRefs
    ? /(\*\*[^*\n]+?\*\*|__[^_\n]+?__|`[^`\n]+?`|\*[^*\n]+?\*|_[^_\n]+?_|(?:\[\d+\](?:[ \t]*\[\d+\])*))/
    : /(\*\*[^*\n]+?\*\*|__[^_\n]+?__|`[^`\n]+?`|\*[^*\n]+?\*|_[^_\n]+?_)/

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

    if (hasRefs && token.startsWith('[') && token.endsWith(']')) {
      const nums = Array.from(token.matchAll(/\[(\d+)\]/g), (m) => Number(m[1]))
      nodes.push(
        <InlineCiteGroup key={key} refs={nums} citations={citations} chunks={chunks} />,
      )
    } else if (
      (token.startsWith('**') && token.endsWith('**')) ||
      (token.startsWith('__') && token.endsWith('__'))
    ) {
      nodes.push(
        <strong key={key}>{renderInline(token.slice(2, -2), key, citations, chunks)}</strong>,
      )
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
      nodes.push(
        <em key={key}>{renderInline(token.slice(1, -1), key, citations, chunks)}</em>,
      )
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

    if (trimmed.includes('|') && i + 1 < lines.length && TABLE_SEP_RE.test(lines[i + 1])) {
      const headers = splitTableRow(trimmed)
      const rows: string[][] = []
      i += 2
      while (i < lines.length) {
        const rowTrim = lines[i].trim()
        if (!rowTrim || !rowTrim.includes('|')) break
        const cells = splitTableRow(rowTrim)
        while (cells.length < headers.length) cells.push('')
        rows.push(cells.slice(0, headers.length))
        i++
      }
      if (headers.length > 0) {
        blocks.push({ type: 'table', headers, rows })
        continue
      }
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
        LIST_ITEM_RE.test(curr) ||
        (currTrim.includes('|') && i + 1 < lines.length && TABLE_SEP_RE.test(lines[i + 1]))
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

function renderList(
  block: ListBlock,
  keyPrefix: string,
  citations?: Citation[],
  chunks?: FusedChunk[],
): ReactNode {
  const ListTag = block.type
  return (
    <ListTag key={keyPrefix} className={`md-list md-${block.type}`}>
      {block.items.map((item, idx) => {
        const itemKey = `${keyPrefix}-li-${idx}`
        return (
          <li key={itemKey} className="md-list-item">
            {renderInline(item.text, itemKey, citations, chunks)}
            {item.children.map((child, childIdx) =>
              renderList(child, `${itemKey}-sub-${childIdx}`, citations, chunks),
            )}
          </li>
        )
      })}
    </ListTag>
  )
}

export function MarkdownContent({ content, citations, chunks }: MarkdownContentProps) {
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
                {renderInline(block.text, key, citations, chunks)}
              </Tag>
            )
          }
          case 'paragraph':
            return (
              <p key={key} className="md-paragraph">
                {renderInline(block.text, key, citations, chunks)}
              </p>
            )
          case 'blockquote':
            return (
              <blockquote key={key} className="md-blockquote">
                {block.lines.map((line, lineIdx) => (
                  <p key={`${key}-q-${lineIdx}`}>
                    {renderInline(line, `${key}-q-${lineIdx}`, citations, chunks)}
                  </p>
                ))}
              </blockquote>
            )
          case 'hr':
            return <hr key={key} className="md-hr" />
          case 'table':
            return (
              <div key={key} className="md-table-wrap">
                <table className="md-table">
                  <thead>
                    <tr>
                      {block.headers.map((header, colIdx) => (
                        <th key={`${key}-th-${colIdx}`}>
                          {renderInline(header, `${key}-th-${colIdx}`, citations, chunks)}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {block.rows.map((row, rowIdx) => (
                      <tr key={`${key}-tr-${rowIdx}`}>
                        {row.map((cell, colIdx) => (
                          <td key={`${key}-td-${rowIdx}-${colIdx}`}>
                            {renderInline(cell, `${key}-td-${rowIdx}-${colIdx}`, citations, chunks)}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )
          case 'ul':
          case 'ol':
            return renderList(block, key, citations, chunks)
        }
      })}
    </div>
  )
}
