// Hỏi về file đính kèm (spec AI 2026-11-30-chat-file-attachments §3, §5): kiểm trước ở trình duyệt, AI kiểm lại
const CHAT_FILE_ACCEPT = '.pdf,.docx,.md,.txt,.xlsx,.csv,.jpg,.jpeg,.png'
const MAX_CHAT_FILE_BYTES = 10 * 1024 * 1024

function chatFileProblem(file: File): string | null {
  const dot = file.name.lastIndexOf('.')
  const suffix = dot >= 0 ? file.name.slice(dot).toLowerCase() : ''
  if (suffix === '.doc') return 'Chưa đọc được file .doc. Hãy lưu lại thành Word (.docx) rồi đính kèm.'
  if (suffix === '.xls') return 'Chưa đọc được file .xls. Hãy lưu lại thành Excel (.xlsx) rồi đính kèm.'
  if (!CHAT_FILE_ACCEPT.split(',').includes(suffix))
    return 'Trợ lý đọc PDF, Word (.docx), Excel (.xlsx), CSV, .md, .txt và ảnh JPG, PNG.'
  if (file.size > MAX_CHAT_FILE_BYTES) return 'File lớn hơn 10 MB.'
  return null
}

export { CHAT_FILE_ACCEPT, MAX_CHAT_FILE_BYTES, chatFileProblem }
