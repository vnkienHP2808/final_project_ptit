import { Button, Flex, Input, Switch } from 'antd'
import { PlusOutlined, SearchOutlined } from '@ant-design/icons'
import type { SalaryRuleType } from '@/shared/types/salary-rule.type'
import SalaryRuleTypeFilter from '../salary-rule-type-filter'

interface SalaryRuleToolbarProps {
  searchText: string
  onSearchChange: (value: string) => void
  onlyActive: boolean
  onOnlyActiveChange: (value: boolean) => void
  selectedType: SalaryRuleType | null
  onTypeChange: (value: SalaryRuleType | null) => void
  total: number
  counts: Record<SalaryRuleType, number>
  onCreate: () => void
}

const SalaryRuleToolbar = ({
  searchText,
  onSearchChange,
  onlyActive,
  onOnlyActiveChange,
  selectedType,
  onTypeChange,
  total,
  counts,
  onCreate
}: SalaryRuleToolbarProps) => (
  <Flex vertical gap={12}>
    <Flex justify='space-between' align='center' gap={12} wrap>
      <Flex align='center' gap={8} wrap className='min-w-0 flex-1'>
        <Input
          value={searchText}
          onChange={(event) => onSearchChange(event.target.value)}
          prefix={<SearchOutlined className='text-slate-400' />}
          placeholder='Tìm theo tên, mã hoặc mô tả...'
          allowClear
          className='max-w-[320px]'
        />
        <Flex
          align='center'
          gap={8}
          className='h-8 rounded-full border border-slate-200 bg-white px-3 text-sm text-slate-600'
        >
          <Switch size='small' checked={onlyActive} onChange={onOnlyActiveChange} />
          <span className='whitespace-nowrap'>Chỉ đang hiệu lực</span>
        </Flex>
      </Flex>

      <Button type='primary' icon={<PlusOutlined />} onClick={onCreate}>
        Thêm quy tắc
      </Button>
    </Flex>

    <SalaryRuleTypeFilter value={selectedType} total={total} counts={counts} onChange={onTypeChange} />
  </Flex>
)

export default SalaryRuleToolbar
