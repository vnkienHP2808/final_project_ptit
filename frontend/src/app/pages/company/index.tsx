import { useEffect, useState } from 'react'
import { Alert, Button, Card, PageHeader, Skeleton } from '@/shared/design-system'
import companyService from '@/shared/services/company.service'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import { getErrorMessage } from '@/shared/utils/error.util'
import type {
  Company,
  UpdateBankAccountRequest,
  UpdateCompanyRequest,
  UpdateTaxProfileRequest
} from '@/shared/types/company.type'
import CompanyInfoCard from './components/company-info-card'
import BankAccountCard from './components/bank-account-card'
import TaxProfileCard from './components/tax-profile-card'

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

  const reload = () => setReloadKey((key) => key + 1)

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

  const handleSaveTaxProfile = async (payload: UpdateTaxProfileRequest) => {
    if (!company) return false
    try {
      const response = await companyService.updateTaxProfile(company.id, payload)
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
      <div className='flex w-full min-w-0 flex-col gap-6' aria-busy='true'>
        <Card>
          <div className='flex items-start gap-4'>
            <Skeleton width={40} height={40} radius='50%' />
            <div className='min-w-0 flex-1'>
              <Skeleton lines={4} />
            </div>
          </div>
        </Card>
        <Card>
          <Skeleton lines={6} />
        </Card>
      </div>
    )
  }

  if (loadError) {
    return (
      <div className='flex w-full min-w-0 flex-col gap-6'>
        <Alert
          tone='danger'
          title='Không tải được hồ sơ doanh nghiệp'
          actions={
            <Button size='sm' icon='reload' onClick={reload}>
              Thử lại
            </Button>
          }
        >
          {loadError}
        </Alert>
      </div>
    )
  }

  if (!company) return null

  return (
    <div className='flex w-full min-w-0 flex-col gap-6'>
      <PageHeader
        title='Hồ sơ doanh nghiệp'
        actions={
          <Button icon='reload' onClick={reload} loading={isLoading}>
            Tải lại
          </Button>
        }
      />

      <div className='flex flex-col gap-6'>
        {/* Khối 1: thông tin doanh nghiệp (chỉnh sửa được) */}
        <CompanyInfoCard company={company} onSave={handleSaveCompanyInfo} />

        {/* Khối 2: hồ sơ thuế dùng chung cho Trợ lý AI (spec 2026-11-17-company-profile-design) */}
        <TaxProfileCard company={company} onSave={handleSaveTaxProfile} />

        {/* Khối 3: tài khoản ngân hàng nhận tiền (chỉnh sửa được) */}
        <BankAccountCard company={company} onSave={handleSaveBankAccount} />
      </div>
    </div>
  )
}

export default CompanyPage
