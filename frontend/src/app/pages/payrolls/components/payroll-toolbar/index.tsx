import { Button, IconButton, Tag, useConfirm } from '@/shared/design-system'
import type { PayrollStage } from '../../payroll.util'
import type { PayrollAction } from '../../hooks/use-payroll-actions'

interface PayrollToolbarProps {
  stage: PayrollStage
  rowCount: number
  isLocked: boolean
  isFuture: boolean
  actionLoading: PayrollAction | null
  onCalculate: () => void
  onApprove: () => void
  onPay: () => void
  onReload: () => void
}

const PayrollToolbar = ({
  stage,
  rowCount,
  isLocked,
  isFuture,
  actionLoading,
  onCalculate,
  onApprove,
  onPay,
  onReload
}: PayrollToolbarProps) => {
  const confirm = useConfirm()
  const calculateDisabled = isLocked || isFuture || actionLoading !== null
  const approveDisabled = stage !== 'DRAFT' || rowCount === 0 || actionLoading !== null
  const payDisabled = stage !== 'APPROVED' || actionLoading !== null

  // Tháng chưa có dòng nào thì tính ngay; đã có bảng thì hỏi trước vì công và các khoản tự động bị tính lại
  const handleCalculate = async () => {
    if (rowCount === 0) {
      onCalculate()
      return
    }
    const confirmed = await confirm({
      title: 'Tính lại bảng lương?',
      description:
        'Công và các khoản tính tự động sẽ được cập nhật lại từ chấm công. Phụ cấp, thưởng và khấu trừ đã nhập tay vẫn được giữ nguyên.',
      confirmText: 'Tính lại',
      cancelText: 'Hủy',
      tone: 'warning'
    })
    if (confirmed) onCalculate()
  }

  const handleApprove = async () => {
    const confirmed = await confirm({
      title: 'Duyệt bảng lương tháng này?',
      description: 'Sau khi duyệt, bảng lương và dữ liệu chấm công cùng tháng sẽ bị khóa, không sửa được nữa.',
      confirmText: 'Duyệt bảng lương',
      cancelText: 'Hủy',
      tone: 'warning'
    })
    if (confirmed) onApprove()
  }

  const handlePay = async () => {
    const confirmed = await confirm({
      title: 'Xác nhận đã chi lương?',
      description:
        'Bảng lương sẽ chuyển sang trạng thái Đã chi lương. Chỉ xác nhận sau khi đã chuyển tiền cho nhân viên.',
      confirmText: 'Xác nhận đã chi',
      cancelText: 'Hủy',
      tone: 'warning'
    })
    if (confirmed) onPay()
  }

  return (
    <div className='flex flex-wrap items-center justify-between gap-3'>
      <div className='flex flex-wrap items-center gap-2'>
        <Button
          variant='primary'
          icon='calculator'
          loading={actionLoading === 'calculate'}
          disabled={calculateDisabled}
          onClick={handleCalculate}
        >
          {rowCount === 0 ? 'Tính lương' : 'Tính lại bảng lương'}
        </Button>

        {stage === 'DRAFT' && rowCount > 0 && (
          <Button
            icon='check-circle'
            loading={actionLoading === 'approve'}
            disabled={approveDisabled}
            onClick={handleApprove}
          >
            Duyệt bảng lương
          </Button>
        )}

        {stage === 'APPROVED' && (
          <Button
            variant='primary'
            icon='dollar'
            loading={actionLoading === 'pay'}
            disabled={payDisabled}
            onClick={handlePay}
          >
            Xác nhận chi lương
          </Button>
        )}

        {stage === 'PAID' && (
          <Tag tone='success' icon='check-circle'>
            Bảng lương đã chi xong
          </Tag>
        )}

        {stage === 'MIXED' && <Tag tone='danger'>Các dòng lương đang lệch trạng thái, cần kiểm tra lại dữ liệu</Tag>}
      </div>

      <div className='flex flex-wrap items-center gap-2'>
        {isLocked && (
          <Tag tone='neutral' icon='lock'>
            Đã khóa sổ
          </Tag>
        )}
        {isFuture && <Tag tone='attention'>Chưa thể tính lương tháng tương lai</Tag>}
        <IconButton icon='reload' label='Tải lại bảng lương' variant='secondary' onClick={onReload} />
      </div>
    </div>
  )
}

export default PayrollToolbar
