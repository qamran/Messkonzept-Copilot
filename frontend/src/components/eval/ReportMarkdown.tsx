import { Fragment, type ReactNode } from 'react'

// MKC-616 (#616 item 1): the runner's Markdown report (`mkc.eval.report`), shown on the eval
// reports page. The runners write a small subset: headings, bullet lists, pipe tables and
// paragraphs, with **bold** and `code` inline. This renders that subset as elements (no HTML from
// the file is ever inserted); anything else is shown as a paragraph of its text.

type Block =
  | { kind: 'heading'; level: number; text: string }
  | { kind: 'list'; items: string[] }
  | { kind: 'table'; head: string[]; rows: string[][] }
  | { kind: 'paragraph'; text: string }

const cells = (line: string) =>
  line
    .trim()
    .replace(/^\|/, '')
    .replace(/\|$/, '')
    .split('|')
    .map((cell) => cell.trim())

const isSeparator = (line: string) => /^\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?$/.test(line.trim())

function blocks(markdown: string): Block[] {
  const found: Block[] = []
  const lines = markdown.split(/\r?\n/)
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i]
    const heading = /^(#{1,6})\s+(.*)$/.exec(line)
    if (line.trim() === '') continue
    if (heading) {
      found.push({ kind: 'heading', level: heading[1].length, text: heading[2] })
    } else if (/^\s*[-*]\s+/.test(line)) {
      const items: string[] = []
      for (; i < lines.length && /^\s*[-*]\s+/.test(lines[i]); i++) items.push(lines[i].replace(/^\s*[-*]\s+/, ''))
      i--
      found.push({ kind: 'list', items })
    } else if (line.trim().startsWith('|')) {
      const rows: string[][] = []
      for (; i < lines.length && lines[i].trim().startsWith('|'); i++) {
        if (!isSeparator(lines[i])) rows.push(cells(lines[i]))
      }
      i--
      found.push({ kind: 'table', head: rows[0] ?? [], rows: rows.slice(1) })
    } else {
      const text = [line]
      while (i + 1 < lines.length && lines[i + 1].trim() !== '' && !/^(#{1,6}\s|\s*\||\s*[-*]\s)/.test(lines[i + 1])) {
        text.push(lines[++i])
      }
      found.push({ kind: 'paragraph', text: text.join(' ') })
    }
  }
  return found
}

/** `**bold**` and `` `code` `` as elements; the rest as text. */
function inline(text: string): ReactNode {
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/)
  return parts.map((part, i) => {
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) return <strong key={i}>{part.slice(2, -2)}</strong>
    if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
      return (
        <code key={i} className="font-mono text-[0.95em]">
          {part.slice(1, -1)}
        </code>
      )
    }
    return <Fragment key={i}>{part}</Fragment>
  })
}

/** The Markdown report as headings, lists, tables and paragraphs. */
export function ReportMarkdown({ markdown }: { markdown: string }) {
  return (
    <div className="space-y-3 text-sm">
      {blocks(markdown).map((block, i) => {
        if (block.kind === 'heading') {
          // Headings sit under the region's own "Report" heading (h3). A section heading starts
          // with "§ " in its own text, so "## Metrics" never reads as the page's "Metrics" row.
          if (block.level <= 1) {
            return (
              <h4 key={i} className="text-base font-semibold">
                {inline(block.text)}
              </h4>
            )
          }
          return (
            <h5 key={i} className="pt-1 font-semibold">
              {'§ '}
              {inline(block.text)}
            </h5>
          )
        }
        if (block.kind === 'list') {
          return (
            <ul key={i} className="list-disc space-y-0.5 pl-5">
              {block.items.map((item, j) => (
                <li key={j}>{inline(item)}</li>
              ))}
            </ul>
          )
        }
        if (block.kind === 'table') {
          return (
            <div key={i} className="overflow-x-auto">
              <table className="w-full border-collapse text-left font-mono text-xs">
                <thead>
                  <tr className="border-b border-line">
                    {block.head.map((cell, j) => (
                      <th key={j} scope="col" className="px-2 py-1 font-medium text-muted-foreground">
                        {inline(cell)}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {block.rows.map((row, j) => (
                    <tr key={j} className="border-b border-line last:border-b-0">
                      {row.map((cell, k) => (
                        <td key={k} className="px-2 py-1 align-top">
                          {inline(cell)}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        }
        return (
          <p key={i} className="max-w-[75ch]">
            {inline(block.text)}
          </p>
        )
      })}
    </div>
  )
}
