import { Button, Flex, Popconfirm, Space, Tag, Tooltip } from 'antd'
import {
  CalculatorOutlined,
  CheckCircleOutlined,
  DollarOutlined,
  LockOutlined,
  ReloadOutlined
} from '@ant-design/icons'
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
  const calculateDisabled = isLocked || isFuture || actionLoading !== null
  const approveDisabled = stage !== 'DRAFT' || rowCount === 0 || actionLoading !== null
  const payDisabled = stage !== 'APPROVED' || actionLoading !== null

  const calculateButton = (
    <Button
      type='primary'
      icon={<CalculatorOutlined />}
      loading={actionLoading === 'calculate'}
      disabled={calculateDisabled}
      onClick={rowCount === 0 ? onCalculate : undefined}
    >
      {rowCount === 0 ? 'Tính lương' : 'Tính lại bảng lương'}
    </Button>
  )

  return (
    <Flex align='center' justify='space-between' gap={12} wrap='wrap'>
      <Space wrap>
        {rowCount === 0 ? (
          calculateButton
        ) : (
          <Popconfirm
            title='Tính lại bảng lương?'
            description='Công và các khoản tính tự động sẽ được cập nhật lại từ chấm công. Phụ cấp, thưởng và khấu trừ đã nhập tay vẫn được giữ nguyên.'
            okText='Tính lại'
            cancelText='Hủy'
            onConfirm={onCalculate}
            disabled={calculateDisabled}
          >
            {calculateButton}
          </Popconfirm>
        )}

        {stage === 'DRAFT' && rowCount > 0 && (
          <Popconfirm
            title='Duyệt bảng lương tháng này?'
            description='Sau khi duyệt, bảng lương và dữ liệu chấm công cùng tháng sẽ bị khóa, không sửa được nữa.'
            okText='Duyệt bảng lương'
            cancelText='Hủy'
            onConfirm={onApprove}
            disabled={approveDisabled}
          >
            <Button
              icon={<CheckCircleOutlined />}
              loading={actionLoading === 'approve'}
              disabled={approveDisabled}
              className='!border-blue-200 !text-blue-600'
            >
              Duyệt bảng lương
            </Button>
          </Popconfirm>
        )}

        {stage === 'APPROVED' && (
          <Popconfirm
            title='Xác nhận đã chi lương?'
            description='Bảng lương sẽ chuyển sang trạng thái Đã chi lương. Chỉ xác nhận sau khi đã chuyển tiền cho nhân viên.'
            okText='Xác nhận đã chi'
            cancelText='Hủy'
            onConfirm={onPay}
            disabled={payDisabled}
          >
            <Button
              type='primary'
              icon={<DollarOutlined />}
              loading={actionLoading === 'pay'}
              disabled={payDisabled}
              className='!bg-emerald-600'
            >
              Xác nhận chi lương
            </Button>
          </Popconfirm>
        )}

        {stage === 'PAID' && (
          <Tag color='green' icon={<CheckCircleOutlined />} className='!mr-0 !px-3 !py-1'>
            Bảng lương đã chi xong
          </Tag>
        )}

        {stage === 'MIXED' && (
          <Tag color='red' className='!mr-0'>
            Các dòng lương đang lệch trạng thái, cần kiểm tra lại dữ liệu
          </Tag>
        )}
      </Space>

      <Space wrap>
        {isLocked && (
          <Tag icon={<LockOutlined />} color='default' className='!mr-0'>
            Đã khóa sổ
          </Tag>
        )}
        {isFuture && <Tag color='orange'>Chưa thể tính lương tháng tương lai</Tag>}
        <Tooltip title='Tải lại bảng lương'>
          <Button icon={<ReloadOutlined />} onClick={onReload} aria-label='Tải lại bảng lương' />
        </Tooltip>
      </Space>
    </Flex>
  )
}

export default PayrollToolbar
