import { useEffect, useState, type ReactNode } from 'react'
import { Alert, Button, Card, Flex, Skeleton, Tag, Typography } from 'antd'
import {
  BarcodeOutlined,
  CheckCircleOutlined,
  EnvironmentOutlined,
  MailOutlined,
  PhoneOutlined,
  ReloadOutlined,
  ShopOutlined
} from '@ant-design/icons'
import companyService from '@/shared/services/company.service'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import { getErrorMessage } from '@/shared/utils/error.util'
import type { Company, UpdateBankAccountRequest } from '@/shared/types/company.type'
import BankAccountCard from './components/bank-account-card'

const InfoRow = ({ icon, label, value }: { icon: ReactNode; label: string; value: string }) => (
  <Flex align='flex-start' gap={12} className='text-sm'>
    <Flex
      align='center'
      justify='center'
      className='mt-0.5 size-8 shrink-0 rounded-lg bg-slate-100 text-slate-500'
    >
      {icon}
    </Flex>
    <Flex vertical gap={0} className='min-w-0'>
      <span className='text-xs font-medium uppercase tracking-wide text-slate-400'>{label}</span>
      <Typography.Text className='break-words text-slate-800'>{value}</Typography.Text>
    </Flex>
  </Flex>
)

const CompanyPage = () => {
  const { showSuccess, showError } = useNotificationHook()
  const [company, setCompany] = useState<Company | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    let isCancelled = false

    const fetchCompany = async () => {
      setIsLoading(true)
      setLoadError(null)
      try {
        const response = await companyService.get()
        if (!isCancelled) setCompany(response.data.data)
      } catch (error) {
        if (!isCancelled) setLoadError(getErrorMessage(error))
      } finally {
        if (!isCancelled) setIsLoading(false)
      }
    }

    void fetchCompany()
    return () => {
      isCancelled = true
    }
  }, [reloadKey])

  const handleSaveBankAccount = async (payload: UpdateBankAccountRequest) => {
    if (!company) return false
    try {
      const response = await companyService.updateBankAccount(company.id, payload)
      setCompany(response.data.data)
      showSuccess(response.data.message)
      return true
    } catch (error) {
      showError(getErrorMessage(error))
      return false
    }
  }

  if (isLoading) {
    return (
      <div className='mx-auto flex max-w-4xl flex-col gap-6'>
        <Card>
          <Skeleton active avatar paragraph={{ rows: 4 }} />
        </Card>
        <Card>
          <Skeleton active paragraph={{ rows: 6 }} />
        </Card>
      </div>
    )
  }

  if (loadError) {
    return (
      <div className='mx-auto flex max-w-4xl flex-col gap-6'>
        <Alert type='error' showIcon message='Không tải được hồ sơ doanh nghiệp' description={loadError} />
      </div>
    )
  }

  if (!company) return null

  return (
    <div className='mx-auto flex max-w-4xl flex-col gap-6'>
      <div className='flex flex-wrap items-center justify-between gap-3'>
        <div className='flex items-center gap-2'>
          <ShopOutlined className='text-blue-600' />
          <Typography.Title level={3} className='!mb-0'>
            Hồ sơ doanh nghiệp
          </Typography.Title>
        </div>
        <Button icon={<ReloadOutlined />} onClick={() => setReloadKey((key) => key + 1)} loading={isLoading}>
          Tải lại
        </Button>
      </div>

      <div className='flex flex-col gap-6'>
        {/* Khối 1: thông tin doanh nghiệp (chỉ xem) */}
        <Card
          className='!shadow-sm'
          title={
            <Flex align='center' gap={8}>
              <ShopOutlined className='text-blue-600' />
              <span>Thông tin doanh nghiệp</span>
            </Flex>
          }
          extra={
            company.taxCode ? (
              <Tag color='blue' icon={<BarcodeOutlined />}>
                MST: {company.taxCode}
              </Tag>
            ) : (
              <Tag color='orange'>Chưa có MST</Tag>
            )
          }
        >
          <div className='flex flex-col gap-4'>
            <InfoRow icon={<ShopOutlined />} label='Tên doanh nghiệp' value={company.name || 'Chưa cập nhật'} />
            <InfoRow icon={<BarcodeOutlined />} label='Mã số thuế' value={company.taxCode || 'Chưa cập nhật'} />
            <InfoRow
              icon={<EnvironmentOutlined />}
              label='Địa chỉ'
              value={company.address || 'Chưa cập nhật'}
            />
            <InfoRow icon={<PhoneOutlined />} label='Điện thoại' value={company.phone || 'Chưa cập nhật'} />
            <InfoRow icon={<MailOutlined />} label='Email' value={company.email || 'Chưa cập nhật'} />
          </div>

          <div className='mt-6 flex items-center gap-2 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-500'>
            <CheckCircleOutlined className='text-slate-400' />
            <span>Thông tin này dùng để in hoá đơn và hiển thị trên hệ thống.</span>
          </div>
        </Card>

        {/* Khối 2: tài khoản ngân hàng nhận tiền (chỉnh sửa được) */}
        <BankAccountCard company={company} onSave={handleSaveBankAccount} />
      </div>
    </div>
  )
}

export default CompanyPage
