import { Alert, Button, Tabs } from 'antd'
import SalaryRuleHeader from './components/salary-rule-header'
import SalaryRuleStats from './components/salary-rule-stats'
import SalaryRuleTable from './components/salary-rule-table'
import SalaryRuleToolbar from './components/salary-rule-toolbar'
import SalaryRuleFormModal from './components/salary-rule-form-modal'
import EffectiveRulesDrawer from './components/effective-rules-drawer'
import TaxPolicyManager from './components/tax-policy-manager'
import useSalaryRuleList from './hooks/use-salary-rule-list'
import useSalaryRuleActions from './hooks/use-salary-rule-actions'

const SalaryRulesPage = () => {
  const {
    rules,
    pagedRules,
    counts,
    searchedTotal,
    filteredTotal,
    activeCount,
    upcomingCount,
    expiredCount,
    isLoading,
    loadError,
    page,
    pageSize,
    searchText,
    selectedType,
    onlyActive,
    setSearchText,
    setSelectedType,
    setOnlyActive,
    setPage,
    reload,
    resetFilters
  } = useSalaryRuleList()

  const {
    isFormOpen,
    editingRule,
    isEffectiveDrawerOpen,
    openCreateModal,
    openEditModal,
    closeFormModal,
    openEffectiveDrawer,
    closeEffectiveDrawer,
    handleSave,
    handleDelete
  } = useSalaryRuleActions({ onReload: reload, onResetFilters: resetFilters })

  return (
    <div className='mx-auto flex max-w-6xl flex-col gap-5'>
      <SalaryRuleHeader isLoading={isLoading} onReload={reload} onOpenEffectiveRules={openEffectiveDrawer} />

      <Tabs
        defaultActiveKey='rules'
        items={[
          {
            key: 'rules',
            label: 'Quy tắc lương',
            children: (
              <div className='flex flex-col gap-5'>
                <SalaryRuleStats
                  total={rules.length}
                  active={activeCount}
                  upcoming={upcomingCount}
                  expired={expiredCount}
                  isLoading={isLoading}
                />

                {loadError ? (
                  <Alert
                    type='error'
                    showIcon
                    message='Không tải được danh sách quy tắc'
                    description={loadError}
                    action={
                      <Button size='small' onClick={reload}>
                        Thử lại
                      </Button>
                    }
                  />
                ) : (
                  <SalaryRuleTable
                    data={pagedRules}
                    isLoading={isLoading}
                    page={page}
                    pageSize={pageSize}
                    total={filteredTotal}
                    onPageChange={setPage}
                    onCreate={openCreateModal}
                    onEdit={openEditModal}
                    onDelete={handleDelete}
                    toolbar={
                      <SalaryRuleToolbar
                        searchText={searchText}
                        onSearchChange={setSearchText}
                        onlyActive={onlyActive}
                        onOnlyActiveChange={setOnlyActive}
                        selectedType={selectedType}
                        onTypeChange={setSelectedType}
                        total={searchedTotal}
                        counts={counts}
                        onCreate={openCreateModal}
                      />
                    }
                  />
                )}
              </div>
            )
          },
          {
            key: 'tax-policies',
            label: 'Biểu thuế TNCN',
            children: <TaxPolicyManager />
          }
        ]}
      />

      <SalaryRuleFormModal open={isFormOpen} rule={editingRule} onCancel={closeFormModal} onSubmit={handleSave} />

      <EffectiveRulesDrawer open={isEffectiveDrawerOpen} onClose={closeEffectiveDrawer} />
    </div>
  )
}

export default SalaryRulesPage
