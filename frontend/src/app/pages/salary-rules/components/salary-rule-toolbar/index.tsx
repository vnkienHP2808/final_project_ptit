import { Button, FilterBar, SearchInput, Switch } from '@/shared/design-system'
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
  <div>
    <FilterBar
      actions={
        <Button variant='primary' icon='plus' onClick={onCreate}>
          Thêm quy tắc
        </Button>
      }
    >
      <SearchInput
        value={searchText}
        onChange={onSearchChange}
        placeholder='Tìm theo tên, mã hoặc mô tả...'
        aria-label='Tìm quy tắc'
        className='w-full max-w-[320px]'
      />
      <div className='flex min-h-9 items-center self-center'>
        <Switch
          label='Chỉ đang hiệu lực'
          checked={onlyActive}
          onChange={(event) => onOnlyActiveChange(event.target.checked)}
        />
      </div>
    </FilterBar>
    <div className='border-border-subtle border-b px-[18px] py-3'>
      <SalaryRuleTypeFilter value={selectedType} total={total} counts={counts} onChange={onTypeChange} />
    </div>
  </div>
)

export default SalaryRuleToolbar
