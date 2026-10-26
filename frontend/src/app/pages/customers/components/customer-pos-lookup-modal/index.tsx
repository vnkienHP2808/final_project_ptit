import { useEffect, useState } from 'react'
import { Alert, Card, Descriptions, Flex, Input, Modal, Spin, Tag, Typography } from 'antd'
import { SearchOutlined } from '@ant-design/icons'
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
    <Modal
      open={open}
      onCancel={onCancel}
      footer={null}
      width={560}
      title={
        <Flex align='center' gap={10}>
          <Flex align='center' justify='center' className='size-9 rounded-xl bg-sky-50 text-sky-600'>
            <SearchOutlined />
          </Flex>
          <div>
            <div className='text-base font-semibold'>Tra cứu khách hàng tại quầy</div>
            <div className='text-xs font-normal text-slate-500'>
              Nhập số điện thoại để xem nhóm khách và hạn mức chiết khấu
            </div>
          </div>
        </Flex>
      }
    >
      <div className='mt-4 flex flex-col gap-4'>
        <Input.Search
          value={phone}
          onChange={(event) => setPhone(event.target.value)}
          onSearch={handleSearch}
          placeholder='Nhập số điện thoại, ví dụ 0900000014'
          enterButton='Tra cứu'
          allowClear
          loading={isLoading}
          size='large'
          autoFocus
        />

        {isLoading && (
          <Flex justify='center' className='py-6'>
            <Spin />
          </Flex>
        )}

        {!isLoading && error && (
          <Alert type='warning' showIcon message='Không tìm thấy khách hàng' description={error} />
        )}

        {!isLoading && result && (
          <Card className='!rounded-2xl !border-sky-100 !bg-sky-50/40'>
            <Flex align='flex-start' justify='space-between' gap={12} className='mb-3'>
              <div className='min-w-0'>
                <Typography.Title level={4} className='!mb-0'>
                  {result.name}
                </Typography.Title>
                <Typography.Text className='text-sm text-slate-500'>{result.code}</Typography.Text>
              </div>
              <Tag color={CUSTOMER_GROUP_META[result.customerGroup].color} className='!mr-0'>
                {CUSTOMER_GROUP_META[result.customerGroup].label}
              </Tag>
            </Flex>

            <Descriptions
              size='small'
              column={1}
              items={[
                { key: 'phone', label: 'Số điện thoại', children: result.phone || '—' },
                { key: 'point', label: 'Điểm tích lũy', children: formatNumber(result.point) },
                {
                  key: 'defaultDiscount',
                  label: 'Chiết khấu mặc định',
                  children: formatDiscountRate(result.defaultDiscountRate)
                },
                {
                  key: 'maxDiscount',
                  label: 'Chiết khấu tối đa',
                  children: formatDiscountRate(result.maxDiscountRate)
                }
              ]}
            />
          </Card>
        )}
      </div>
    </Modal>
  )
}

export default CustomerPosLookupModal
