// Cách tính thuế GTGT của loại thuế trong ERP (tax_categories.treatment), dùng chung cho Cảnh báo thuế và form sản phẩm
const TREATMENT_LABELS: Record<string, string> = {
  TAXABLE: 'Chịu thuế',
  ZERO_RATED: 'Thuế suất 0%',
  EXEMPT: 'Không chịu thuế',
  NOT_SUBJECT: 'Không thuộc diện chịu thuế',
  UNCLASSIFIED: 'Chưa phân loại'
}

export { TREATMENT_LABELS }
