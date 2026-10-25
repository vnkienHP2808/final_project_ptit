import { useEffect, useMemo, useState } from 'react'
import {
  Alert,
  Avatar,
  Button,
  Card,
  Col,
  Empty,
  Flex,
  Form,
  Input,
  InputNumber,
  Modal,
  Popconfirm,
  Row,
  Select,
  Space,
  Switch,
  Table,
  Tag,
  Typography,
  Upload,
  message
} from 'antd'
import type { ColumnsType } from 'antd/es/table'
import {
  DeleteOutlined,
  DisconnectOutlined,
  EditOutlined,
  FileTextOutlined,
  PictureOutlined,
  PlusOutlined,
  ReloadOutlined,
  TeamOutlined,
  UploadOutlined
} from '@ant-design/icons'
import employeeService from '@/shared/services/employee.service'
import { ROLE_LABELS } from '@/shared/constants/role.constant'
import { getErrorMessage } from '@/shared/utils/error.util'
import type { RoleCode } from '@/shared/types/auth.type'
import type {
  ContractType,
  CreateEmployeeRequest,
  Employee,
  EmployeeListParams,
  UpdateEmployeeRequest
} from '@/shared/types/employee.type'
import type { SpringPage } from '@/shared/types/http.type'

const CONTRACT_TYPE_META: Record<ContractType, { label: string; color: string }> = {
  PROBATION: { label: 'Thử việc', color: 'gold' },
  FIXED_TERM: { label: 'Có thời hạn', color: 'blue' },
  INDEFINITE: { label: 'Không thời hạn', color: 'green' }
}

const contractTypeOptions = Object.entries(CONTRACT_TYPE_META).map(([value, meta]) => ({
  value,
  label: meta.label
}))

const genderOptions = [
  { value: 'MALE', label: 'Nam' },
  { value: 'FEMALE', label: 'Nữ' },
  { value: 'OTHER', label: 'Khác' }
]

const LINKABLE_ROLES: RoleCode[] = ['HR_STAFF', 'ACCOUNTANT', 'SALES_STAFF', 'WAREHOUSE_STAFF']

const linkRoleOptions = LINKABLE_ROLES.map((role) => ({
  value: role,
  label: ROLE_LABELS[role]
}))

const MAX_FILE_SIZE = 5 * 1024 * 1024
const CONTRACT_FILE_TYPES = ['application/pdf', 'image/jpeg', 'image/jpg', 'image/png', 'image/webp']
const PHOTO_FILE_TYPES = ['image/jpeg', 'image/jpg', 'image/png', 'image/webp']

const validateEmployeeFile = (file: File, imagesOnly: boolean) => {
  if (file.size > MAX_FILE_SIZE) {
    message.error('Kích thước tệp không được vượt quá 5MB')
    return false
  }
  const allowedTypes = imagesOnly ? PHOTO_FILE_TYPES : CONTRACT_FILE_TYPES
  if (!allowedTypes.includes(file.type)) {
    message.error(imagesOnly ? 'Chỉ chấp nhận ảnh JPG, PNG hoặc WEBP' : 'Chỉ chấp nhận tệp PDF, JPG, PNG hoặc WEBP')
    return false
  }
  return true
}

const inferRoleCodes = (employee: Employee): RoleCode[] => {
  const text = `${employee.department ?? ''} ${employee.position ?? ''}`.toLowerCase()
  if (text.includes('nhân sự') || text.includes('hr')) return ['HR_STAFF']
  if (text.includes('kế toán') || text.includes('tài chính')) return ['ACCOUNTANT']
  if (text.includes('kho')) return ['WAREHOUSE_STAFF']
  if (text.includes('bán hàng') || text.includes('kinh doanh')) return ['SALES_STAFF']
  return []
}

const formatCurrency = (value: number) => new Intl.NumberFormat('vi-VN').format(value) + ' đ'

const formatDate = (value?: string | null) => (value ? new Date(value).toLocaleDateString('vi-VN') : '—')

const getInitials = (name: string) =>
  name
    .split(' ')
    .filter(Boolean)
    .slice(-2)
    .map((part) => part[0]?.toUpperCase())
    .join('')

const EmployeesPage = () => {
  const [data, setData] = useState<Employee[]>([])
  const [loading, setLoading] = useState(false)
  const [page, setPage] = useState(0)
  const [pageSize, setPageSize] = useState(10)
  const [total, setTotal] = useState(0)
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [contractType, setContractType] = useState<ContractType | undefined>(undefined)
  const [isModalOpen, setIsModalOpen] = useState(false)
  const [editing, setEditing] = useState<Employee | null>(null)
  const [linkTarget, setLinkTarget] = useState<Employee | null>(null)
  const [saving, setSaving] = useState(false)
  const [linking, setLinking] = useState(false)
  const [contractFile, setContractFile] = useState<File | null>(null)
  const [photoFile, setPhotoFile] = useState<File | null>(null)
  const [form] = Form.useForm()
  const [linkForm] = Form.useForm()
  const createAccount = Form.useWatch('createAccount', form)

  const load = async (params: Partial<EmployeeListParams> = {}) => {
    setLoading(true)
    try {
      const response = await employeeService.getList({
        page,
        size: pageSize,
        search: search || undefined,
        contractType,
        ...params
      })
      const springPage = response.data.data as SpringPage<Employee>
      setData(springPage.content)
      setTotal(springPage.totalElements)
    } catch {
      message.error('Không tải được danh sách nhân viên')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [page, pageSize, search, contractType])

  const stats = useMemo(() => {
    const working = data.filter((item) => !item.endDate).length
    const probation = data.filter((item) => item.contractType === 'PROBATION').length
    const departments = new Set(data.map((item) => item.department).filter(Boolean)).size
    return { working, probation, departments }
  }, [data])

  const handleSearch = (value: string) => {
    setSearch(value.trim())
    setPage(0)
  }

  const resetFilters = () => {
    setSearchInput('')
    setSearch('')
    setContractType(undefined)
    setPage(0)
  }

  const openCreate = () => {
    setEditing(null)
    setContractFile(null)
    setPhotoFile(null)
    form.resetFields()
    form.setFieldsValue({
      contractType: 'PROBATION',
      startDate: new Date().toISOString().slice(0, 10),
      createAccount: false,
      roleCodes: []
    })
    setIsModalOpen(true)
  }

  const openEdit = (record: Employee) => {
    setEditing(record)
    setContractFile(null)
    setPhotoFile(null)
    form.resetFields()
    form.setFieldsValue({
      fullName: record.fullName,
      dob: record.dob ?? undefined,
      gender: record.gender ?? undefined,
      idNumber: record.idNumber ?? undefined,
      address: record.address ?? undefined,
      phone: record.phone ?? undefined,
      email: record.email ?? undefined,
      department: record.department ?? undefined,
      position: record.position ?? undefined,
      startDate: record.startDate,
      endDate: record.endDate ?? undefined,
      contractType: record.contractType,
      baseSalary: record.baseSalary,
      insuranceNo: record.insuranceNo ?? undefined,
      insuranceJoinDate: record.insuranceJoinDate ?? undefined,
      personalTaxCode: record.personalTaxCode ?? undefined,
      bankAccount: record.bankAccount ?? undefined,
      dependentsCount: record.dependentsCount ?? 0,
      insuranceSalary: record.insuranceSalary ?? undefined,
      createAccount: false,
      roleCodes: []
    })
    setIsModalOpen(true)
  }

  const openLink = (record: Employee) => {
    setLinkTarget(record)
    linkForm.setFieldsValue({ roleCodes: inferRoleCodes(record) })
  }

  const closeLink = () => {
    setLinkTarget(null)
    linkForm.resetFields()
  }

  const handleLink = async () => {
    if (!linkTarget) return
    const values = await linkForm.validateFields().catch(() => null)
    if (!values) return

    setLinking(true)
    try {
      const response = await employeeService.linkUser(linkTarget.id, values.roleCodes)
      const result = response.data.data
      const username = result?.username ?? linkTarget.code
      message.success(
        result?.reused
          ? `Đã liên kết lại tài khoản ${username} cho ${linkTarget.fullName}. Mật khẩu mới đã được gửi tới ${linkTarget.email}`
          : `Đã tạo tài khoản ${username} cho ${linkTarget.fullName} và gửi thông tin đăng nhập tới ${linkTarget.email}`
      )
      closeLink()
      load()
    } catch (error) {
      message.error(getErrorMessage(error))
    } finally {
      setLinking(false)
    }
  }

  const handleUnlink = async (record: Employee) => {
    try {
      await employeeService.unlink(record.id)
      message.success(`Đã gỡ liên kết tài khoản của ${record.fullName}`)
      load()
    } catch (error) {
      message.error(getErrorMessage(error))
    }
  }

  const handleDelete = async (id: number) => {
    try {
      await employeeService.delete(id)
      message.success('Xóa nhân viên thành công')
      if (data.length === 1 && page > 0) setPage(page - 1)
      else load()
    } catch {
      message.error('Xóa nhân viên thất bại')
    }
  }

  const uploadAttachments = async (id: number) => {
    const failed: string[] = []
    if (contractFile) {
      try {
        await employeeService.replaceContract(id, contractFile)
      } catch {
        failed.push('hợp đồng')
      }
    }
    if (photoFile) {
      try {
        await employeeService.replacePhoto(id, photoFile)
      } catch {
        failed.push('ảnh')
      }
    }
    return failed
  }

  const handleSubmit = async () => {
    const values = await form.validateFields().catch(() => null)
    if (!values) return

    setSaving(true)
    try {
      const payload: CreateEmployeeRequest = {
        fullName: values.fullName?.trim(),
        dob: values.dob || null,
        gender: values.gender,
        idNumber: values.idNumber?.trim() || null,
        address: values.address?.trim() || undefined,
        phone: values.phone?.trim() || undefined,
        email: values.email?.trim() || undefined,
        department: values.department?.trim() || undefined,
        position: values.position?.trim() || undefined,
        startDate: values.startDate,
        contractType: values.contractType,
        baseSalary: values.baseSalary,
        insuranceNo: values.insuranceNo?.trim() || undefined,
        insuranceJoinDate: values.insuranceJoinDate || null,
        personalTaxCode: values.personalTaxCode?.trim() || null,
        bankAccount: values.bankAccount?.trim() || undefined,
        dependentsCount: values.dependentsCount ?? 0,
        insuranceSalary: values.insuranceSalary ?? null,
        createAccount: Boolean(values.createAccount),
        roleCodes: values.createAccount ? (values.roleCodes ?? []) : []
      }

      let employeeId: number
      if (editing) {
        const updatePayload: UpdateEmployeeRequest = {
          fullName: payload.fullName,
          dob: payload.dob,
          gender: payload.gender,
          idNumber: payload.idNumber,
          address: payload.address,
          phone: payload.phone,
          email: payload.email,
          department: payload.department,
          position: payload.position,
          startDate: payload.startDate,
          endDate: values.endDate || null,
          contractType: payload.contractType,
          baseSalary: payload.baseSalary,
          insuranceNo: payload.insuranceNo,
          insuranceJoinDate: payload.insuranceJoinDate,
          personalTaxCode: payload.personalTaxCode,
          bankAccount: payload.bankAccount,
          dependentsCount: payload.dependentsCount,
          insuranceSalary: payload.insuranceSalary
        }
        const response = await employeeService.update(editing.id, updatePayload)
        employeeId = response.data.data.id
      } else {
        const response = await employeeService.create(payload)
        employeeId = response.data.data.id
      }

      const failedUploads = await uploadAttachments(employeeId)
      setIsModalOpen(false)
      setContractFile(null)
      setPhotoFile(null)

      if (failedUploads.length > 0) {
        message.warning(
          `Đã lưu hồ sơ nhưng tải ${failedUploads.join(' và ')} thất bại. Mở lại nhân viên để thử tải lại.`
        )
      } else {
        message.success(editing ? 'Cập nhật nhân viên thành công' : 'Tạo nhân viên thành công')
      }
      load()
    } catch (error) {
      message.error(getErrorMessage(error))
    } finally {
      setSaving(false)
    }
  }

  const columns: ColumnsType<Employee> = [
    {
      title: 'Nhân viên',
      key: 'employee',
      render: (_, record) => (
        <Flex align='center' gap={10}>
          <Avatar src={record.photoUrl ?? undefined} className='!bg-blue-100 !font-semibold !text-blue-700'>
            {getInitials(record.fullName)}
          </Avatar>
          <div className='min-w-0'>
            <div className='truncate font-medium text-slate-800'>{record.fullName}</div>
            <div className='truncate text-xs text-slate-400'>{record.email ?? 'Chưa có email'}</div>
          </div>
        </Flex>
      )
    },
    { title: 'Mã NV', dataIndex: 'code', key: 'code', width: 100 },
    {
      title: 'Phòng ban / Chức vụ',
      key: 'department',
      render: (_, record) => (
        <div>
          <div className='text-slate-700'>{record.department ?? '—'}</div>
          <div className='text-xs text-slate-400'>{record.position ?? 'Chưa cập nhật'}</div>
        </div>
      )
    },
    {
      title: 'Loại HĐ',
      dataIndex: 'contractType',
      key: 'contractType',
      render: (value: ContractType) => (
        <Tag color={CONTRACT_TYPE_META[value].color}>{CONTRACT_TYPE_META[value].label}</Tag>
      )
    },
    {
      title: 'Hợp đồng',
      key: 'contract',
      width: 120,
      render: (_, record) =>
        record.urlContract ? (
          <a
            href={record.urlContract}
            target='_blank'
            rel='noreferrer'
            download
            className='inline-flex items-center gap-1 text-blue-600 hover:underline'
          >
            <FileTextOutlined /> Xem / tải
          </a>
        ) : (
          <span className='text-xs text-slate-400'>Chưa tải lên</span>
        )
    },
    {
      title: 'Tài khoản',
      key: 'account',
      width: 160,
      render: (_, record) =>
        record.userId ? (
          <div>
            <Tag color='green' className='!m-0'>
              Đã liên kết
            </Tag>
            <div className='mt-1 text-xs text-slate-400'>{record.accountUsername ?? record.code}</div>
          </div>
        ) : (
          <div>
            <Tag className='!m-0'>Chưa liên kết</Tag>
            <div>
              <Button
                type='link'
                size='small'
                className='!mt-1 !h-auto !p-0 !text-xs'
                onClick={() => (record.email ? openLink(record) : openEdit(record))}
              >
                {record.email ? 'Liên kết tài khoản' : 'Bổ sung email'}
              </Button>
            </div>
          </div>
        )
    },
    {
      title: 'Ngày bắt đầu',
      dataIndex: 'startDate',
      key: 'startDate',
      render: (value: string) => formatDate(value)
    },
    {
      title: 'Lương cơ bản',
      dataIndex: 'baseSalary',
      key: 'baseSalary',
      align: 'right',
      render: (value: number) => <span className='font-medium text-slate-700'>{formatCurrency(value)}</span>
    },
    {
      title: 'Thao tác',
      key: 'actions',
      width: 110,
      render: (_, record) => (
        <Space size={2}>
          <Button
            type='text'
            size='small'
            icon={<EditOutlined />}
            onClick={() => openEdit(record)}
            aria-label='Sửa'
            title='Sửa thông tin'
          />
          {record.userId && (
            <Popconfirm
              title='Gỡ liên kết tài khoản?'
              description='Tài khoản sẽ bị vô hiệu hóa, nhân viên không thể đăng nhập bằng tài khoản này.'
              okText='Gỡ liên kết'
              cancelText='Hủy'
              okButtonProps={{ danger: true }}
              onConfirm={() => handleUnlink(record)}
            >
              <Button
                type='text'
                size='small'
                danger
                icon={<DisconnectOutlined />}
                aria-label='Gỡ liên kết tài khoản'
                title='Gỡ liên kết tài khoản'
              />
            </Popconfirm>
          )}
          <Popconfirm
            title='Xóa nhân viên này?'
            description='Hồ sơ sẽ bị xóa mềm nếu đã có chấm công/lương.'
            okText='Xóa'
            cancelText='Hủy'
            okButtonProps={{ danger: true }}
            onConfirm={() => handleDelete(record.id)}
          >
            <Button type='text' size='small' danger icon={<DeleteOutlined />} aria-label='Xóa' title='Xóa nhân viên' />
          </Popconfirm>
        </Space>
      )
    }
  ]

  return (
    <div className='mx-auto flex max-w-7xl flex-col gap-5'>
      <Flex align='flex-start' justify='space-between' gap={16} wrap='wrap'>
        <div>
          <Flex align='center' gap={10}>
            <Flex align='center' justify='center' className='size-10 rounded-xl bg-blue-50 text-blue-600'>
              <TeamOutlined className='text-lg' />
            </Flex>
            <div>
              <Typography.Title level={3} className='!mb-0'>
                Nhân viên
              </Typography.Title>
              <Typography.Text type='secondary'>Quản lý hồ sơ nhân sự, hợp đồng và thông tin lương.</Typography.Text>
            </div>
          </Flex>
        </div>
        <Space wrap>
          <Input.Search
            allowClear
            placeholder='Tìm theo tên hoặc mã nhân viên'
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
            onSearch={handleSearch}
            style={{ width: 280 }}
          />
          <Button icon={<ReloadOutlined />} onClick={() => load()} aria-label='Tải lại' />
          <Button type='primary' icon={<PlusOutlined />} onClick={openCreate}>
            Thêm nhân viên
          </Button>
        </Space>
      </Flex>

      <div className='grid grid-cols-2 gap-3 lg:grid-cols-4'>
        <Card className='!rounded-2xl !border-slate-200/80 !shadow-sm' styles={{ body: { padding: 18 } }}>
          <div className='text-xs font-medium tracking-wide text-slate-500 uppercase'>Tổng nhân viên</div>
          <div className='mt-1 text-2xl font-semibold text-slate-800'>{loading ? '—' : total}</div>
          <div className='mt-1 text-xs text-slate-400'>Toàn bộ hồ sơ</div>
        </Card>
        <Card className='!rounded-2xl !border-slate-200/80 !shadow-sm' styles={{ body: { padding: 18 } }}>
          <div className='text-xs font-medium tracking-wide text-slate-500 uppercase'>Đang làm việc</div>
          <div className='mt-1 text-2xl font-semibold text-emerald-600'>{loading ? '—' : stats.working}</div>
          <div className='mt-1 text-xs text-slate-400'>Trong trang hiện tại</div>
        </Card>
        <Card className='!rounded-2xl !border-slate-200/80 !shadow-sm' styles={{ body: { padding: 18 } }}>
          <div className='text-xs font-medium tracking-wide text-slate-500 uppercase'>Thử việc</div>
          <div className='mt-1 text-2xl font-semibold text-amber-600'>{loading ? '—' : stats.probation}</div>
          <div className='mt-1 text-xs text-slate-400'>Trong trang hiện tại</div>
        </Card>
        <Card className='!rounded-2xl !border-slate-200/80 !shadow-sm' styles={{ body: { padding: 18 } }}>
          <div className='text-xs font-medium tracking-wide text-slate-500 uppercase'>Phòng ban</div>
          <div className='mt-1 text-2xl font-semibold text-blue-600'>{loading ? '—' : stats.departments}</div>
          <div className='mt-1 text-xs text-slate-400'>Trong trang hiện tại</div>
        </Card>
      </div>

      <Card className='!rounded-2xl !border-slate-200/80 !shadow-sm' styles={{ body: { padding: 0 } }}>
        <div className='flex flex-wrap items-center gap-3 border-b border-slate-100 px-4 py-3'>
          <Select
            allowClear
            placeholder='Loại hợp đồng'
            value={contractType}
            onChange={(value) => {
              setContractType(value)
              setPage(0)
            }}
            options={contractTypeOptions}
            style={{ width: 180 }}
          />
          {(search || contractType) && (
            <Button type='link' size='small' onClick={resetFilters}>
              Xóa bộ lọc
            </Button>
          )}
        </div>
        <Table
          rowKey='id'
          columns={columns}
          dataSource={data}
          loading={loading}
          scroll={{ x: 1050 }}
          locale={{ emptyText: <Empty description='Chưa có nhân viên nào' /> }}
          pagination={{
            current: page + 1,
            pageSize,
            total,
            showSizeChanger: true,
            showTotal: (count) => `${count} nhân viên`,
            onChange: (p, ps) => {
              setPage(p - 1)
              setPageSize(ps)
            }
          }}
        />
      </Card>

      <Modal
        title='Liên kết tài khoản hệ thống'
        open={Boolean(linkTarget)}
        onOk={handleLink}
        confirmLoading={linking}
        onCancel={closeLink}
        okText='Liên kết tài khoản'
        cancelText='Hủy'
        destroyOnClose
      >
        {linkTarget && (
          <div className='mt-4 space-y-4'>
            <Alert
              type='info'
              showIcon
              message={`Tên đăng nhập: ${linkTarget.code}`}
              description={`Mật khẩu tạm thời sẽ được gửi tới ${linkTarget.email}. Nếu email này từng có tài khoản đã gỡ liên kết, hệ thống dùng lại tài khoản cũ và cấp mật khẩu mới. Nhân viên nên đổi mật khẩu sau lần đăng nhập đầu tiên.`}
            />
            <div className='rounded-xl border border-slate-200 bg-slate-50 px-4 py-3'>
              <div className='text-sm font-semibold text-slate-800'>{linkTarget.fullName}</div>
              <div className='mt-1 text-xs text-slate-500'>
                {linkTarget.code} · {linkTarget.department ?? 'Chưa có phòng ban'}
              </div>
            </div>
            <Form form={linkForm} layout='vertical'>
              <Form.Item
                name='roleCodes'
                label='Vai trò tài khoản'
                rules={[{ required: true, message: 'Chọn ít nhất một vai trò' }]}
                extra='Vai trò quyết định các chức năng nhân viên được truy cập sau khi đăng nhập.'
              >
                <Select mode='multiple' placeholder='Chọn vai trò' options={linkRoleOptions} />
              </Form.Item>
            </Form>
          </div>
        )}
      </Modal>

      <Modal
        title={editing ? 'Cập nhật nhân viên' : 'Thêm nhân viên'}
        open={isModalOpen}
        onOk={handleSubmit}
        confirmLoading={saving}
        onCancel={() => setIsModalOpen(false)}
        okText={editing ? 'Lưu thay đổi' : 'Tạo nhân viên'}
        cancelText='Hủy'
        width={860}
        destroyOnClose
      >
        <Form form={form} layout='vertical' className='mt-4'>
          <div className='mb-2 text-sm font-semibold text-slate-800'>Thông tin cá nhân</div>
          <Row gutter={16}>
            <Col xs={24} md={12}>
              <Form.Item name='fullName' label='Họ tên' rules={[{ required: true, message: 'Nhập họ tên' }]}>
                <Input placeholder='Nguyễn Văn A' />
              </Form.Item>
            </Col>
            <Col xs={24} md={12}>
              <Form.Item name='dob' label='Ngày sinh'>
                <Input type='date' />
              </Form.Item>
            </Col>
            <Col xs={24} md={12}>
              <Form.Item name='gender' label='Giới tính'>
                <Select options={genderOptions} allowClear placeholder='Chọn giới tính' />
              </Form.Item>
            </Col>
            <Col xs={24} md={12}>
              <Form.Item
                name='idNumber'
                label='Số CMND/CCCD'
                rules={[{ pattern: /^(\d{9}|\d{12})$/, message: 'CMND/CCCD phải là 9 hoặc 12 số' }]}
              >
                <Input placeholder='012345678901' maxLength={12} />
              </Form.Item>
            </Col>
            <Col xs={24} md={12}>
              <Form.Item
                name='phone'
                label='Số điện thoại'
                rules={[{ pattern: /^0\d{9}$/, message: 'SĐT 10 số bắt đầu bằng 0' }]}
              >
                <Input placeholder='0912345678' />
              </Form.Item>
            </Col>
            <Col xs={24} md={12}>
              <Form.Item name='email' label='Email' rules={[{ type: 'email', message: 'Email không hợp lệ' }]}>
                <Input placeholder='nhanvien@congty.vn' />
              </Form.Item>
            </Col>
            <Col xs={24}>
              <Form.Item name='address' label='Địa chỉ'>
                <Input placeholder='Số nhà, đường, phường/xã, quận/huyện, tỉnh/thành phố' />
              </Form.Item>
            </Col>
          </Row>

          <div className='mt-2 mb-2 text-sm font-semibold text-slate-800'>Thông tin công việc</div>
          <Row gutter={16}>
            <Col xs={24} md={12}>
              <Form.Item name='department' label='Phòng ban'>
                <Input placeholder='Kế toán' />
              </Form.Item>
            </Col>
            <Col xs={24} md={12}>
              <Form.Item name='position' label='Chức vụ'>
                <Input placeholder='Kế toán viên' />
              </Form.Item>
            </Col>
            <Col xs={24} md={12}>
              <Form.Item
                name='startDate'
                label='Ngày bắt đầu'
                rules={[{ required: true, message: 'Chọn ngày bắt đầu' }]}
              >
                <Input type='date' />
              </Form.Item>
            </Col>
            {editing && (
              <Col xs={24} md={12}>
                <Form.Item
                  name='endDate'
                  label='Ngày nghỉ việc'
                  dependencies={['startDate']}
                  rules={[
                    ({ getFieldValue }) => ({
                      validator(_, value) {
                        const startDate = getFieldValue('startDate')
                        if (!value || !startDate || value >= startDate) return Promise.resolve()
                        return Promise.reject(new Error('Ngày nghỉ việc phải sau hoặc bằng ngày bắt đầu'))
                      }
                    })
                  ]}
                >
                  <Input type='date' />
                </Form.Item>
              </Col>
            )}
            <Col xs={24} md={12}>
              <Form.Item name='contractType' label='Loại hợp đồng' rules={[{ required: true }]}>
                <Select options={contractTypeOptions} />
              </Form.Item>
            </Col>
            <Col xs={24} md={12}>
              <Form.Item
                name='baseSalary'
                label='Lương cơ bản'
                rules={[{ required: true, message: 'Nhập lương cơ bản' }]}
              >
                <InputNumber min={0} step={100000} style={{ width: '100%' }} addonAfter='đ' />
              </Form.Item>
            </Col>
            <Col xs={24} md={12}>
              <Form.Item name='insuranceSalary' label='Lương đóng BHXH'>
                <InputNumber min={0} step={100000} style={{ width: '100%' }} addonAfter='đ' />
              </Form.Item>
            </Col>
            <Col xs={24} md={12}>
              <Form.Item name='dependentsCount' label='Số người phụ thuộc'>
                <InputNumber min={0} style={{ width: '100%' }} />
              </Form.Item>
            </Col>
          </Row>

          <div className='mt-2 mb-2 text-sm font-semibold text-slate-800'>Bảo hiểm và thuế</div>
          <Row gutter={16}>
            <Col xs={24} md={12}>
              <Form.Item name='insuranceNo' label='Số sổ BHXH'>
                <Input placeholder='Số sổ bảo hiểm xã hội' maxLength={30} />
              </Form.Item>
            </Col>
            <Col xs={24} md={12}>
              <Form.Item name='insuranceJoinDate' label='Ngày tham gia BHXH'>
                <Input type='date' />
              </Form.Item>
            </Col>
            <Col xs={24} md={12}>
              <Form.Item
                name='personalTaxCode'
                label='Mã số thuế cá nhân'
                rules={[{ pattern: /^\d{10}(\d{3})?$/, message: 'Mã số thuế phải là 10 hoặc 13 số' }]}
              >
                <Input placeholder='0123456789' maxLength={13} />
              </Form.Item>
            </Col>
            <Col xs={24} md={12}>
              <Form.Item name='bankAccount' label='Số tài khoản ngân hàng'>
                <Input placeholder='Số tài khoản nhận lương' maxLength={50} />
              </Form.Item>
            </Col>
          </Row>

          <div className='mt-2 mb-2 text-sm font-semibold text-slate-800'>Tài khoản đăng nhập</div>
          {editing ? (
            editing.userId ? (
              <Alert
                type='success'
                showIcon
                message={`Đã liên kết tài khoản: ${editing.accountUsername ?? editing.code}`}
                description='Tài khoản được quản lý tại màn hình Tài khoản, hoặc dùng nút gỡ liên kết trong danh sách nhân viên.'
              />
            ) : (
              <Alert
                type='info'
                showIcon
                message='Nhân viên chưa có tài khoản đăng nhập'
                description='Dùng nút “Liên kết tài khoản” trong danh sách nhân viên để cấp tài khoản và vai trò.'
              />
            )
          ) : (
            <Row gutter={16}>
              <Col xs={24} md={12}>
                <Form.Item
                  name='createAccount'
                  label='Tạo tài khoản đăng nhập'
                  valuePropName='checked'
                  extra='Hệ thống gửi tên đăng nhập và mật khẩu tạm thời tới email nhân viên.'
                >
                  <Switch />
                </Form.Item>
              </Col>
              {createAccount && (
                <Col xs={24} md={12}>
                  <Form.Item
                    name='roleCodes'
                    label='Vai trò tài khoản'
                    rules={[{ required: true, message: 'Chọn ít nhất một vai trò' }]}
                  >
                    <Select mode='multiple' placeholder='Chọn vai trò' options={linkRoleOptions} />
                  </Form.Item>
                </Col>
              )}
            </Row>
          )}

          <div className='mt-2 rounded-xl border border-slate-200 bg-slate-50/60 p-4'>
            <div className='text-sm font-semibold text-slate-800'>Tài liệu đính kèm</div>
            <div className='mt-3 grid gap-4 md:grid-cols-2'>
              <div>
                <div className='mb-1 text-xs font-medium text-slate-600'>Hợp đồng lao động</div>
                <Space wrap>
                  <Upload
                    accept='.pdf,.jpg,.jpeg,.png,.webp'
                    showUploadList={false}
                    beforeUpload={(file) => {
                      if (!validateEmployeeFile(file, false)) return Upload.LIST_IGNORE
                      setContractFile(file)
                      return false
                    }}
                  >
                    <Button icon={<UploadOutlined />}>
                      {editing?.urlContract ? 'Thay hợp đồng' : 'Chọn hợp đồng'}
                    </Button>
                  </Upload>
                  {editing?.urlContract && !contractFile && (
                    <a
                      href={editing.urlContract}
                      target='_blank'
                      rel='noreferrer'
                      download
                      className='text-sm text-blue-600 hover:underline'
                    >
                      Xem / tải hiện tại
                    </a>
                  )}
                </Space>
                {contractFile ? (
                  <div className='mt-2 flex items-center gap-2 text-xs text-slate-600'>
                    <FileTextOutlined />
                    <span className='truncate'>{contractFile.name}</span>
                    <Button type='link' size='small' className='!h-auto !p-0' onClick={() => setContractFile(null)}>
                      Bỏ chọn
                    </Button>
                  </div>
                ) : (
                  <div className='mt-1 text-[11px] text-slate-400'>PDF/JPG/PNG/WEBP, tối đa 5MB.</div>
                )}
              </div>

              <div>
                <div className='mb-1 text-xs font-medium text-slate-600'>Ảnh chân dung</div>
                <Space wrap>
                  <Upload
                    accept='image/jpeg,image/png,image/webp'
                    showUploadList={false}
                    beforeUpload={(file) => {
                      if (!validateEmployeeFile(file, true)) return Upload.LIST_IGNORE
                      setPhotoFile(file)
                      return false
                    }}
                  >
                    <Button icon={<PictureOutlined />}>{editing?.photoUrl ? 'Thay ảnh' : 'Chọn ảnh'}</Button>
                  </Upload>
                  {editing?.photoUrl && !photoFile && <Avatar src={editing.photoUrl} size={40} />}
                </Space>
                {photoFile ? (
                  <div className='mt-2 flex items-center gap-2 text-xs text-slate-600'>
                    <PictureOutlined />
                    <span className='truncate'>{photoFile.name}</span>
                    <Button type='link' size='small' className='!h-auto !p-0' onClick={() => setPhotoFile(null)}>
                      Bỏ chọn
                    </Button>
                  </div>
                ) : (
                  <div className='mt-1 text-[11px] text-slate-400'>JPG/PNG/WEBP, tối đa 5MB.</div>
                )}
              </div>
            </div>
          </div>
        </Form>
      </Modal>
    </div>
  )
}

export default EmployeesPage
