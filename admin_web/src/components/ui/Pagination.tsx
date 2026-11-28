import { Button } from './Button'

interface PaginationProps {
  page: number
  size: number
  total?: number
  onPageChange: (page: number) => void
}

export function Pagination({ page, size, total = 0, onPageChange }: PaginationProps) {
  const maxPage = Math.max(1, Math.ceil(total / size))

  return (
    <div className="flex items-center justify-between gap-3">
      <p className="text-sm text-slate-500">
        Page {page} of {maxPage}
      </p>
      <div className="flex gap-2">
        <Button onClick={() => onPageChange(Math.max(1, page - 1))} variant="ghost" disabled={page <= 1}>
          Previous
        </Button>
        <Button onClick={() => onPageChange(Math.min(maxPage, page + 1))} variant="ghost" disabled={page >= maxPage}>
          Next
        </Button>
      </div>
    </div>
  )
}
