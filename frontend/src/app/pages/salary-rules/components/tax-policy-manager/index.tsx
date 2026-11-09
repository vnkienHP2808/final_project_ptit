import { useCallback, useEffect, useState } from 'react'
import { Alert, App, Button, Empty, Flex, Spin, Tag, Typography } from 'antd'
import { DeleteOutlined, EditOutlined, PlusOutlined, ReloadOutlined } from '@ant-design/icons'
import dayjs from 'dayjs'
import taxPolicyService from '@/shared/services/tax-policy.service'
import type { CreateTaxPolicyRequest, TaxPolicy } from '@/shared/types/tax-policy.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import { formatCurrency } from '@/shared/utils/number.util'
import TaxPolicyFormModal from '../tax-policy-form-modal'

const getPolicyStatus = (policy: TaxPolicy) => {
  const today = dayjs().startOf('day')
  const from = dayjs(policy.effectiveFrom).startOf('day')
  const to = policy.effectiveTo ? dayjs(policy.effectiveTo).startOf('day') : null

  if (from.isAfter(today)) return { label: 'Sắp hiệu lực', color: 'processing' }
  if (to && to.isBefore(today)) return { label: 'Đã hết hiệu lực', color: 'default' }
  return { label: 'Đang hiệu lực', color: 'success' }
}

const formatDate = (value: string | null) => (value ? dayjs(value).format('DD/MM/YYYY') : 'Không giới hạn')

const TaxPolicyManager = () => {
  const { modal, message } = App.useApp()
  const [policies, setPolicies] = useState<TaxPolicy[]>([])
  const [isLoading, setIsLoading] = useState(false)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [isFormOpen, setIsFormOpen] = useState(false)
  const [editingPolicy, setEditingPolicy] = useState<TaxPolicy | null>(null)

  const fetchPolicies = useCallback(async () => {
    setIsLoading(true)
    setLoadError(null)
    try {
      const response = await taxPolicyService.getList()
      setPolicies(response.data.data)
    } catch (error) {
      setPolicies([])
      setLoadError(getErrorMessage(error))
    } finally {
      setIsLoading(false)
    }
  }, [])

  useEffect(() => {
    void fetchPolicies()
  }, [fetchPolicies])

  const openCreate = () => {
    setEditingPolicy(null)
    setIsFormOpen(true)
  }

  const openEdit = (policy: TaxPolicy) => {
    setEditingPolicy(policy)
    setIsFormOpen(true)
  }

  const handleSave = async (payload: CreateTaxPolicyRequest, id?: number) => {
    try {
      const response = id ? await taxPolicyService.update(id, payload) : await taxPolicyService.create(payload)
      message.success(response.data.message)
      await fetchPolicies()
      return true
    } catch (error) {
      message.error(getErrorMessage(error))
      return false
    }
  }

  const handleDelete = (policy: TaxPolicy) => {
    modal.confirm({
      title: `Xóa biểu thuế "${policy.name}"?`,
      content:
        'Biểu thuế chưa hiệu lực hoặc đã hết hiệu lực sẽ bị xóa. Biểu thuế đang hiệu lực sẽ được đóng đến hết hôm qua để không làm sai lệch bảng lương đã tính.',
      okText: 'Xóa',
      cancelText: 'Hủy',
      okButtonProps: { danger: true },
      onOk: async () => {
        try {
          const response = await taxPolicyService.remove(policy.id)
          message.success(response.data.message)
          await fetchPolicies()
        } catch (error) {
          message.error(getErrorMessage(error))
        }
      }
    })
  }

  return (
    <Flex vertical gap={12}>
      <Flex align='flex-start' justify='space-between' gap={12} wrap>
        <div>
          <Typography.Title level={5} className='!mb-1'>
            Biểu thuế TNCN lũy tiến
          </Typography.Title>
          <Typography.Text className='text-sm text-slate-500'>
            Cấu hình các bậc thu nhập tính thuế (sau giảm trừ) và thuế suất tương ứng.
          </Typography.Text>
        </div>
        <Flex gap={8}>
          <Button icon={<ReloadOutlined />} onClick={() => void fetchPolicies()} loading={isLoading}>
            Tải lại
          </Button>
          <Button type='primary' icon={<PlusOutlined />} onClick={openCreate}>
            Thêm biểu thuế
          </Button>
        </Flex>
      </Flex>

      <Alert
        type='info'
        showIcon
        message='Biểu thuế được chọn theo ngày cuối kỳ lương'
        description='Ví dụ kỳ 06/2026 dùng biểu 7 bậc cũ; kỳ từ 07/2026 dùng biểu 5 bậc mới. Các khoảng hiệu lực không được chồng lấn.'
      />

      {isLoading ? (
        <Flex justify='center' className='py-12'>
          <Spin />
        </Flex>
      ) : loadError ? (
        <Alert
          type='error'
          showIcon
          message='Không tải được biểu thuế TNCN'
          description={loadError}
          action={
            <Button size='small' onClick={() => void fetchPolicies()}>
              Thử lại
            </Button>
          }
        />
      ) : policies.length === 0 ? (
        <Empty description='Chưa có biểu thuế nào'>
          <Button type='primary' onClick={openCreate}>
            Thêm biểu thuế đầu tiên
          </Button>
        </Empty>
      ) : (
        <Flex vertical gap={12}>
          {policies.map((policy) => {
            const status = getPolicyStatus(policy)
            return (
              <div key={policy.id} className='rounded-2xl border border-slate-200 bg-white p-4 shadow-sm'>
                <Flex align='flex-start' justify='space-between' gap={12}>
                  <div className='min-w-0'>
                    <Flex align='center' gap={8} wrap>
                      <Typography.Text strong className='text-base'>
                        {policy.name}
                      </Typography.Text>
                      <Tag color={status.color} className='!mr-0'>
                        {status.label}
                      </Tag>
                    </Flex>
                    <div className='mt-1 text-xs text-slate-500'>
                      Hiệu lực: {formatDate(policy.effectiveFrom)} – {formatDate(policy.effectiveTo)}
                    </div>
                    {policy.description ? (
                      <div className='mt-1 text-xs text-slate-400'>{policy.description}</div>
                    ) : null}
                  </div>

                  <Flex gap={4} className='shrink-0'>
                    <Button
                      type='text'
                      icon={<EditOutlined />}
                      onClick={() => openEdit(policy)}
                      aria-label='Sửa biểu thuế'
                    />
                    <Button
                      type='text'
                      danger
                      icon={<DeleteOutlined />}
                      onClick={() => handleDelete(policy)}
                      aria-label='Xóa biểu thuế'
                    />
                  </Flex>
                </Flex>

                <div className='mt-3 overflow-hidden rounded-xl border border-slate-100'>
                  {policy.brackets.map((bracket) => (
                    <Flex
                      key={bracket.id}
                      align='center'
                      justify='space-between'
                      gap={12}
                      className='border-b border-slate-100 bg-slate-50/70 px-3 py-2 last:border-b-0'
                    >
                      <span className='text-sm text-slate-700'>
                        {formatCurrency(Number(bracket.lowerBound))} –{' '}
                        {bracket.upperBound == null ? 'trở lên' : formatCurrency(Number(bracket.upperBound))}
                      </span>
                      <span className='shrink-0 text-sm font-semibold text-slate-800'>
                        {(Number(bracket.rate) * 100).toLocaleString('vi-VN', {
                          maximumFractionDigits: 2
                        })}
                        %
                      </span>
                    </Flex>
                  ))}
                </div>

                <div className='mt-2 text-xs text-slate-400'>{policy.brackets.length} bậc thuế</div>
              </div>
            )
          })}
        </Flex>
      )}

      <TaxPolicyFormModal
        open={isFormOpen}
        policy={editingPolicy}
        onCancel={() => setIsFormOpen(false)}
        onSubmit={handleSave}
      />
    </Flex>
  )
}

export default TaxPolicyManager
