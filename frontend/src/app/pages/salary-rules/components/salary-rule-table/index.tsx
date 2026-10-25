import { Button, Card, Empty, Flex, Table, Tag, Typography } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import { DeleteOutlined, EditOutlined, PlusOutlined, UnorderedListOutlined } from '@ant-design/icons'
import type { ReactNode } from 'react'
import type { SalaryRule } from '@/shared/types/salary-rule.type'
import { SALARY_RULE_TYPE_META } from '../../salary-rule.constant'
import { formatRuleDate, formatRuleValue, getSalaryRuleStatus, SALARY_RULE_STATUS_META } from '../../salary-rule.util'

interface SalaryRuleTableProps {
  data: SalaryRule[]
  isLoading: boolean
  page: number
  pageSize: number
  total: number
  toolbar?: ReactNode
  onPageChange: (page: number) => void
  onCreate: () => void
  onEdit: (rule: SalaryRule) => void
  onDelete: (rule: SalaryRule) => void
}

const SalaryRuleTable = ({
  data,
  isLoading,
  page,
  pageSize,
  total,
  toolbar,
  onPageChange,
  onCreate,
  onEdit,
  onDelete
}: SalaryRuleTableProps) => {
  const columns: ColumnsType<SalaryRule> = [
    {
      title: 'Quy tắc',
      key: 'rule',
      render: (_, rule) => (
        <div className='min-w-0'>
          <Typography.Text strong className='text-slate-800'>
            {rule.label}
          </Typography.Text>
          {rule.description && (
            <div className='mt-1 line-clamp-2 max-w-[360px] text-xs text-slate-500'>{rule.description}</div>
          )}
        </div>
      )
    },
    {
      title: 'Nhóm',
      dataIndex: 'ruleType',
      key: 'ruleType',
      width: 170,
      render: (type: SalaryRule['ruleType']) => {
        const meta = SALARY_RULE_TYPE_META[type]
        return <Tag color={meta.color}>{meta.label}</Tag>
      }
    },
    {
      title: 'Giá trị',
      key: 'value',
      width: 160,
      align: 'right',
      render: (_, rule) => (
        <span className='text-base font-semibold whitespace-nowrap text-slate-800'>
          {formatRuleValue(rule.ruleValue, rule.unit)}
        </span>
      )
    },
    {
      title: 'Hiệu lực',
      key: 'effective',
      width: 220,
      render: (_, rule) => (
        <Flex vertical gap={2} className='text-sm'>
          <span className='text-slate-700'>
            Từ <span className='font-medium'>{formatRuleDate(rule.effectiveFrom)}</span>
          </span>
          <span className='text-xs text-slate-500'>
            {rule.effectiveTo ? (
              <>
                đến <span className='font-medium text-slate-600'>{formatRuleDate(rule.effectiveTo)}</span>
              </>
            ) : (
              'Không giới hạn'
            )}
          </span>
        </Flex>
      )
    },
    {
      title: 'Trạng thái',
      key: 'status',
      width: 150,
      render: (_, rule) => {
        const status = getSalaryRuleStatus(rule)
        return <Tag color={SALARY_RULE_STATUS_META[status].color}>{SALARY_RULE_STATUS_META[status].label}</Tag>
      }
    },
    {
      title: 'Thao tác',
      key: 'actions',
      width: 110,
      align: 'right',
      render: (_, rule) => (
        <Flex justify='flex-end' gap={2}>
          <Button
            type='text'
            icon={<EditOutlined />}
            onClick={() => onEdit(rule)}
            aria-label={`Sửa quy tắc ${rule.label}`}
          />
          <Button
            type='text'
            danger
            icon={<DeleteOutlined />}
            onClick={() => onDelete(rule)}
            aria-label={`Xóa quy tắc ${rule.label}`}
          />
        </Flex>
      )
    }
  ]

  return (
    <Card
      className='!rounded-2xl !border-slate-200/80 !shadow-sm'
      title={
        <Flex align='center' gap={8}>
          <UnorderedListOutlined className='text-blue-600' />
          <span>Danh mục quy tắc</span>
          <Tag className='!mr-0' color='blue'>
            {total}
          </Tag>
        </Flex>
      }
    >
      {toolbar && <div className='mb-4'>{toolbar}</div>}

      <Table<SalaryRule>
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
                  <span className='text-slate-500'>Không có quy tắc nào phù hợp</span>
                  <Button type='primary' ghost icon={<PlusOutlined />} onClick={onCreate}>
                    Thêm quy tắc mới
                  </Button>
                </Flex>
              }
            />
          )
        }}
        pagination={{
          current: page,
          pageSize,
          total,
          showSizeChanger: false,
          showTotal: (count, range) => `${range[0]}–${range[1]} trong ${count} quy tắc`,
          onChange: onPageChange,
          className: '!mt-4 !mb-0'
        }}
      />
    </Card>
  )
}

export default SalaryRuleTable
