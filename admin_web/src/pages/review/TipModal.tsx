import { useState } from 'react'
import { useNavigate } from 'react-router-dom'

import { Button } from '../../components/ui/Button'
import { Input } from '../../components/ui/Input'
import { Modal } from '../../components/ui/Modal'
import { Select } from '../../components/ui/Select'
import { Textarea } from '../../components/ui/Textarea'
import { api, getApiErrorMessage } from '../../lib/api'
import type { ApiResponse, Category } from '../../types/api'

interface TipResult {
  status: 'created' | 'exists'
  article_id: string
  title: string
}

interface TipModalProps {
  open: boolean
  categories: Category[]
  onClose: () => void
}

/** Paste a link (tip); the backend reads it, rewrites it into Vietnamese, fact-checks it and opens it in Review. */
export function TipModal({ open, categories, onClose }: TipModalProps) {
  const navigate = useNavigate()
  const [url, setUrl] = useState('')
  const [category, setCategory] = useState('')
  const [note, setNote] = useState('')
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const reset = () => {
    setUrl('')
    setCategory('')
    setNote('')
    setText('')
    setError('')
  }

  const submit = async () => {
    setBusy(true)
    setError('')
    try {
      const response = await api.post<ApiResponse<TipResult>>(
        '/admin/tips',
        { url: url.trim(), category: category || null, editor_note: note.trim() || null, text: text.trim() || null },
        { timeout: 180_000 },
      )
      const result = response.data.data
      reset()
      onClose()
      if (result) {
        navigate(`/review/${result.article_id}`)
      }
    } catch (err) {
      setError(getApiErrorMessage(err, 'Processing failed'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal onClose={busy ? () => undefined : onClose} open={open} title="Add a tip (link)">
      <div className="grid gap-4">
        <Input
          label="Article URL"
          onChange={(event) => setUrl(event.target.value)}
          placeholder="https://www.minv.sk/?tlacove-spravy-1&sprava=..."
          value={url}
        />
        <Select label="Category" onChange={(event) => setCategory(event.target.value)} value={category}>
          <option value="">Automatic</option>
          {categories.map((row) => (
            <option key={row.id} value={row.slug}>
              {row.label_vi}
            </option>
          ))}
        </Select>
        <Input
          label="Note for the AI (optional, angle only - not facts)"
          maxLength={500}
          onChange={(event) => setNote(event.target.value)}
          placeholder="e.g. focus on what it means for nail salon owners"
          value={note}
        />
        <Textarea
          label="Article text (optional - paste it when the page is behind a paywall or on Facebook)"
          maxLength={30000}
          onChange={(event) => setText(event.target.value)}
          value={text}
        />
        {error ? <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p> : null}
        <div className="flex items-center justify-end gap-3">
          {busy ? <span className="text-sm text-slate-500">Reading, rewriting and fact-checking... (up to 1 minute)</span> : null}
          <Button disabled={busy} onClick={onClose} type="button" variant="ghost">
            Cancel
          </Button>
          <Button disabled={busy || url.trim().length < 10} onClick={submit} type="button">
            {busy ? 'Processing...' : 'Create draft'}
          </Button>
        </div>
      </div>
    </Modal>
  )
}
