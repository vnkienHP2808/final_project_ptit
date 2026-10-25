import { useEffect, useMemo, useState } from 'react'
import {
  Avatar,
  Button,
  Card,
  Col,
  Empty,
  Flex,
  Form,
  Input,
  Modal,
  Row,
  Select,
  Space,
  Table,
  Tabs,
  Tag,
  Tooltip,
  Typography,
  message
} from 'antd'
import type { ColumnsType } from 'antd/es/table'
import {
  CheckCircleOutlined,
  CloseCircleOutlined,
  EyeOutlined,
  FileTextOutlined,
  PlusOutlined,
  ReloadOutlined
} from '@ant-design/icons'
import useAuthenHook from '@/shared/hook/useAuthenHook'
import leaveRequestService from '@/shared/services/leave-request.service'
import employeeService from '@/shared/services/employee.service'
import { getErrorMessage } from '@/shared/utils/error.util'
import type { CreateLeaveRequestPayload, LeaveRequest, LeaveStatus, LeaveType } from '@/shared/types/leave-request.type'
import type { Employee } from '@/shared/types/employee.type'
import type { SpringPage } from '@/shared/types/http.type'
import LeaveRequestDetailModal from './components/leave-request-detail-modal'
import {
  LEAVE_TYPE_META,
  STATUS_META,
  countDays,
  formatDate,
  getInitials,
  leaveTypeOptions,
  statusOptions
} from './leave-request.util'

const LeaveRequestsPage = () => {
  const { user } = useAuthenHook()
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
  const [activeTab, setActiveTab] = useState(isManager ? 'admin' : 'my')

  const [isCreateOpen, setIsCreateOpen] = useState(false)
  const [saving, setSaving] = useState(false)
  const [employees, setEmployees] = useState<Employee[]>([])
  const [loadingEmployees, setLoadingEmployees] = useState(false)

  const [detailTarget, setDetailTarget] = useState<LeaveRequest | null>(null)
  const [detailLoading, setDetailLoading] = useState(false)
  const [deciding, setDeciding] = useState(false)

  const [rejectTarget, setRejectTarget] = useState<LeaveRequest | null>(null)
  const [rejectReason, setRejectReason] = useState('')
  const [rejecting, setRejecting] = useState(false)

  const [form] = Form.useForm()

  // Đang xem tab "Đơn của tôi" thì số liệu và phân trang tính theo dữ liệu của chính mình
  const isMyTab = activeTab === 'my' || !isManager
  const visibleData = isMyTab ? myData : adminData
  const visibleTotal = isMyTab ? myTotal : adminTotal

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
      message.error(getErrorMessage(error))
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
      message.error(getErrorMessage(error))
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
      message.error(getErrorMessage(error))
    } finally {
      setLoadingEmployees(false)
    }
  }

  const openCreate = () => {
    form.resetFields()
    setIsCreateOpen(true)
    loadEmployees()
  }

  const handleCreate = async () => {
    const values = await form.validateFields().catch(() => null)
    if (!values) return

    const payload: CreateLeaveRequestPayload = {
      leaveType: values.leaveType,
      startDate: values.startDate,
      endDate: values.endDate,
      reason: values.reason
    }

    setSaving(true)
    try {
      if (values.employeeId) {
        await leaveRequestService.createOnBehalf(values.employeeId, payload)
        message.success('Đăng ký nghỉ hộ nhân viên thành công')
      } else {
        await leaveRequestService.create(payload)
        message.success('Tạo đơn nghỉ phép thành công')
      }
      setIsCreateOpen(false)
      form.resetFields()
      reload()
    } catch (error) {
      // Hiện đúng thông báo backend trả về, ví dụ tài khoản chưa liên kết hồ sơ nhân viên
      message.error(getErrorMessage(error))
    } finally {
      setSaving(false)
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
      message.error(getErrorMessage(error))
    } finally {
      setDetailLoading(false)
    }
  }

  const closeDetail = () => setDetailTarget(null)

  const handleApprove = async (record: LeaveRequest) => {
    setDeciding(true)
    try {
      await leaveRequestService.approve(record.id)
      message.success('Duyệt đơn thành công')
      closeDetail()
      reload()
    } catch (error) {
      message.error(getErrorMessage(error))
    } finally {
      setDeciding(false)
    }
  }

  const openReject = (record: LeaveRequest) => {
    setRejectReason('')
    setRejectTarget(record)
    closeDetail()
  }

  const handleReject = async () => {
    if (!rejectTarget) return
    if (!rejectReason.trim()) {
      message.warning('Nhập lý do từ chối')
      return
    }

    setRejecting(true)
    try {
      await leaveRequestService.reject(rejectTarget.id, rejectReason.trim())
      message.success('Từ chối đơn thành công')
      setRejectTarget(null)
      setRejectReason('')
      reload()
    } catch (error) {
      message.error(getErrorMessage(error))
    } finally {
      setRejecting(false)
    }
  }

  const columns: ColumnsType<LeaveRequest> = [
    {
      title: 'Nhân viên',
      key: 'employee',
      render: (_, record) => (
        <Flex align='center' gap={10}>
          <Avatar className='!bg-blue-100 !font-semibold !text-blue-700'>
            {getInitials(record.employee.fullName)}
          </Avatar>
          <div>
            <div className='font-medium text-slate-800'>{record.employee.fullName}</div>
            <div className='text-xs text-slate-400'>{record.employee.code}</div>
          </div>
        </Flex>
      )
    },
    {
      title: 'Loại nghỉ',
      dataIndex: 'leaveType',
      key: 'leaveType',
      render: (value: LeaveType) => <Tag color={LEAVE_TYPE_META[value].color}>{LEAVE_TYPE_META[value].label}</Tag>
    },
    {
      title: 'Thời gian',
      key: 'period',
      render: (_, record) => (
        <div>
          <div className='text-slate-700'>
            {formatDate(record.startDate)} → {formatDate(record.endDate)}
          </div>
          <div className='text-xs text-slate-400'>{countDays(record.startDate, record.endDate)} ngày</div>
        </div>
      )
    },
    {
      title: 'Lý do',
      dataIndex: 'reason',
      key: 'reason',
      ellipsis: true,
      render: (reason: string) => (
        <Tooltip title={reason}>
          <span className='text-slate-600'>{reason}</span>
        </Tooltip>
      )
    },
    {
      title: 'Trạng thái',
      dataIndex: 'status',
      key: 'status',
      render: (status: LeaveStatus) => <Tag color={STATUS_META[status].color}>{STATUS_META[status].label}</Tag>
    },
    {
      title: 'Thao tác',
      key: 'actions',
      width: 120,
      render: (_, record) => (
        <Button size='small' icon={<EyeOutlined />} onClick={() => openDetail(record)}>
          Chi tiết
        </Button>
      )
    }
  ]

  const pagination = {
    current: page + 1,
    pageSize,
    total: visibleTotal,
    showSizeChanger: true,
    pageSizeOptions: [10, 20, 50],
    showTotal: (count: number, range: [number, number]) => `${range[0]}–${range[1]} trong ${count} đơn`,
    onChange: (nextPage: number, nextPageSize: number) => {
      setPage(nextPage - 1)
      setPageSize(nextPageSize)
    },
    className: '!mt-4 !mb-0'
  }

  const tableCommon = {
    rowKey: 'id',
    locale: { emptyText: <Empty description='Chưa có đơn nghỉ phép' /> },
    scroll: { x: 1000 },
    pagination,
    onRow: (record: LeaveRequest) => ({
      onClick: () => openDetail(record),
      style: { cursor: 'pointer' }
    })
  }

  return (
    <div className='mx-auto flex max-w-7xl flex-col gap-5'>
      <Flex align='flex-start' justify='space-between' gap={16} wrap='wrap'>
        <div>
          <Flex align='center' gap={10}>
            <Flex align='center' justify='center' className='size-10 rounded-xl bg-violet-50 text-violet-600'>
              <FileTextOutlined className='text-lg' />
            </Flex>
            <div>
              <Typography.Title level={3} className='!mb-0'>
                Nghỉ phép
              </Typography.Title>
              <Typography.Text type='secondary'>
                Tạo đơn nghỉ, theo dõi trạng thái và duyệt đơn cho nhân viên.
              </Typography.Text>
            </div>
          </Flex>
        </div>
        <Space wrap>
          <Button icon={<ReloadOutlined />} onClick={reload} aria-label='Tải lại' />
          <Button type='primary' icon={<PlusOutlined />} onClick={openCreate}>
            Tạo đơn nghỉ
          </Button>
        </Space>
      </Flex>

      <div className='grid grid-cols-2 gap-3 lg:grid-cols-4'>
        <Card className='!rounded-2xl !border-slate-200/80 !shadow-sm' styles={{ body: { padding: 18 } }}>
          <div className='text-xs font-medium tracking-wide text-slate-500 uppercase'>Tổng đơn</div>
          <div className='mt-1 text-2xl font-semibold text-slate-800'>{visibleTotal}</div>
          <div className='mt-1 text-xs text-slate-400'>Tất cả đơn nghỉ</div>
        </Card>
        <Card className='!rounded-2xl !border-slate-200/80 !shadow-sm' styles={{ body: { padding: 18 } }}>
          <Flex align='center' justify='space-between'>
            <div>
              <div className='text-xs font-medium tracking-wide text-slate-500 uppercase'>Chờ duyệt</div>
              <div className='mt-1 text-2xl font-semibold text-amber-600'>{stats.pending}</div>
              <div className='mt-1 text-xs text-slate-400'>Trong trang hiện tại</div>
            </div>
            <Flex align='center' justify='center' className='size-10 rounded-xl bg-amber-50 text-amber-600'>
              <FileTextOutlined />
            </Flex>
          </Flex>
        </Card>
        <Card className='!rounded-2xl !border-slate-200/80 !shadow-sm' styles={{ body: { padding: 18 } }}>
          <Flex align='center' justify='space-between'>
            <div>
              <div className='text-xs font-medium tracking-wide text-slate-500 uppercase'>Đã duyệt</div>
              <div className='mt-1 text-2xl font-semibold text-emerald-600'>{stats.approved}</div>
              <div className='mt-1 text-xs text-slate-400'>Trong trang hiện tại</div>
            </div>
            <Flex align='center' justify='center' className='size-10 rounded-xl bg-emerald-50 text-emerald-600'>
              <CheckCircleOutlined />
            </Flex>
          </Flex>
        </Card>
        <Card className='!rounded-2xl !border-slate-200/80 !shadow-sm' styles={{ body: { padding: 18 } }}>
          <Flex align='center' justify='space-between'>
            <div>
              <div className='text-xs font-medium tracking-wide text-slate-500 uppercase'>Từ chối</div>
              <div className='mt-1 text-2xl font-semibold text-red-500'>{stats.rejected}</div>
              <div className='mt-1 text-xs text-slate-400'>Trong trang hiện tại</div>
            </div>
            <Flex align='center' justify='center' className='size-10 rounded-xl bg-red-50 text-red-500'>
              <CloseCircleOutlined />
            </Flex>
          </Flex>
        </Card>
      </div>

      <Card className='!rounded-2xl !border-slate-200/80 !shadow-sm' styles={{ body: { padding: 0 } }}>
        <div className='flex flex-wrap items-center gap-3 border-b border-slate-100 px-4 py-3'>
          <Select
            allowClear
            placeholder='Lọc trạng thái'
            style={{ width: 180 }}
            value={statusFilter}
            onChange={(value) => {
              setStatusFilter(value)
              setPage(0)
            }}
            options={statusOptions}
          />
          {statusFilter && (
            <Button type='link' size='small' onClick={() => setStatusFilter(undefined)}>
              Xóa bộ lọc
            </Button>
          )}
        </div>

        {isManager ? (
          <Tabs
            activeKey={activeTab}
            onChange={(key) => {
              setActiveTab(key)
              setPage(0)
            }}
            tabBarStyle={{ paddingLeft: 16, paddingRight: 16, marginTop: 4, marginBottom: 0 }}
            items={[
              {
                key: 'admin',
                label: `Quản lý đơn (${adminTotal})`,
                children: (
                  <div className='px-4 pt-2 pb-4'>
                    <Table {...tableCommon} columns={columns} dataSource={adminData} loading={loadingAdmin} />
                  </div>
                )
              },
              {
                key: 'my',
                label: 'Đơn của tôi',
                children: (
                  <div className='px-4 pt-2 pb-4'>
                    <Table {...tableCommon} columns={columns} dataSource={myData} loading={loadingMy} />
                  </div>
                )
              }
            ]}
          />
        ) : (
          <div className='px-4 pt-2 pb-4'>
            <Table {...tableCommon} columns={columns} dataSource={myData} loading={loadingMy} />
          </div>
        )}
      </Card>

      <Modal
        title='Tạo đơn nghỉ phép'
        open={isCreateOpen}
        onOk={handleCreate}
        confirmLoading={saving}
        onCancel={() => setIsCreateOpen(false)}
        okText='Gửi đơn'
        cancelText='Hủy'
        destroyOnClose
      >
        <Form form={form} layout='vertical' className='mt-4'>
          {isManager && (
            <Form.Item
              name='employeeId'
              label='Đăng ký cho'
              extra='Để trống nếu tự đăng ký cho mình. Chọn nhân viên khi đăng ký nghỉ hộ.'
            >
              <Select
                allowClear
                showSearch
                placeholder='Tự đăng ký cho mình'
                loading={loadingEmployees}
                filterOption={false}
                onSearch={(value) => loadEmployees(value.trim() || undefined)}
                options={employees.map((employee) => ({
                  value: employee.id,
                  label: `${employee.code} · ${employee.fullName}`
                }))}
              />
            </Form.Item>
          )}
          <Form.Item name='leaveType' label='Loại nghỉ' rules={[{ required: true, message: 'Chọn loại nghỉ' }]}>
            <Select options={leaveTypeOptions} placeholder='Chọn loại nghỉ' />
          </Form.Item>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name='startDate' label='Từ ngày' rules={[{ required: true, message: 'Chọn ngày bắt đầu' }]}>
                <Input type='date' />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item
                name='endDate'
                label='Đến ngày'
                dependencies={['startDate']}
                rules={[
                  { required: true, message: 'Chọn ngày kết thúc' },
                  ({ getFieldValue }) => ({
                    validator(_, value) {
                      const startDate = getFieldValue('startDate')
                      if (!value || !startDate || new Date(value) >= new Date(startDate)) return Promise.resolve()
                      return Promise.reject(new Error('Ngày kết thúc phải sau ngày bắt đầu'))
                    }
                  })
                ]}
              >
                <Input type='date' />
              </Form.Item>
            </Col>
          </Row>
          <Form.Item name='reason' label='Lý do' rules={[{ required: true, message: 'Nhập lý do nghỉ' }]}>
            <Input.TextArea rows={3} maxLength={500} showCount placeholder='Mô tả lý do nghỉ phép' />
          </Form.Item>
        </Form>
      </Modal>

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

      <Modal
        title={rejectTarget ? `Từ chối đơn của ${rejectTarget.employee.fullName}` : 'Từ chối đơn nghỉ phép'}
        open={Boolean(rejectTarget)}
        onOk={handleReject}
        confirmLoading={rejecting}
        onCancel={() => {
          setRejectTarget(null)
          setRejectReason('')
        }}
        okText='Từ chối'
        cancelText='Hủy'
        okButtonProps={{ danger: true }}
        styles={{ body: { paddingBottom: 20 } }}
      >
        <div className='mt-2'>
          <Input.TextArea
            rows={3}
            maxLength={500}
            autoFocus
            placeholder='Nhập lý do từ chối (bắt buộc)'
            value={rejectReason}
            onChange={(e) => setRejectReason(e.target.value)}
          />
          <div className='mt-1.5 flex items-center justify-between gap-3 text-xs text-slate-400'>
            <span>Lý do sẽ được gửi tới nhân viên.</span>
            <span className={rejectReason.length >= 480 ? 'text-amber-600' : undefined}>{rejectReason.length}/500</span>
          </div>
        </div>
      </Modal>
    </div>
  )
}

export default LeaveRequestsPage
