import dayjs from 'dayjs'
import { Checkbox, DatePicker, Field, Input, Select } from '@/shared/design-system'
import { DOCUMENT_TYPE_OPTIONS, TAX_TYPE_OPTIONS } from '../../legal.constant'
import { metadataErrors, type LegalMetadataValues } from '../../legal-metadata'

const toDay = (value: string) => (value ? dayjs(value) : null)
const fromDay = (value: dayjs.Dayjs | null) => (value ? value.format('YYYY-MM-DD') : '')

interface LegalMetadataFieldsProps {
  idPrefix: string
  value: LegalMetadataValues
  onChange: (value: LegalMetadataValues) => void
  /** Hiện lỗi sau lần bấm gửi đầu tiên */
  showErrors: boolean
  /** Phiên bản mới: số hiệu cố định theo văn bản */
  lockNumber?: boolean
}

const LegalMetadataFields = ({ idPrefix, value, onChange, showErrors, lockNumber }: LegalMetadataFieldsProps) => {
  const errors = showErrors ? metadataErrors(value) : {}
  const set = <K extends keyof LegalMetadataValues>(key: K, v: LegalMetadataValues[K]) =>
    onChange({ ...value, [key]: v })
  const id = (name: string) => `${idPrefix}-${name}`
  const toggleTax = (code: string, on: boolean) =>
    set('tax_types', on ? [...value.tax_types, code] : value.tax_types.filter((t) => t !== code))

  return (
    <div className='grid grid-cols-1 gap-x-4 gap-y-3 sm:grid-cols-2'>
      <Field label='Số hiệu' required htmlFor={id('number')} error={errors.document_number}>
        <Input
          id={id('number')}
          value={value.document_number}
          disabled={lockNumber}
          maxLength={100}
          placeholder='Vd. 80/2021/TT-BTC'
          error={!!errors.document_number}
          onChange={(e) => set('document_number', e.target.value)}
        />
      </Field>
      <Field label='Loại văn bản' required htmlFor={id('type')}>
        <Select
          id={id('type')}
          value={value.document_type}
          options={DOCUMENT_TYPE_OPTIONS}
          onChange={(e) => set('document_type', e.target.value)}
        />
      </Field>
      <Field label='Tên văn bản' required htmlFor={id('title')} error={errors.title} className='sm:col-span-2'>
        <Input
          id={id('title')}
          value={value.title}
          maxLength={500}
          placeholder='Vd. Hướng dẫn thi hành một số điều của Luật Quản lý thuế'
          error={!!errors.title}
          onChange={(e) => set('title', e.target.value)}
        />
      </Field>
      <Field label='Cơ quan ban hành' htmlFor={id('issuer')}>
        <Input
          id={id('issuer')}
          value={value.issuer}
          maxLength={255}
          placeholder='Vd. Bộ Tài chính'
          onChange={(e) => set('issuer', e.target.value)}
        />
      </Field>
      <Field label='Ngày ban hành' htmlFor={id('issued')}>
        <DatePicker
          id={id('issued')}
          aria-label='Ngày ban hành'
          value={toDay(value.issued_date)}
          onChange={(d) => set('issued_date', fromDay(d))}
        />
      </Field>
      <Field label='Hiệu lực từ' htmlFor={id('from')} hint='Trợ lý chỉ dùng văn bản từ ngày này'>
        <DatePicker
          id={id('from')}
          aria-label='Hiệu lực từ'
          value={toDay(value.effective_from)}
          onChange={(d) => set('effective_from', fromDay(d))}
        />
      </Field>
      <Field label='Hết hiệu lực' htmlFor={id('to')} error={errors.effective_to} hint='Để trống nếu chưa biết'>
        <DatePicker
          id={id('to')}
          aria-label='Hết hiệu lực'
          value={toDay(value.effective_to)}
          error={!!errors.effective_to}
          onChange={(d) => set('effective_to', fromDay(d))}
        />
      </Field>
      <Field label='Loại thuế' className='sm:col-span-2' hint='Để trống thì hệ thống tự đoán theo nội dung khi nạp'>
        <div className='flex flex-wrap gap-x-4 gap-y-1.5' role='group' aria-label='Loại thuế'>
          {TAX_TYPE_OPTIONS.map((o) => (
            <Checkbox
              key={o.value}
              label={o.label}
              checked={value.tax_types.includes(o.value)}
              onChange={(e) => toggleTax(o.value, e.target.checked)}
            />
          ))}
        </div>
      </Field>
    </div>
  )
}

export default LegalMetadataFields
