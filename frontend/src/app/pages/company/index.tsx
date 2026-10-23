import { useEffect, useState } from 'react'
import { Alert, Button, Card, Skeleton, Typography } from 'antd'
import { ReloadOutlined, ShopOutlined } from '@ant-design/icons'
import companyService from '@/shared/services/company.service'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import { getErrorMessage } from '@/shared/utils/error.util'
import type { Company, UpdateBankAccountRequest, UpdateCompanyRequest } from '@/shared/types/company.type'
import CompanyInfoCard from './components/company-info-card'
import BankAccountCard from './components/bank-account-card'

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

  const handleSaveCompanyInfo = async (payload: UpdateCompanyRequest) => {
    if (!company) return false
    try {
      const response = await companyService.update(company.id, payload)
      setCompany(response.data.data)
      showSuccess(response.data.message)
      return true
    } catch (error) {
      showError(getErrorMessage(error))
      return false
    }
  }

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
        {/* Khối 1: thông tin doanh nghiệp (chỉnh sửa được) */}
        <CompanyInfoCard company={company} onSave={handleSaveCompanyInfo} />

        {/* Khối 2: tài khoản ngân hàng nhận tiền (chỉnh sửa được) */}
        <BankAccountCard company={company} onSave={handleSaveBankAccount} />
      </div>
    </div>
  )
}

export default CompanyPage
