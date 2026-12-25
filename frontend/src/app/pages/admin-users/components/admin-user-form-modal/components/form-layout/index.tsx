import type { ReactNode } from 'react'

interface SectionTitleProps {
  icon: ReactNode
  title: string
  description: string
}

interface FormSectionProps extends SectionTitleProps {
  children: ReactNode
}

const SectionTitle = ({ icon, title, description }: SectionTitleProps) => (
  <div className='flex items-start gap-2.5'>
    <span className='rounded-control bg-status-info-bg text-status-info-fg mt-0.5 flex size-8 shrink-0 items-center justify-center'>
      {icon}
    </span>
    <div>
      <div className='text-text-strong text-sm font-semibold'>{title}</div>
      <div className='text-text-secondary text-xs'>{description}</div>
    </div>
  </div>
)

// Khung một nhóm trường trong form tài khoản (thay khối bo góc Ant Design cũ)
const FormSection = ({ icon, title, description, children }: FormSectionProps) => (
  <section className='rounded-card border-border-subtle bg-surface-card border p-4'>
    <SectionTitle icon={icon} title={title} description={description} />
    <div className='mt-3'>{children}</div>
  </section>
)

export { SectionTitle, FormSection }
export type { SectionTitleProps, FormSectionProps }
