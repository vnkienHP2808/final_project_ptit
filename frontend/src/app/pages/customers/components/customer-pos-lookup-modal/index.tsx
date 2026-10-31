import { useEffect, useState } from 'react'
import { Alert, Button, DescriptionList, Dialog, Input, StateView, Tag } from '@/shared/design-system'
import customerService from '@/shared/services/customer.service'
import type { CustomerPos } from '@/shared/types/customer.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import { formatNumber } from '@/shared/utils/number.util'
import { CUSTOMER_GROUP_META, formatDiscountRate } from '../../customer.util'

interface CustomerPosLookupModalProps {
  open: boolean
  onCancel: () => void
}

const CustomerPosLookupModal = ({ open, onCancel }: CustomerPosLookupModalProps) => {
  const [phone, setPhone] = useState('')
  const [result, setResult] = useState<CustomerPos | null>(null)
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (open) {
      setPhone('')
      setResult(null)
      setError(null)
    }
  }, [open])

  const handleSearch = async (value: string) => {
    const keyword = value.trim()
    if (!keyword) {
      setError('Vui lòng nhập số điện thoại cần tra cứu')
      setResult(null)
      return
    }

    setIsLoading(true)
    setError(null)
    setResult(null)
    try {
      const response = await customerService.getPos(keyword)
      setResult(response.data.data)
    } catch (lookupError) {
      setError(getErrorMessage(lookupError))
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <Dialog
      open={open}
      size='sm'
      icon='search'
      title='Tra cứu khách hàng tại quầy'
      description='Nhập số điện thoại để xem nhóm khách và hạn mức chiết khấu'
      onClose={onCancel}
    >
      <div className='flex flex-col gap-4'>
        <div className='flex gap-2'>
          <Input
            size='lg'
            icon='phone'
            className='min-w-0 flex-1'
            value={phone}
            onChange={(event) => setPhone(event.target.value)}
            // Máy quét/nhân viên gõ xong bấm Enter là tra luôn, như Input.Search cũ
            onKeyDown={(event) => {
              if (event.key === 'Enter' && !event.nativeEvent.isComposing) void handleSearch(phone)
            }}
            placeholder='Nhập số điện thoại, ví dụ 0900000014'
            aria-label='Số điện thoại cần tra cứu'
            inputMode='tel'
            autoComplete='off'
            clearable
            onClear={() => setPhone('')}
            data-autofocus
          />
          <Button variant='primary' size='lg' loading={isLoading} onClick={() => void handleSearch(phone)}>
            Tra cứu
          </Button>
        </div>

        {isLoading && <StateView kind='loading' compact />}

        {!isLoading && error && (
          <Alert tone='warning' title='Không tìm thấy khách hàng'>
            {error}
          </Alert>
        )}

        {!isLoading && result && (
          <div className='rounded-card border-border-subtle bg-surface-subtle border p-4'>
            <div className='mb-3 flex items-start justify-between gap-3'>
              <div className='min-w-0'>
                <h3 className='text-text-strong text-base font-semibold'>{result.name}</h3>
                <span className='sb-mono text-text-muted text-sm'>{result.code}</span>
              </div>
              <Tag tone={CUSTOMER_GROUP_META[result.customerGroup].tone}>
                {CUSTOMER_GROUP_META[result.customerGroup].label}
              </Tag>
            </div>

            <DescriptionList
              items={[
                { label: 'Số điện thoại', value: result.phone ? <span className='sb-num'>{result.phone}</span> : '—' },
                { label: 'Điểm tích lũy', value: formatNumber(result.point) },
                { label: 'Chiết khấu mặc định', value: formatDiscountRate(result.defaultDiscountRate) },
                { label: 'Chiết khấu tối đa', value: formatDiscountRate(result.maxDiscountRate) }
              ]}
            />
          </div>
        )}
      </div>
    </Dialog>
  )
}

export default CustomerPosLookupModal
