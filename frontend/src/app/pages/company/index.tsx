import { useEffect, useState } from 'react'
import { Alert, Button, Card, Flex, Skeleton, Typography } from 'antd'
import { ReloadOutlined } from '@ant-design/icons'
import companyService from '@/shared/services/company.service'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import { getErrorMessage } from '@/shared/utils/error.util'
import type { Company, UpdateBankAccountRequest } from '@/shared/types/company.type'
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

  return (
    <div className='mx-auto flex max-w-4xl flex-col gap-6'>
      <div>
        <Typography.Title level={3} className='!mb-1'>
          Hồ sơ doanh nghiệp
        </Typography.Title>
        {company ? (
          <Flex align='center' gap={8} wrap>
            <Typography.Text strong>{company.name}</Typography.Text>
            <span className='text-slate-300'>•</span>
            <Typography.Text type='secondary'>Mã số thuế: {company.taxCode || 'Chưa cập nhật'}</Typography.Text>
          </Flex>
        ) : (
          <Typography.Text type='secondary'>Thông tin doanh nghiệp và tài khoản nhận chuyển khoản.</Typography.Text>
        )}
      </div>

      {isLoading && (
        <Card>
          <Skeleton active paragraph={{ rows: 6 }} />
        </Card>
      )}

      {!isLoading && loadError && (
        <Alert
          type='error'
          showIcon
          message='Không tải được hồ sơ doanh nghiệp'
          description={loadError}
          action={
            <Button size='small' icon={<ReloadOutlined />} onClick={() => setReloadKey((key) => key + 1)}>
              Thử lại
            </Button>
          }
        />
      )}

      {!isLoading && !loadError && company && <BankAccountCard company={company} onSave={handleSaveBankAccount} />}
    </div>
  )
}

export default CompanyPage
