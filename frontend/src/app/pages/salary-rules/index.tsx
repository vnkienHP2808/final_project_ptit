import { useSearchParams } from 'react-router-dom'
import { Alert, Button, Tabs } from '@/shared/design-system'
import SalaryRuleHeader from './components/salary-rule-header'
import SalaryRuleStats from './components/salary-rule-stats'
import SalaryRuleTable from './components/salary-rule-table'
import SalaryRuleToolbar from './components/salary-rule-toolbar'
import SalaryRuleFormModal from './components/salary-rule-form-modal'
import EffectiveRulesDrawer from './components/effective-rules-drawer'
import TaxPolicyManager from './components/tax-policy-manager'
import useSalaryRuleList from './hooks/use-salary-rule-list'
import useSalaryRuleActions from './hooks/use-salary-rule-actions'

// Tab được giữ trên URL để F5 hoặc mở link chia sẻ vẫn vào đúng màn hình
const RULES_TAB = 'rules'
const TAX_POLICIES_TAB = 'tax-policies'

const SalaryRulesPage = () => {
  const [searchParams, setSearchParams] = useSearchParams()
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

  const activeTab = searchParams.get('tab') === TAX_POLICIES_TAB ? TAX_POLICIES_TAB : RULES_TAB

  const handleTabChange = (key: string) => {
    const nextParams = new URLSearchParams(searchParams)
    if (key === TAX_POLICIES_TAB) nextParams.set('tab', TAX_POLICIES_TAB)
    else nextParams.delete('tab')
    setSearchParams(nextParams, { replace: true })
  }

  return (
    <div className='mx-auto flex max-w-6xl flex-col gap-5'>
      <SalaryRuleHeader isLoading={isLoading} onReload={reload} onOpenEffectiveRules={openEffectiveDrawer} />

      <Tabs
        value={activeTab}
        onChange={handleTabChange}
        tabs={[
          { value: RULES_TAB, label: 'Quy tắc lương' },
          { value: TAX_POLICIES_TAB, label: 'Biểu thuế TNCN' }
        ]}
      />

      {activeTab === RULES_TAB ? (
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
              tone='danger'
              title='Không tải được danh sách quy tắc'
              actions={
                <Button size='sm' onClick={reload}>
                  Thử lại
                </Button>
              }
            >
              {loadError}
            </Alert>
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
      ) : (
        <TaxPolicyManager />
      )}

      <SalaryRuleFormModal open={isFormOpen} rule={editingRule} onCancel={closeFormModal} onSubmit={handleSave} />

      <EffectiveRulesDrawer open={isEffectiveDrawerOpen} onClose={closeEffectiveDrawer} />
    </div>
  )
}

export default SalaryRulesPage
