import { Button, Card, Empty, Flex, Table, Tag, Tooltip, Typography } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import {
  AuditOutlined,
  CheckCircleOutlined,
  CloseCircleOutlined,
  DeleteOutlined,
  EyeOutlined,
  PlusOutlined,
  SendOutlined
} from '@ant-design/icons'
import type { StocktakeSummary } from '@/shared/types/stocktake.type'
import { formatStocktakeDate, isEditableStatus, STOCKTAKE_STATUS_META } from '../../stocktake.util'

interface StocktakeTableProps {
  data: StocktakeSummary[]
  isLoading: boolean
  page: number
  pageSize: number
  total: number
  onPageChange: (page: number, size: number) => void
  onCreate: () => void
  onDetail: (stocktake: StocktakeSummary) => void
  onSubmit: (id: number) => void
  onApprove: (id: number) => void
  onReject: (stocktake: StocktakeSummary) => void
  onDelete: (stocktake: StocktakeSummary) => void
}

const StocktakeTable = ({
  data,
  isLoading,
  page,
  pageSize,
  total,
  onPageChange,
  onCreate,
  onDetail,
  onSubmit,
  onApprove,
  onReject,
  onDelete
}: StocktakeTableProps) => {
  const columns: ColumnsType<StocktakeSummary> = [
    {
      title: 'Mã phiếu',
      key: 'code',
      width: 180,
      render: (_, stocktake) => (
        <div>
          <Typography.Text strong className='text-slate-800'>
            {stocktake.code}
          </Typography.Text>
          <div className='mt-1'>
            <Tag color={STOCKTAKE_STATUS_META[stocktake.status].color} className='!mr-0'>
              {STOCKTAKE_STATUS_META[stocktake.status].label}
            </Tag>
          </div>
        </div>
      )
    },
    {
      title: 'Kho',
      dataIndex: 'warehouseName',
      key: 'warehouseName',
      width: 170,
      render: (value: string) => <span className='text-sm text-slate-600'>{value}</span>
    },
    {
      title: 'Ngày kiểm kê',
      dataIndex: 'stocktakeDate',
      key: 'stocktakeDate',
      width: 130,
      render: (value: string) => <span className='text-sm text-slate-600'>{formatStocktakeDate(value)}</span>
    },
    {
      title: 'Ghi chú',
      key: 'note',
      render: (_, stocktake) => (
        <div className='max-w-[320px]'>
          <div className='line-clamp-2 text-sm text-slate-600'>{stocktake.note || 'Không có ghi chú'}</div>
          {stocktake.status === 'REJECTED' && stocktake.rejectReason && (
            <div className='mt-1 line-clamp-2 text-xs text-rose-500'>Lý do: {stocktake.rejectReason}</div>
          )}
        </div>
      )
    },
    {
      title: 'Người lập',
      key: 'createdByName',
      width: 160,
      render: (_, stocktake) => (
        <div className='text-sm text-slate-600'>
          <div>{stocktake.createdByName || '—'}</div>
          {stocktake.approvedByName && <div className='text-xs text-slate-400'>Duyệt: {stocktake.approvedByName}</div>}
        </div>
      )
    },
    {
      title: 'Thao tác',
      key: 'actions',
      width: 150,
      align: 'right',
      render: (_, stocktake) => (
        <Flex justify='flex-end' gap={2}>
          <Tooltip title='Xem chi tiết / nhập số đếm'>
            <Button
              type='text'
              icon={<EyeOutlined />}
              onClick={() => onDetail(stocktake)}
              aria-label='Xem chi tiết phiếu kiểm kê'
            />
          </Tooltip>
          {isEditableStatus(stocktake.status) && (
            <Tooltip title='Gửi duyệt'>
              <Button
                type='text'
                icon={<SendOutlined className='text-sky-600' />}
                onClick={() => onSubmit(stocktake.id)}
                aria-label='Gửi duyệt phiếu kiểm kê'
              />
            </Tooltip>
          )}
          {stocktake.status === 'DRAFT' && (
            <Tooltip title='Xóa phiếu nháp'>
              <Button
                type='text'
                danger
                icon={<DeleteOutlined />}
                onClick={() => onDelete(stocktake)}
                aria-label='Xóa phiếu kiểm kê nháp'
              />
            </Tooltip>
          )}
          {stocktake.status === 'PENDING_APPROVAL' && (
            <>
              <Tooltip title='Duyệt phiếu'>
                <Button
                  type='text'
                  icon={<CheckCircleOutlined className='text-emerald-600' />}
                  onClick={() => onApprove(stocktake.id)}
                  aria-label='Duyệt phiếu kiểm kê'
                />
              </Tooltip>
              <Tooltip title='Từ chối phiếu'>
                <Button
                  type='text'
                  danger
                  icon={<CloseCircleOutlined />}
                  onClick={() => onReject(stocktake)}
                  aria-label='Từ chối phiếu kiểm kê'
                />
              </Tooltip>
            </>
          )}
        </Flex>
      )
    }
  ]

  return (
    <Card
      className='!rounded-2xl !border-slate-200/80 !shadow-sm'
      title={
        <Flex align='center' gap={8}>
          <AuditOutlined className='text-emerald-500' />
          <span>Danh sách phiếu kiểm kê</span>
          <Tag className='!mr-0' color='green'>
            {total}
          </Tag>
        </Flex>
      }
    >
      <Table<StocktakeSummary>
        rowKey='id'
        columns={columns}
        dataSource={data}
        loading={isLoading}
        scroll={{ x: 980 }}
        locale={{
          emptyText: (
            <Empty
              image={Empty.PRESENTED_IMAGE_SIMPLE}
              description={
                <Flex vertical gap={8} align='center'>
                  <span className='text-slate-500'>Chưa có phiếu kiểm kê nào</span>
                  <Button type='primary' ghost icon={<PlusOutlined />} onClick={onCreate}>
                    Tạo phiếu kiểm kê đầu tiên
                  </Button>
                </Flex>
              }
            />
          )
        }}
        pagination={{
          current: page + 1,
          pageSize,
          total,
          showSizeChanger: true,
          pageSizeOptions: [10, 20, 50],
          showTotal: (count, range) => `${range[0]}-${range[1]} trong ${count} phiếu`,
          onChange: onPageChange,
          className: '!mb-0 !mt-4'
        }}
      />
    </Card>
  )
}

export default StocktakeTable
