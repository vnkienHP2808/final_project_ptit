import { useState, type Key } from 'react'
import { Button, Card, Empty, Flex, Table, Tag, Tooltip, Typography } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import { CalculatorOutlined, EditOutlined, EyeOutlined } from '@ant-design/icons'
import type { PayrollRow } from '@/shared/types/payroll.type'
import { formatCurrency, formatNumber } from '@/shared/utils/number.util'
import PayrollDetail from '../payroll-detail'
import { PAYROLL_STATUS_META, getPayrollDeductions, isRowEditable } from '../../payroll.util'

interface PayrollTableProps {
  data: PayrollRow[]
  isLoading: boolean
  onEdit: (row: PayrollRow) => void
}

const PayrollTable = ({ data, isLoading, onEdit }: PayrollTableProps) => {
  const [expandedRowKeys, setExpandedRowKeys] = useState<Key[]>([])

  const toggleDetail = (row: PayrollRow) => {
    setExpandedRowKeys((keys) => (keys.includes(row.id) ? keys.filter((key) => key !== row.id) : [...keys, row.id]))
  }

  const columns: ColumnsType<PayrollRow> = [
    {
      title: 'Nhân viên',
      key: 'employee',
      width: 220,
      fixed: 'left',
      render: (_, row) => (
        <div className='min-w-0'>
          <Typography.Text strong className='block truncate text-slate-800'>
            {row.fullName}
          </Typography.Text>
          <div className='mt-0.5 text-xs text-slate-400'>{row.employeeCode}</div>
        </div>
      )
    },
    {
      title: 'Lương cơ bản',
      dataIndex: 'baseSalary',
      key: 'baseSalary',
      width: 130,
      align: 'right',
      render: (value: number) => <span className='text-slate-600'>{formatCurrency(Number(value))}</span>
    },
    {
      title: 'Công',
      key: 'workDays',
      width: 100,
      align: 'center',
      render: (_, row) => (
        <span className='text-slate-600'>
          {formatNumber(Number(row.workDays))}/{row.standardDays}
        </span>
      )
    },
    {
      title: 'Lương theo công',
      dataIndex: 'attendanceSalary',
      key: 'attendanceSalary',
      width: 140,
      align: 'right',
      render: (value: number) => <span className='text-slate-600'>{formatCurrency(Number(value))}</span>
    },
    {
      title: 'Làm thêm',
      key: 'ot',
      width: 150,
      align: 'right',
      render: (_, row) => (
        <div>
          <div className='text-slate-700'>{formatCurrency(Number(row.otAmount))}</div>
          <div className='text-xs text-slate-400'>{formatNumber(Number(row.otHours))} giờ</div>
        </div>
      )
    },
    {
      title: 'Phụ cấp',
      dataIndex: 'allowance',
      key: 'allowance',
      width: 120,
      align: 'right',
      render: (value: number) => <span className='text-slate-600'>{formatCurrency(Number(value))}</span>
    },
    {
      title: 'Thưởng',
      dataIndex: 'bonus',
      key: 'bonus',
      width: 120,
      align: 'right',
      render: (value: number) => <span className='text-slate-600'>{formatCurrency(Number(value))}</span>
    },
    {
      title: 'Tổng thu nhập',
      dataIndex: 'totalIncome',
      key: 'totalIncome',
      width: 140,
      align: 'right',
      render: (value: number) => <span className='font-medium text-slate-700'>{formatCurrency(Number(value))}</span>
    },
    {
      title: <span className='text-rose-700'>Khấu trừ</span>,
      key: 'deductions',
      children: [
        {
          title: 'Bảo hiểm',
          dataIndex: 'insuranceDeduction',
          key: 'insuranceDeduction',
          width: 130,
          align: 'right',
          render: (value: number) => <span className='text-rose-600'>−{formatCurrency(Number(value))}</span>
        },
        {
          title: 'Thuế TNCN',
          dataIndex: 'pitAmount',
          key: 'pitAmount',
          width: 130,
          align: 'right',
          render: (value: number) => <span className='text-rose-600'>−{formatCurrency(Number(value))}</span>
        },
        {
          title: 'Khác',
          dataIndex: 'otherDeduction',
          key: 'otherDeduction',
          width: 120,
          align: 'right',
          render: (value: number) => <span className='text-rose-600'>−{formatCurrency(Number(value))}</span>
        },
        {
          title: 'Tổng khấu trừ',
          key: 'totalDeduction',
          width: 150,
          align: 'right',
          render: (_, row) => (
            <span className='font-semibold text-rose-700'>−{formatCurrency(getPayrollDeductions(row).total)}</span>
          )
        }
      ]
    },
    {
      title: 'Thực nhận',
      dataIndex: 'netSalary',
      key: 'netSalary',
      width: 150,
      align: 'right',
      render: (value: number) => <span className='font-semibold text-emerald-600'>{formatCurrency(Number(value))}</span>
    },
    {
      title: 'Trạng thái',
      key: 'status',
      width: 120,
      render: (_, row) => (
        <Tag color={PAYROLL_STATUS_META[row.status].color}>{PAYROLL_STATUS_META[row.status].label}</Tag>
      )
    },
    {
      title: 'Thao tác',
      key: 'actions',
      width: 110,
      align: 'right',
      fixed: 'right',
      render: (_, row) => {
        const isExpanded = expandedRowKeys.includes(row.id)
        return (
          <Flex justify='flex-end' gap={2}>
            <Tooltip title={isExpanded ? 'Thu gọn chi tiết' : 'Xem chi tiết thu nhập và khấu trừ'}>
              <Button
                type='text'
                icon={<EyeOutlined />}
                onClick={() => toggleDetail(row)}
                aria-label='Xem chi tiết thu nhập và khấu trừ'
              />
            </Tooltip>
            <Tooltip
              title={isRowEditable(row) ? 'Sửa phụ cấp, thưởng, khấu trừ' : 'Bảng lương đã khóa, không sửa được'}
            >
              <Button
                type='text'
                icon={<EditOutlined />}
                disabled={!isRowEditable(row)}
                onClick={() => onEdit(row)}
                aria-label='Sửa dòng lương'
              />
            </Tooltip>
          </Flex>
        )
      }
    }
  ]

  return (
    <Card
      className='!rounded-2xl !border-slate-200/80 !shadow-sm'
      title={
        <Flex align='center' gap={8}>
          <CalculatorOutlined className='text-violet-500' />
          <span>Chi tiết bảng lương</span>
          <Tag color='blue' className='!mr-0'>
            {data.length}
          </Tag>
        </Flex>
      }
      extra={<span className='hidden text-xs text-slate-400 sm:inline'>Thực nhận = Tổng thu nhập − Tổng khấu trừ</span>}
      styles={{ body: { padding: 0 } }}
    >
      <Table<PayrollRow>
        rowKey='id'
        columns={columns}
        dataSource={data}
        loading={isLoading}
        scroll={{ x: 2050 }}
        locale={{
          emptyText: (
            <Empty
              image={Empty.PRESENTED_IMAGE_SIMPLE}
              description={
                <div className='flex flex-col gap-1'>
                  <span className='text-slate-500'>Chưa có bảng lương cho tháng này</span>
                  <span className='text-xs text-slate-400'>
                    Bấm “Tính lương” để tổng hợp công, làm thêm, bảo hiểm và thuế từ dữ liệu chấm công.
                  </span>
                </div>
              }
            />
          )
        }}
        expandable={{
          expandedRowKeys,
          onExpandedRowsChange: (keys) => setExpandedRowKeys([...keys]),
          expandedRowRender: (row) => (
            <div className='py-1'>
              <PayrollDetail row={row} />
            </div>
          ),
          columnWidth: 48
        }}
        pagination={{
          defaultPageSize: 10,
          showSizeChanger: true,
          pageSizeOptions: [10, 20, 50],
          showTotal: (count, range) => `${range[0]}-${range[1]} trong ${count} nhân viên`,
          className: '!mb-0 !mt-4 !px-4'
        }}
      />
    </Card>
  )
}

export default PayrollTable
