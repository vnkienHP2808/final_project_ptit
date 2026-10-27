import type { ReactNode } from 'react'

interface FormFieldProps {
  label: string
  required?: boolean
  error?: string
  hint?: string
  children: ReactNode
}

// Khung nhãn + lỗi dùng chung cho các form modal, giữ khoảng cách và màu sắc đồng nhất
const FormField = ({ label, required, error, hint, children }: FormFieldProps) => (
  <label className='flex flex-col gap-1.5'>
    <span className='text-sm font-medium text-slate-700'>
      {label}
      {required && <span className='ml-0.5 text-red-500'>*</span>}
    </span>
    {children}
    {error ? (
      <span className='text-xs text-red-500'>{error}</span>
    ) : hint ? (
      <span className='text-xs text-slate-400'>{hint}</span>
    ) : null}
  </label>
)

export default FormField
