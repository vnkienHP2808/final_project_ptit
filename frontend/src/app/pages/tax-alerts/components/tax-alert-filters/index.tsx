import { Field, FilterBar, Select, type FilterChip } from '@/shared/design-system'
import type { TaxAlertSeverity, TaxAlertStatus } from '@/shared/types/tax-alert.type'
import type { TaxAlertFilters as Filters } from '../../hooks/use-tax-alert-list'
import { DEFAULT_STATUS, SEVERITY_META, SEVERITY_OPTIONS, STATUS_META, STATUS_OPTIONS } from '../../tax-alert.constant'

interface TaxAlertFiltersProps {
  filters: Filters
  hasFilters: boolean
  onStatusChange: (value: TaxAlertStatus) => void
  onSeverityChange: (value?: TaxAlertSeverity) => void
  onReset: () => void
}

const TaxAlertFilters = ({ filters, hasFilters, onStatusChange, onSeverityChange, onReset }: TaxAlertFiltersProps) => {
  const chips: FilterChip[] = []
  if (filters.status !== DEFAULT_STATUS)
    chips.push({
      key: 'status',
      label: `Trạng thái: ${STATUS_META[filters.status].label}`,
      onRemove: () => onStatusChange(DEFAULT_STATUS)
    })
  if (filters.severity)
    chips.push({
      key: 'severity',
      label: `Mức độ: ${SEVERITY_META[filters.severity].label}`,
      onRemove: () => onSeverityChange()
    })

  return (
    <FilterBar chips={chips} onReset={hasFilters ? onReset : undefined}>
      {/* AI luôn lọc theo một trạng thái (mặc định chờ xử lý) nên ô này không có "Tất cả" */}
      <Field label='Trạng thái' htmlFor='tax-alert-status' className='w-[190px]'>
        <Select
          id='tax-alert-status'
          value={filters.status}
          onChange={(e) => onStatusChange(e.target.value as TaxAlertStatus)}
          options={STATUS_OPTIONS}
        />
      </Field>
      <Field label='Mức độ' htmlFor='tax-alert-severity' className='w-[170px]'>
        <Select
          id='tax-alert-severity'
          value={filters.severity ?? ''}
          onChange={(e) => onSeverityChange((e.target.value || undefined) as TaxAlertSeverity | undefined)}
          placeholder='Tất cả mức độ'
          options={SEVERITY_OPTIONS}
        />
      </Field>
    </FilterBar>
  )
}

export default TaxAlertFilters
