import { Alert, Select } from '@/shared/design-system'
import type { ProductImportColumns } from '@/shared/types/product.type'

// tên cột như Excel: 0 -> A, 26 -> AA
const columnLetter = (index: number): string => {
  let letters = ''
  for (let n = index + 1; n > 0; n = Math.floor((n - 1) / 26)) {
    letters = String.fromCharCode(65 + ((n - 1) % 26)) + letters
  }
  return letters
}

// Các dòng phía trên dòng tiêu đề (tên cửa hàng, ngày) không được đọc: báo để người dùng thấy nếu AI chọn sai dòng
const skippedRows = (headerRowNumber: number) =>
  `Bỏ qua ${headerRowNumber === 2 ? 'dòng 1' : `dòng 1–${headerRowNumber - 1}`} phía trên dòng tiêu đề. ` +
  'Nếu ở đó có sản phẩm, sửa file cho dòng tiêu đề nằm trên cùng rồi chọn lại file'

interface ColumnMappingProps {
  view: ProductImportColumns
  chosen: Record<string, number>
  disabled: boolean
  onChange: (field: string, column: number | null) => void
}

// Bảng "trường nào lấy cột nào" (spec 2026-11-27-product-import §6): AI ghép hoặc người dùng đã chọn; sửa xong bấm Xem
// trước để đọc lại file theo cột đã chọn
const ColumnMapping = ({ view, chosen, disabled, onChange }: ColumnMappingProps) => {
  const options = view.headers.map((header, i) => ({
    value: i,
    label: `Cột ${columnLetter(i)}: ${header.trim() || '(trống)'}`
  }))
  const missing = view.fields.filter((f) => f.required && chosen[f.key] === undefined).map((f) => f.label)
  return (
    <div className='mt-4 flex flex-col gap-2'>
      <Alert
        tone='info'
        title={
          view.source === 'AI'
            ? 'AI đã ghép cột vì tên cột trong file khác file mẫu. Kiểm tra lại trước khi xác nhận.'
            : 'Đang dùng các cột bạn đã chọn.'
        }
      />
      {missing.length > 0 && (
        <Alert
          tone='warning'
          title={`Chưa nhận ra cột: ${missing.join(', ')}. Chọn cột ở bảng bên dưới rồi bấm Xem trước`}
        />
      )}
      <span className='text-text-muted text-sm'>Dòng tiêu đề: dòng {view.headerRowNumber}</span>
      {view.headerRowNumber > 1 && <span className='text-text-muted text-sm'>{skippedRows(view.headerRowNumber)}</span>}
      <div className='grid grid-cols-1 gap-2 md:grid-cols-2'>
        {view.fields.map((field) => {
          const id = `import-column-${field.key}`
          const label = field.required ? `${field.label} *` : field.label
          return (
            <div key={field.key} className='flex items-center gap-2 text-sm'>
              <label htmlFor={id} className='w-32 shrink-0'>
                {label}
              </label>
              <Select
                id={id}
                size='sm'
                className='flex-1'
                placeholder='Không dùng'
                options={options}
                value={chosen[field.key] ?? ''}
                error={field.required && chosen[field.key] === undefined}
                disabled={disabled}
                onChange={(event) => onChange(field.key, event.target.value === '' ? null : Number(event.target.value))}
              />
            </div>
          )
        })}
      </div>
    </div>
  )
}

export default ColumnMapping
