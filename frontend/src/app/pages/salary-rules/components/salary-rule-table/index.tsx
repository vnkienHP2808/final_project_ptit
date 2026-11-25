import type { ReactNode } from 'react'
import {
  Badge,
  Button,
  Card,
  DataTable,
  IconButton,
  Pagination,
  StateView,
  Tag,
  type DataColumn
} from '@/shared/design-system'
import type { SalaryRule } from '@/shared/types/salary-rule.type'
import { SALARY_RULE_TYPE_META } from '../../salary-rule.constant'
import { formatRuleDate, formatRuleValue, getSalaryRuleStatus, SALARY_RULE_STATUS_META } from '../../salary-rule.util'

interface SalaryRuleTableProps {
  data: SalaryRule[]
  isLoading: boolean
  /** Trang hiện tại của hook, đếm từ 1 */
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
  const columns: DataColumn<SalaryRule>[] = [
    {
      key: 'rule',
      title: 'Quy tắc',
      width: 360,
      render: (rule) => (
        <div className='min-w-0'>
          <div className='sb-table__primary'>{rule.label}</div>
          {rule.description && <div className='sb-table__secondary line-clamp-2 max-w-[360px]'>{rule.description}</div>}
        </div>
      )
    },
    {
      key: 'ruleType',
      title: 'Nhóm',
      width: 150,
      render: (rule) => {
        const meta = SALARY_RULE_TYPE_META[rule.ruleType]
        return <Tag tone={meta.tone}>{meta.label}</Tag>
      }
    },
    {
      key: 'value',
      title: 'Giá trị',
      width: 160,
      align: 'num',
      render: (rule) => (
        <span className='text-text-strong font-semibold whitespace-nowrap'>
          {formatRuleValue(rule.ruleValue, rule.unit)}
        </span>
      )
    },
    {
      key: 'effective',
      title: 'Hiệu lực',
      width: 170,
      render: (rule) => (
        <div className='flex flex-col gap-0.5 text-sm'>
          <span className='text-text-body'>
            Từ <span className='sb-num font-medium'>{formatRuleDate(rule.effectiveFrom)}</span>
          </span>
          <span className='text-text-muted text-xs'>
            {rule.effectiveTo ? (
              <>
                đến <span className='sb-num font-medium'>{formatRuleDate(rule.effectiveTo)}</span>
              </>
            ) : (
              'Không giới hạn'
            )}
          </span>
        </div>
      )
    },
    {
      key: 'status',
      title: 'Trạng thái',
      width: 140,
      render: (rule) => {
        const status = SALARY_RULE_STATUS_META[getSalaryRuleStatus(rule)]
        return <Badge tone={status.tone}>{status.label}</Badge>
      }
    },
    {
      key: 'actions',
      title: 'Thao tác',
      width: 110,
      align: 'right',
      render: (rule) => (
        <div className='flex justify-end gap-0.5'>
          <IconButton icon='edit' label={`Sửa quy tắc ${rule.label}`} size='sm' onClick={() => onEdit(rule)} />
          <IconButton
            icon='delete'
            label={`Xóa quy tắc ${rule.label}`}
            size='sm'
            variant='danger-ghost'
            onClick={() => onDelete(rule)}
          />
        </div>
      )
    }
  ]

  return (
    <Card
      flush
      icon='unordered-list'
      title={
        <>
          Danh mục quy tắc
          <Tag tone='info'>{total.toLocaleString('vi-VN')}</Tag>
        </>
      }
    >
      {toolbar}

      <DataTable<SalaryRule>
        layout='fit'
        rowKey='id'
        columns={columns}
        rows={data}
        loading={isLoading}
        empty={
          <StateView
            kind='no-results'
            compact
            title='Không có quy tắc nào phù hợp'
            actions={
              <Button variant='secondary' icon='plus' onClick={onCreate}>
                Thêm quy tắc mới
              </Button>
            }
          />
        }
      />

      {!isLoading && total > 0 && (
        <div className='border-border-subtle border-t px-[18px] py-3'>
          <Pagination page={page} pageSize={pageSize} total={total} unit='quy tắc' onChange={onPageChange} />
        </div>
      )}
    </Card>
  )
}

export default SalaryRuleTable
