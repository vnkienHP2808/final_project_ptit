import { useCallback, useEffect, useState } from 'react'
import dayjs from 'dayjs'
import { Alert, Badge, Button, Card, IconButton, StateView, useConfirm, type Tone } from '@/shared/design-system'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import taxPolicyService from '@/shared/services/tax-policy.service'
import type { CreateTaxPolicyRequest, TaxPolicy } from '@/shared/types/tax-policy.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import { formatCurrency } from '@/shared/utils/number.util'
import TaxPolicyFormModal from '../tax-policy-form-modal'

const getPolicyStatus = (policy: TaxPolicy): { label: string; tone: Tone } => {
  const today = dayjs().startOf('day')
  const from = dayjs(policy.effectiveFrom).startOf('day')
  const to = policy.effectiveTo ? dayjs(policy.effectiveTo).startOf('day') : null

  if (from.isAfter(today)) return { label: 'Sắp hiệu lực', tone: 'info' }
  if (to && to.isBefore(today)) return { label: 'Đã hết hiệu lực', tone: 'neutral' }
  return { label: 'Đang hiệu lực', tone: 'success' }
}

const formatDate = (value: string | null) => (value ? dayjs(value).format('DD/MM/YYYY') : 'Không giới hạn')

const TaxPolicyManager = () => {
  const { showSuccess, showError } = useNotificationHook()
  const confirm = useConfirm()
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
      showSuccess(response.data.message)
      await fetchPolicies()
      return true
    } catch (error) {
      showError(getErrorMessage(error))
      return false
    }
  }

  const handleDelete = async (policy: TaxPolicy) => {
    const isConfirmed = await confirm({
      title: `Xóa biểu thuế "${policy.name}"?`,
      description:
        'Biểu thuế chưa hiệu lực hoặc đã hết hiệu lực sẽ bị xóa. Biểu thuế đang hiệu lực sẽ được đóng đến hết hôm qua để không làm sai lệch bảng lương đã tính.',
      confirmText: 'Xóa',
      cancelText: 'Hủy',
      tone: 'danger'
    })
    if (!isConfirmed) return
    try {
      const response = await taxPolicyService.remove(policy.id)
      showSuccess(response.data.message)
      await fetchPolicies()
    } catch (error) {
      showError(getErrorMessage(error))
    }
  }

  return (
    <div className='flex flex-col gap-3'>
      <div className='flex flex-wrap items-start justify-between gap-3'>
        <div>
          <h2 className='text-text-strong text-base font-semibold'>Biểu thuế TNCN lũy tiến</h2>
          <p className='text-text-muted mt-1 text-sm'>
            Cấu hình các bậc thu nhập tính thuế (sau giảm trừ) và thuế suất tương ứng.
          </p>
        </div>
        <div className='flex gap-2'>
          <Button icon='reload' onClick={() => void fetchPolicies()} loading={isLoading}>
            Tải lại
          </Button>
          <Button variant='primary' icon='plus' onClick={openCreate}>
            Thêm biểu thuế
          </Button>
        </div>
      </div>

      <Alert tone='info' title='Biểu thuế được chọn theo ngày cuối kỳ lương'>
        Ví dụ kỳ 06/2026 dùng biểu 7 bậc cũ; kỳ từ 07/2026 dùng biểu 5 bậc mới. Các khoảng hiệu lực không được chồng
        lấn.
      </Alert>

      {isLoading ? (
        <StateView kind='loading' />
      ) : loadError ? (
        <Alert
          tone='danger'
          title='Không tải được biểu thuế TNCN'
          actions={
            <Button size='sm' onClick={() => void fetchPolicies()}>
              Thử lại
            </Button>
          }
        >
          {loadError}
        </Alert>
      ) : policies.length === 0 ? (
        <Card>
          <StateView
            kind='empty'
            title='Chưa có biểu thuế nào'
            actions={
              <Button variant='primary' onClick={openCreate}>
                Thêm biểu thuế đầu tiên
              </Button>
            }
          />
        </Card>
      ) : (
        <div className='flex flex-col gap-3'>
          {policies.map((policy) => {
            const status = getPolicyStatus(policy)
            return (
              <Card
                key={policy.id}
                title={
                  <>
                    {policy.name}
                    <Badge tone={status.tone}>{status.label}</Badge>
                  </>
                }
                subtitle={
                  <>
                    <div>
                      Hiệu lực: {formatDate(policy.effectiveFrom)} – {formatDate(policy.effectiveTo)}
                    </div>
                    {policy.description ? <div className='mt-1'>{policy.description}</div> : null}
                  </>
                }
                actions={
                  <>
                    <IconButton icon='edit' label='Sửa biểu thuế' size='sm' onClick={() => openEdit(policy)} />
                    <IconButton
                      icon='delete'
                      label='Xóa biểu thuế'
                      size='sm'
                      variant='danger-ghost'
                      onClick={() => handleDelete(policy)}
                    />
                  </>
                }
              >
                <div className='border-border-subtle rounded-control overflow-hidden border'>
                  {policy.brackets.map((bracket) => (
                    <div
                      key={bracket.id}
                      className='border-border-subtle bg-surface-subtle flex items-center justify-between gap-3 border-b px-3 py-2 last:border-b-0'
                    >
                      <span className='text-text-body sb-num text-sm'>
                        {formatCurrency(Number(bracket.lowerBound))} –{' '}
                        {bracket.upperBound == null ? 'trở lên' : formatCurrency(Number(bracket.upperBound))}
                      </span>
                      <span className='text-text-strong sb-num shrink-0 text-sm font-semibold'>
                        {(Number(bracket.rate) * 100).toLocaleString('vi-VN', {
                          maximumFractionDigits: 2
                        })}
                        %
                      </span>
                    </div>
                  ))}
                </div>

                <div className='text-text-muted mt-2 text-xs'>{policy.brackets.length} bậc thuế</div>
              </Card>
            )
          })}
        </div>
      )}

      <TaxPolicyFormModal
        open={isFormOpen}
        policy={editingPolicy}
        onCancel={() => setIsFormOpen(false)}
        onSubmit={handleSave}
      />
    </div>
  )
}

export default TaxPolicyManager
