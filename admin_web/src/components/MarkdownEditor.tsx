import { useMemo } from 'react'
import DOMPurify from 'dompurify'
import { marked } from 'marked'

interface MarkdownEditorProps {
  value: string
  onChange: (value: string) => void
}

marked.use({
  breaks: true,
  gfm: true,
})

export function MarkdownEditor({ value, onChange }: MarkdownEditorProps) {
  const sanitizedPreview = useMemo(() => {
    const renderedMarkdown = marked.parse(value || '') as string
    return DOMPurify.sanitize(renderedMarkdown)
  }, [value])

  return (
    <div className="grid min-h-[520px] min-w-0 overflow-hidden rounded-xl border border-slate-200 bg-white lg:grid-cols-2">
      <div className="flex min-h-[520px] flex-col border-b border-slate-200 lg:border-b-0 lg:border-r">
        <div className="border-b border-slate-200 bg-slate-50 px-3 py-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
          Markdown
        </div>
        <textarea
          className="min-h-[480px] flex-1 resize-y border-0 bg-white p-4 font-mono text-sm leading-6 text-slate-900 outline-none focus:ring-2 focus:ring-inset focus:ring-brand"
          onChange={(event) => onChange(event.target.value)}
          spellCheck={false}
          value={value || ''}
        />
      </div>
      <div className="flex min-h-[520px] flex-col">
        <div className="border-b border-slate-200 bg-slate-50 px-3 py-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
          Preview
        </div>
        <div
          className="markdown-preview min-h-[480px] flex-1 overflow-auto break-words p-4 text-sm leading-6 text-slate-800 [overflow-wrap:anywhere]"
          dangerouslySetInnerHTML={{ __html: sanitizedPreview }}
        />
      </div>
    </div>
  )
}
