/** Thông tin văn bản dùng chung cho form tải lên và sửa; ngày là chuỗi YYYY-MM-DD hoặc '' */
export interface LegalMetadataValues {
  document_number: string
  title: string
  document_type: string
  issuer: string
  issued_date: string
  effective_from: string
  effective_to: string
  tax_types: string[]
}

export const EMPTY_METADATA: LegalMetadataValues = {
  document_number: '',
  title: '',
  document_type: 'thong_tu',
  issuer: '',
  issued_date: '',
  effective_from: '',
  effective_to: '',
  tax_types: []
}

/** Câu lỗi theo trường; rỗng = hợp lệ */
export function metadataErrors(v: LegalMetadataValues): Partial<Record<keyof LegalMetadataValues, string>> {
  const errors: Partial<Record<keyof LegalMetadataValues, string>> = {}
  if (!v.document_number.trim()) errors.document_number = 'Nhập số hiệu văn bản'
  if (!v.title.trim()) errors.title = 'Nhập tên văn bản'
  if (v.effective_from && v.effective_to && v.effective_to <= v.effective_from)
    errors.effective_to = 'Phải sau ngày bắt đầu hiệu lực'
  return errors
}
