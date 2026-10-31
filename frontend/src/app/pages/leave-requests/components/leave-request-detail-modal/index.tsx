import { Alert, Avatar, Button, DescriptionList, Dialog, Skeleton, StatusBadge, Tag } from '@/shared/design-system'
import type { LeaveRequest } from '@/shared/types/leave-request.type'
import { LEAVE_TYPE_META, STATUS_META, countDays, formatDate } from '../../leave-request.util'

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
    <Dialog
      open={open}
      size='lg'
      icon='file-text'
      title='Chi tiết đơn nghỉ phép'
      onClose={onClose}
      footer={
        <>
          <Button variant='secondary' onClick={onClose}>
            Đóng
          </Button>
          {showActions && request && (
            <>
              <Button variant='danger-ghost' icon='close-circle' onClick={() => onReject(request)}>
                Từ chối
              </Button>
              <Button variant='primary' icon='check-circle' loading={isApproving} onClick={() => onApprove(request)}>
                Duyệt đơn
              </Button>
            </>
          )}
        </>
      }
    >
      {isLoading || !request ? (
        <Skeleton lines={6} />
      ) : (
        <div className='flex flex-col gap-5'>
          <div className='border-border-subtle bg-surface-subtle rounded-card flex items-center gap-3 border px-4 py-3'>
            <Avatar name={request.employee.fullName} size={44} />
            <div className='min-w-0'>
              <div className='text-text-strong font-semibold'>{request.employee.fullName}</div>
              <div className='text-text-secondary text-xs'>
                <span className='sb-mono'>{request.employee.code}</span>
                {request.employee.department ? ` · ${request.employee.department}` : ''}
                {request.employee.position ? ` · ${request.employee.position}` : ''}
              </div>
              <div className='text-text-muted text-xs'>
                {request.employee.email ?? 'Chưa có email'}
                {request.employee.phone ? ` · ${request.employee.phone}` : ''}
              </div>
            </div>
          </div>

          <DescriptionList
            layout='stacked'
            items={[
              {
                label: 'Loại nghỉ',
                value: (
                  <Tag tone={LEAVE_TYPE_META[request.leaveType].tone}>{LEAVE_TYPE_META[request.leaveType].label}</Tag>
                )
              },
              {
                label: 'Trạng thái',
                value: <StatusBadge kind='leave' status={request.status} label={STATUS_META[request.status].label} />
              },
              {
                label: 'Thời gian nghỉ',
                value: `${formatDate(request.startDate)} → ${formatDate(request.endDate)} (${countDays(
                  request.startDate,
                  request.endDate
                )} ngày)`
              },
              { label: 'Ngày gửi', value: formatDateTime(request.createdAt) },
              { label: 'Người gửi', value: request.requestedBy || '—' },
              {
                label: 'Lý do',
                value: <span className='text-text-body whitespace-pre-line'>{request.reason}</span>
              }
            ]}
          />

          {request.status === 'REJECTED' && (
            <Alert tone='danger' title='Đơn đã bị từ chối'>
              {request.rejectReason?.trim() || 'Không có lý do được ghi lại'}
            </Alert>
          )}

          {request.status === 'APPROVED' && (
            <Alert tone='success' title='Đơn đã được duyệt'>
              Công và quỹ phép đã được cập nhật.
            </Alert>
          )}

          {request.status === 'PENDING' && !canDecide && <Alert tone='info' title='Đơn đang chờ nhân sự duyệt' />}
        </div>
      )}
    </Dialog>
  )
}

export default LeaveRequestDetailModal
