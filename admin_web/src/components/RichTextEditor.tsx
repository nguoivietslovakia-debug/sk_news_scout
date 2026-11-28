import { Editor } from '@tinymce/tinymce-react'

import 'tinymce/tinymce'
import 'tinymce/icons/default'
import 'tinymce/models/dom'
import 'tinymce/themes/silver'
import 'tinymce/plugins/advlist'
import 'tinymce/plugins/autolink'
import 'tinymce/plugins/link'
import 'tinymce/plugins/lists'
import 'tinymce/plugins/code'
import 'tinymce/plugins/table'

interface RichTextEditorProps {
  value: string
  onChange: (value: string) => void
}

export function RichTextEditor({ value, onChange }: RichTextEditorProps) {
  return (
    <Editor
      value={value}
      onEditorChange={onChange}
      init={{
        height: 520,
        menubar: false,
        branding: false,
        plugins: ['advlist', 'autolink', 'link', 'lists', 'code', 'table'],
        toolbar:
          'undo redo | blocks | bold italic underline | bullist numlist | link table | alignleft aligncenter alignright | code',
        content_style:
          'body { font-family: Inter, Arial, sans-serif; font-size: 14px; line-height: 1.6; padding: 8px; }',
      }}
    />
  )
}
