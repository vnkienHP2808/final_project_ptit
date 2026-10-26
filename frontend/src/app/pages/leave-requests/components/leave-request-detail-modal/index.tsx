import { Alert, Avatar, Button, Descriptions, Flex, Modal, Skeleton, Tag } from 'antd'
import { CheckCircleOutlined, CloseCircleOutlined } from '@ant-design/icons'
import type { LeaveRequest } from '@/shared/types/leave-request.type'
import { LEAVE_TYPE_META, STATUS_META, countDays, formatDate, getInitials } from '../../leave-request.util'

interface LeaveRequestDetailModalProps {
  open: boolean
  request: LeaveRequest | null
  isLoading: boolean
  isApproving: boolean
  canDecide: boolean
  onClose: () => void
  onApprove: (request: LeaveRequest) => void
  onReject: (request: LeaveRequest) => void
}

const formatDateTime = (value: string) => {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  return date.toLocaleString('vi-VN')
}

const LeaveRequestDetailModal = ({
  open,
  request,
  isLoading,
  isApproving,
  canDecide,
  onClose,
  onApprove,
  onReject
}: LeaveRequestDetailModalProps) => {
  const isPending = request?.status === 'PENDING'
  const showActions = Boolean(canDecide && request && isPending)

  return (
    <Modal
      title='Chi tiết đơn nghỉ phép'
      open={open}
      onCancel={onClose}
      width={720}
      destroyOnClose
      footer={
        <Flex justify='flex-end' gap={8}>
          <Button onClick={onClose}>Đóng</Button>
          {showActions && (
            <>
              <Button danger icon={<CloseCircleOutlined />} onClick={() => request && onReject(request)}>
                Từ chối
              </Button>
              <Button
                type='primary'
                icon={<CheckCircleOutlined />}
                loading={isApproving}
                onClick={() => request && onApprove(request)}
              >
                Duyệt đơn
              </Button>
            </>
          )}
        </Flex>
      }
    >
      {isLoading || !request ? (
        <Skeleton active paragraph={{ rows: 6 }} />
      ) : (
        <div className='mt-4 flex flex-col gap-5'>
          <div className='rounded-xl border border-slate-200 bg-slate-50 px-4 py-3'>
            <Flex align='center' gap={12}>
              <Avatar size={44} className='!bg-blue-100 !font-semibold !text-blue-700'>
                {getInitials(request.employee.fullName)}
              </Avatar>
              <div className='min-w-0'>
                <div className='font-semibold text-slate-800'>{request.employee.fullName}</div>
                <div className='text-xs text-slate-500'>
                  {request.employee.code}
                  {request.employee.department ? ` · ${request.employee.department}` : ''}
                  {request.employee.position ? ` · ${request.employee.position}` : ''}
                </div>
                <div className='text-xs text-slate-400'>
                  {request.employee.email ?? 'Chưa có email'}
                  {request.employee.phone ? ` · ${request.employee.phone}` : ''}
                </div>
              </div>
            </Flex>
          </div>

          <Descriptions
            column={2}
            size='small'
            labelStyle={{ width: 130, color: '#64748b' }}
            items={[
              {
                key: 'leaveType',
                label: 'Loại nghỉ',
                children: (
                  <Tag color={LEAVE_TYPE_META[request.leaveType].color}>{LEAVE_TYPE_META[request.leaveType].label}</Tag>
                )
              },
              {
                key: 'status',
                label: 'Trạng thái',
                children: <Tag color={STATUS_META[request.status].color}>{STATUS_META[request.status].label}</Tag>
              },
              {
                key: 'period',
                label: 'Thời gian nghỉ',
                children: `${formatDate(request.startDate)} → ${formatDate(request.endDate)} (${countDays(
                  request.startDate,
                  request.endDate
                )} ngày)`
              },
              { key: 'createdAt', label: 'Ngày gửi', children: formatDateTime(request.createdAt) },
              {
                key: 'requestedBy',
                label: 'Người gửi',
                children: request.requestedBy || '—'
              },
              {
                key: 'reason',
                label: 'Lý do',
                span: 2,
                children: <span className='whitespace-pre-line text-slate-700'>{request.reason}</span>
              }
            ]}
          />

          {request.status === 'REJECTED' && (
            <Alert
              type='error'
              showIcon
              message='Đơn đã bị từ chối'
              description={request.rejectReason?.trim() || 'Không có lý do được ghi lại'}
            />
          )}

          {request.status === 'APPROVED' && (
            <Alert
              type='success'
              showIcon
              message='Đơn đã được duyệt'
              description='Công và quỹ phép đã được cập nhật.'
            />
          )}

          {request.status === 'PENDING' && !canDecide && (
            <Alert type='info' showIcon message='Đơn đang chờ nhân sự duyệt' />
          )}
        </div>
      )}
    </Modal>
  )
}

export default LeaveRequestDetailModal
