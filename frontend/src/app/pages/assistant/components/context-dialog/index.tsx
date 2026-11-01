import { useEffect, useState } from 'react'
import { Button, Dialog, Field, Input, Select } from '@/shared/design-system'
import type { ChatCompanyContext } from '@/shared/types/ai.type'

const BUSINESS_TYPES = ['Doanh nghiệp', 'Hộ kinh doanh']

interface ContextDialogProps {
  open: boolean
  value: ChatCompanyContext
  onClose: () => void
  onApply: (value: ChatCompanyContext) => void
}

/** Đặt loại hình doanh nghiệp và ngành nghề gửi kèm câu hỏi (company_context) */
const ContextDialog = ({ open, value, onClose, onApply }: ContextDialogProps) => {
  const [businessType, setBusinessType] = useState(value.business_type ?? '')
  const [industry, setIndustry] = useState(value.industry ?? '')

  useEffect(() => {
    if (!open) return
    setBusinessType(value.business_type ?? '')
    setIndustry(value.industry ?? '')
  }, [open, value])

  return (
    <Dialog
      open={open}
      size='sm'
      title='Ngữ cảnh doanh nghiệp'
      description='Trợ lý dùng thông tin này khi trả lời. Để trống thì trợ lý dùng ngữ cảnh đã lưu của cuộc trò chuyện.'
      onClose={onClose}
      footer={
        <>
          <Button onClick={onClose}>Hủy</Button>
          <Button
            variant='primary'
            onClick={() => {
              onApply({ business_type: businessType || null, industry: industry.trim() || null })
              onClose()
            }}
          >
            Áp dụng
          </Button>
        </>
      }
    >
      <div className='flex flex-col gap-4'>
        <Field label='Loại hình' htmlFor='assistant-business-type'>
          <Select
            id='assistant-business-type'
            placeholder='Chưa chọn'
            options={BUSINESS_TYPES}
            value={businessType}
            onChange={(e) => setBusinessType(e.target.value)}
          />
        </Field>
        <Field label='Ngành nghề' htmlFor='assistant-industry'>
          <Input
            id='assistant-industry'
            value={industry}
            maxLength={200}
            placeholder='Ví dụ: Siêu thị bán lẻ tạp hóa'
            onChange={(e) => setIndustry(e.target.value)}
          />
        </Field>
      </div>
    </Dialog>
  )
}

export default ContextDialog
