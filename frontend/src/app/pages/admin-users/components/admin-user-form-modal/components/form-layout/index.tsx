import type { ReactNode } from 'react'
import { Flex } from 'antd'

interface FormFieldProps {
  label: string
  required?: boolean
  error?: string
  hint?: string
  extra?: ReactNode
  children: ReactNode
}

interface SectionTitleProps {
  icon: ReactNode
  title: string
  description: string
}

const FormField = ({ label, required, error, hint, extra, children }: FormFieldProps) => (
  <div className='flex flex-col gap-1.5'>
    <div className='flex items-center justify-between gap-2'>
      <span className='text-sm font-medium text-slate-700'>
        {label}
        {required && <span className='ml-0.5 text-red-500'>*</span>}
      </span>
      {extra}
    </div>
    {children}
    {error ? (
      <span className='text-xs text-red-500'>{error}</span>
    ) : hint ? (
      <span className='text-xs text-slate-400'>{hint}</span>
    ) : null}
  </div>
)

const SectionTitle = ({ icon, title, description }: SectionTitleProps) => (
  <Flex align='flex-start' gap={10}>
    <Flex align='center' justify='center' className='mt-0.5 size-8 shrink-0 rounded-lg bg-blue-50 text-blue-600'>
      {icon}
    </Flex>
    <div>
      <div className='text-sm font-semibold text-slate-800'>{title}</div>
      <div className='text-xs text-slate-500'>{description}</div>
    </div>
  </Flex>
)

export { FormField, SectionTitle }
export type { FormFieldProps, SectionTitleProps }
