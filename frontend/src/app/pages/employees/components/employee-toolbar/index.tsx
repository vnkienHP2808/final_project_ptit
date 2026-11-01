import { Button, Field, FilterBar, SearchInput, Select } from '@/shared/design-system'
import type { ContractType } from '@/shared/types/employee.type'
import { contractTypeOptions } from '../../employee.util'

interface EmployeeToolbarProps {
  searchInput: string
  /** Từ khóa đã tìm (sau khi nhấn Enter) */
  search: string
  contractType?: ContractType
  onSearchInputChange: (value: string) => void
  onSearch: (value: string) => void
  onContractTypeChange: (value?: ContractType) => void
  onReset: () => void
}

// Ô tìm chỉ tìm khi nhấn Enter hoặc bấm xóa, như Input.Search cũ
const EmployeeToolbar = ({
  searchInput,
  search,
  contractType,
  onSearchInputChange,
  onSearch,
  onContractTypeChange,
  onReset
}: EmployeeToolbarProps) => (
  <FilterBar
    actions={
      (search || contractType) && (
        <Button variant='ghost' size='sm' icon='undo' onClick={onReset}>
          Xóa bộ lọc
        </Button>
      )
    }
  >
    <Field label='Tìm kiếm' htmlFor='employee-search' className='min-w-[240px] flex-1 basis-[280px] sm:max-w-[360px]'>
      <SearchInput
        id='employee-search'
        value={searchInput}
        onChange={onSearchInputChange}
        onSearch={onSearch}
        placeholder='Tìm theo tên hoặc mã nhân viên'
      />
    </Field>
    <Field label='Loại hợp đồng' htmlFor='employee-contract-type' className='w-[200px]'>
      <Select
        id='employee-contract-type'
        value={contractType ?? ''}
        onChange={(event) => onContractTypeChange((event.target.value || undefined) as ContractType | undefined)}
        placeholder='Tất cả loại hợp đồng'
        options={contractTypeOptions}
      />
    </Field>
  </FilterBar>
)

export default EmployeeToolbar
