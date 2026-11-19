import { Field, FilterBar, SearchInput, Select, type FilterChip } from '@/shared/design-system'
import type { LegalStatusFilter } from '@/shared/types/legal.type'
import type { LegalFilters as Filters } from '../../hooks/use-legal-list'
import { DOCUMENT_TYPE_OPTIONS, STATUS_FILTER_OPTIONS, TAX_TYPE_OPTIONS } from '../../legal.constant'
import { documentTypeLabel, taxTypeLabel } from '../../legal.util'

interface LegalFiltersProps {
  searchInput: string
  filters: Filters
  hasFilters: boolean
  onSearchChange: (value: string) => void
  onStatusChange: (value?: LegalStatusFilter) => void
  onTaxTypeChange: (value?: string) => void
  onDocumentTypeChange: (value?: string) => void
  onReset: () => void
}

const statusLabel = (value: LegalStatusFilter) => STATUS_FILTER_OPTIONS.find((o) => o.value === value)?.label ?? value

const LegalFilters = ({
  searchInput,
  filters,
  hasFilters,
  onSearchChange,
  onStatusChange,
  onTaxTypeChange,
  onDocumentTypeChange,
  onReset
}: LegalFiltersProps) => {
  const chips: FilterChip[] = []
  if (filters.q.trim())
    chips.push({ key: 'q', label: `Từ khóa: ${filters.q.trim()}`, onRemove: () => onSearchChange('') })
  if (filters.status)
    chips.push({ key: 'status', label: `Trạng thái: ${statusLabel(filters.status)}`, onRemove: () => onStatusChange() })
  if (filters.taxType)
    chips.push({ key: 'tax', label: `Loại thuế: ${taxTypeLabel(filters.taxType)}`, onRemove: () => onTaxTypeChange() })
  if (filters.documentType)
    chips.push({
      key: 'type',
      label: `Loại văn bản: ${documentTypeLabel(filters.documentType)}`,
      onRemove: () => onDocumentTypeChange()
    })

  return (
    <FilterBar chips={chips} onReset={hasFilters ? onReset : undefined}>
      <Field label='Tìm kiếm' htmlFor='legal-search' className='min-w-[240px] flex-1 basis-[280px] sm:max-w-[360px]'>
        <SearchInput
          id='legal-search'
          value={searchInput}
          onChange={onSearchChange}
          placeholder='Số hiệu hoặc tên văn bản, vd. 181/2025...'
        />
      </Field>
      <Field label='Trạng thái' htmlFor='legal-status' className='w-[170px]'>
        <Select
          id='legal-status'
          value={filters.status ?? ''}
          onChange={(e) => onStatusChange((e.target.value || undefined) as LegalStatusFilter | undefined)}
          placeholder='Tất cả trạng thái'
          options={STATUS_FILTER_OPTIONS}
        />
      </Field>
      <Field label='Loại thuế' htmlFor='legal-tax' className='w-[160px]'>
        <Select
          id='legal-tax'
          value={filters.taxType ?? ''}
          onChange={(e) => onTaxTypeChange(e.target.value || undefined)}
          placeholder='Tất cả'
          options={TAX_TYPE_OPTIONS}
        />
      </Field>
      <Field label='Loại văn bản' htmlFor='legal-type' className='w-[170px]'>
        <Select
          id='legal-type'
          value={filters.documentType ?? ''}
          onChange={(e) => onDocumentTypeChange(e.target.value || undefined)}
          placeholder='Tất cả'
          options={DOCUMENT_TYPE_OPTIONS}
        />
      </Field>
    </FilterBar>
  )
}

export default LegalFilters
