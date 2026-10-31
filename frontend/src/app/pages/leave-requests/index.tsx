import { useEffect, useMemo, useState } from 'react'
import {
  Button,
  Card,
  FilterBar,
  IconButton,
  PageHeader,
  Select,
  Tabs,
  useConfirm,
  useToast
} from '@/shared/design-system'
import useAuthenHook from '@/shared/hook/useAuthenHook'
import leaveRequestService from '@/shared/services/leave-request.service'
import employeeService from '@/shared/services/employee.service'
import { getErrorMessage } from '@/shared/utils/error.util'
import type { CreateLeaveRequestPayload, LeaveRequest, LeaveStatus } from '@/shared/types/leave-request.type'
import type { Employee } from '@/shared/types/employee.type'
import type { SpringPage } from '@/shared/types/http.type'
import LeaveRequestDetailModal from './components/leave-request-detail-modal'
import LeaveRequestFormModal from './components/leave-request-form-modal'
import LeaveRequestRejectModal from './components/leave-request-reject-modal'
import LeaveRequestStats from './components/leave-request-stats'
import LeaveRequestTable from './components/leave-request-table'
import { STATUS_META, formatDate, statusOptions } from './leave-request.util'

type LeaveTab = 'admin' | 'my'

const LeaveRequestsPage = () => {
  const { user } = useAuthenHook()
  const toast = useToast()
  const confirm = useConfirm()
  // API danh sách/duyệt/đăng ký hộ chỉ mở cho OWNER và HR_STAFF
  const isManager = (user?.roles ?? []).some((role) => role === 'HR_STAFF' || role === 'OWNER')

  const [myData, setMyData] = useState<LeaveRequest[]>([])
  const [adminData, setAdminData] = useState<LeaveRequest[]>([])
  const [loadingMy, setLoadingMy] = useState(false)
  const [loadingAdmin, setLoadingAdmin] = useState(false)
  const [myTotal, setMyTotal] = useState(0)
  const [adminTotal, setAdminTotal] = useState(0)
  const [page, setPage] = useState(0)
  const [pageSize, setPageSize] = useState(10)
  const [statusFilter, setStatusFilter] = useState<LeaveStatus | undefined>(undefined)
  const [activeTab, setActiveTab] = useState<LeaveTab>(isManager ? 'admin' : 'my')

  const [isCreateOpen, setIsCreateOpen] = useState(false)
  const [employees, setEmployees] = useState<Employee[]>([])
  const [loadingEmployees, setLoadingEmployees] = useState(false)

  const [detailTarget, setDetailTarget] = useState<LeaveRequest | null>(null)
  const [detailLoading, setDetailLoading] = useState(false)
  const [deciding, setDeciding] = useState(false)

  const [rejectTarget, setRejectTarget] = useState<LeaveRequest | null>(null)
  const [rejectReason, setRejectReason] = useState('')
  const [rejecting, setRejecting] = useState(false)

  // Đang xem tab "Đơn của tôi" thì số liệu và phân trang tính theo dữ liệu của chính mình
  const isMyTab = activeTab === 'my' || !isManager
  const visibleData = isMyTab ? myData : adminData
  const visibleTotal = isMyTab ? myTotal : adminTotal
  const visibleLoading = isMyTab ? loadingMy : loadingAdmin

  const stats = useMemo(
    () => ({
      total: visibleTotal,
      pending: visibleData.filter((item) => item.status === 'PENDING').length,
      approved: visibleData.filter((item) => item.status === 'APPROVED').length,
      rejected: visibleData.filter((item) => item.status === 'REJECTED').length
    }),
    [visibleData, visibleTotal]
  )

  const loadMy = async () => {
    setLoadingMy(true)
    try {
      const response = await leaveRequestService.getMy({ page, size: pageSize, status: statusFilter })
      const springPage = response.data.data as SpringPage<LeaveRequest>
      setMyData(springPage.content)
      setMyTotal(springPage.totalElements)
    } catch (error) {
      toast.danger(getErrorMessage(error))
    } finally {
      setLoadingMy(false)
    }
  }

  const loadAdmin = async () => {
    if (!isManager) return
    setLoadingAdmin(true)
    try {
      const response = await leaveRequestService.getAdminList({ page, size: pageSize, status: statusFilter })
      const springPage = response.data.data as SpringPage<LeaveRequest>
      setAdminData(springPage.content)
      setAdminTotal(springPage.totalElements)
    } catch (error) {
      toast.danger(getErrorMessage(error))
    } finally {
      setLoadingAdmin(false)
    }
  }

  const reload = () => {
    loadMy()
    loadAdmin()
  }

  useEffect(() => {
    reload()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [page, pageSize, statusFilter])

  const loadEmployees = async (search?: string) => {
    if (!isManager) return
    setLoadingEmployees(true)
    try {
      const response = await employeeService.getList({ page: 0, size: 50, search })
      const springPage = response.data.data as SpringPage<Employee>
      setEmployees(springPage.content)
    } catch (error) {
      toast.danger(getErrorMessage(error))
    } finally {
      setLoadingEmployees(false)
    }
  }

  const openCreate = () => {
    setIsCreateOpen(true)
    loadEmployees()
  }

  const handleCreate = async (payload: CreateLeaveRequestPayload, employeeId?: number) => {
    try {
      if (employeeId) {
        await leaveRequestService.createOnBehalf(employeeId, payload)
        toast.success('Đăng ký nghỉ hộ nhân viên thành công')
      } else {
        await leaveRequestService.create(payload)
        toast.success('Tạo đơn nghỉ phép thành công')
      }
      setIsCreateOpen(false)
      reload()
    } catch (error) {
      // Hiện đúng thông báo backend trả về, ví dụ tài khoản chưa liên kết hồ sơ nhân viên
      toast.danger(getErrorMessage(error))
    }
  }

  // Bấm vào dòng để xem chi tiết; nhân sự lấy bản đầy đủ từ API chi tiết
  const openDetail = async (record: LeaveRequest) => {
    setDetailTarget(record)
    if (!isManager) return

    setDetailLoading(true)
    try {
      const response = await leaveRequestService.getDetail(record.id)
      setDetailTarget(response.data.data as LeaveRequest)
    } catch (error) {
      toast.danger(getErrorMessage(error))
    } finally {
      setDetailLoading(false)
    }
  }

  const closeDetail = () => setDetailTarget(null)

  const handleApprove = async (record: LeaveRequest) => {
    const confirmed = await confirm({
      title: 'Duyệt đơn nghỉ phép?',
      description: `Duyệt đơn của ${record.employee.fullName} từ ${formatDate(record.startDate)} đến ${formatDate(
        record.endDate
      )}. Công và quỹ phép sẽ được cập nhật.`,
      confirmText: 'Duyệt đơn'
    })
    if (!confirmed) return

    setDeciding(true)
    try {
      await leaveRequestService.approve(record.id)
      toast.success('Duyệt đơn thành công')
      closeDetail()
      reload()
    } catch (error) {
      toast.danger(getErrorMessage(error))
    } finally {
      setDeciding(false)
    }
  }

  const openReject = (record: LeaveRequest) => {
    setRejectReason('')
    setRejectTarget(record)
    closeDetail()
  }

  const closeReject = () => {
    setRejectTarget(null)
    setRejectReason('')
  }

  const handleReject = async () => {
    if (!rejectTarget) return
    if (!rejectReason.trim()) {
      toast.warning('Nhập lý do từ chối')
      return
    }

    setRejecting(true)
    try {
      await leaveRequestService.reject(rejectTarget.id, rejectReason.trim())
      toast.success('Từ chối đơn thành công')
      closeReject()
      reload()
    } catch (error) {
      toast.danger(getErrorMessage(error))
    } finally {
      setRejecting(false)
    }
  }

  return (
    <div className='mx-auto flex max-w-7xl flex-col gap-5'>
      <PageHeader
        title='Nghỉ phép'
        description='Tạo đơn nghỉ, theo dõi trạng thái và duyệt đơn cho nhân viên.'
        actions={
          <>
            <IconButton
              icon='reload'
              label='Tải lại'
              variant='secondary'
              loading={loadingMy || loadingAdmin}
              onClick={reload}
            />
            <Button variant='primary' icon='plus' onClick={openCreate}>
              Tạo đơn nghỉ
            </Button>
          </>
        }
      />

      <LeaveRequestStats
        total={visibleTotal}
        pending={stats.pending}
        approved={stats.approved}
        rejected={stats.rejected}
      />

      <Card flush title='Danh sách đơn nghỉ phép' icon='file-text'>
        {isManager && (
          <div className='px-[18px]'>
            <Tabs
              value={activeTab}
              onChange={(key) => {
                setActiveTab(key as LeaveTab)
                setPage(0)
              }}
              tabs={[
                { value: 'admin', label: 'Quản lý đơn', count: adminTotal },
                { value: 'my', label: 'Đơn của tôi' }
              ]}
            />
          </div>
        )}

        <FilterBar
          onReset={() => setStatusFilter(undefined)}
          chips={
            statusFilter
              ? [
                  {
                    key: 'status',
                    label: `Trạng thái: ${STATUS_META[statusFilter].label}`,
                    onRemove: () => setStatusFilter(undefined)
                  }
                ]
              : []
          }
        >
          <Select
            aria-label='Lọc trạng thái'
            placeholder='Tất cả trạng thái'
            className='w-[180px]'
            options={statusOptions}
            value={statusFilter ?? ''}
            onChange={(event) => {
              setStatusFilter((event.target.value || undefined) as LeaveStatus | undefined)
              setPage(0)
            }}
          />
        </FilterBar>

        <LeaveRequestTable
          data={visibleData}
          isLoading={visibleLoading}
          page={page}
          pageSize={pageSize}
          total={visibleTotal}
          onPageChange={setPage}
          onPageSizeChange={(size) => {
            setPageSize(size)
            setPage(0)
          }}
          onOpenDetail={openDetail}
        />
      </Card>

      <LeaveRequestFormModal
        open={isCreateOpen}
        canChooseEmployee={isManager}
        employees={employees}
        loadingEmployees={loadingEmployees}
        onSearchEmployees={loadEmployees}
        onCancel={() => setIsCreateOpen(false)}
        onSubmit={handleCreate}
      />

      <LeaveRequestDetailModal
        open={Boolean(detailTarget)}
        request={detailTarget}
        isLoading={detailLoading}
        isApproving={deciding}
        canDecide={isManager}
        onClose={closeDetail}
        onApprove={handleApprove}
        onReject={openReject}
      />

      <LeaveRequestRejectModal
        target={rejectTarget}
        reason={rejectReason}
        isRejecting={rejecting}
        onReasonChange={setRejectReason}
        onCancel={closeReject}
        onSubmit={handleReject}
      />
    </div>
  )
}

export default LeaveRequestsPage
