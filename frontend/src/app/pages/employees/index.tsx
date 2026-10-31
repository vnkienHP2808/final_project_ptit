import { Card } from '@/shared/design-system'
import EmployeeFormModal from './components/employee-form-modal'
import EmployeeHeader from './components/employee-header'
import EmployeeLinkModal from './components/employee-link-modal'
import EmployeeStats from './components/employee-stats'
import EmployeeTable from './components/employee-table'
import EmployeeToolbar from './components/employee-toolbar'
import useEmployeeActions from './hooks/use-employee-actions'
import useEmployeeList from './hooks/use-employee-list'

const EmployeesPage = () => {
  const list = useEmployeeList()
  const actions = useEmployeeActions({ onReload: list.reload, onDeleted: list.handleDeleted })

  return (
    <div className='mx-auto flex max-w-7xl flex-col gap-5'>
      <EmployeeHeader isLoading={list.loading} onReload={list.reload} onCreate={actions.openCreate} />

      <EmployeeStats isLoading={list.loading} total={list.total} stats={list.stats} />

      {/* Thanh lọc, bảng và phân trang chung một thẻ flush theo quy ước của design system */}
      <Card flush title='Danh sách nhân viên' icon='team'>
        <EmployeeToolbar
          searchInput={list.searchInput}
          search={list.search}
          contractType={list.contractType}
          onSearchInputChange={list.setSearchInput}
          onSearch={list.handleSearch}
          onContractTypeChange={list.handleContractTypeChange}
          onReset={list.resetFilters}
        />
        <EmployeeTable
          data={list.data}
          isLoading={list.loading}
          page={list.page}
          pageSize={list.pageSize}
          total={list.total}
          onPageChange={list.handlePageChange}
          onEdit={actions.openEdit}
          onLink={actions.openLink}
          onUnlink={actions.handleUnlink}
          onDelete={actions.handleDelete}
        />
      </Card>

      <EmployeeLinkModal
        employee={actions.linkTarget}
        isLinking={actions.linking}
        onCancel={actions.closeLink}
        onSubmit={actions.handleLink}
      />

      <EmployeeFormModal
        open={actions.isFormOpen}
        employee={actions.editing}
        isSaving={actions.saving}
        onCancel={actions.closeForm}
        onSubmit={actions.handleSubmit}
      />
    </div>
  )
}

export default EmployeesPage
