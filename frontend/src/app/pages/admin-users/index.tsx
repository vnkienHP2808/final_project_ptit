import { Alert, Button } from '@/shared/design-system'
import useAuthenHook from '@/shared/hook/useAuthenHook'
import AdminUserStats from './components/admin-user-stats'
import AdminUserTable from './components/admin-user-table'
import AdminUserFormModal from './components/admin-user-form-modal'
import AdminUserHeader from './components/admin-user-header'
import AdminUserFilters from './components/admin-user-filters'
import useAdminUserList from './hooks/use-admin-user-list'
import useAdminUserStats from './hooks/use-admin-user-stats'
import useAdminUserActions from './hooks/use-admin-user-actions'
import { hasPrivilegedRole } from './admin-user.util'

const AdminUsersPage = () => {
  const { user } = useAuthenHook()

  const currentUserId = user?.userId ?? 0
  const actorIsPrivileged = hasPrivilegedRole(user?.roles ?? [])

  const {
    users,
    total,
    isLoading,
    loadError,
    reloadKey,
    page,
    pageSize,
    searchInput,
    status,
    role,
    showInactive,
    hasFilters,
    reload,
    resetFilters,
    showAllUsers,
    handleSearchChange,
    handleStatusChange,
    handleRoleChange,
    handlePageChange
  } = useAdminUserList()

  const { stats, isStatsLoading } = useAdminUserStats(reloadKey)

  const {
    isFormOpen,
    editingUser,
    openCreateModal,
    openEditModal,
    closeFormModal,
    handleCreate,
    handleUpdate,
    handleToggleLock,
    handleDeactivate
  } = useAdminUserActions({
    currentUserId,
    actorIsPrivileged,
    onReload: reload,
    onResetFilters: resetFilters
  })

  return (
    <div className='mx-auto flex max-w-7xl flex-col gap-5'>
      <AdminUserHeader isLoading={isLoading} onReload={reload} onCreate={openCreateModal} />

      <AdminUserStats
        total={stats.total}
        active={stats.active}
        locked={stats.locked}
        inactive={stats.inactive}
        isLoading={isStatsLoading}
        selectedStatus={status}
        showInactive={showInactive}
        onSelectStatus={handleStatusChange}
        onShowAll={showAllUsers}
      />

      {loadError ? (
        <Alert
          tone='danger'
          title='Không tải được danh sách tài khoản'
          actions={
            <Button size='sm' icon='reload' onClick={reload}>
              Thử lại
            </Button>
          }
        >
          {loadError}
        </Alert>
      ) : (
        <AdminUserTable
          data={users}
          isLoading={isLoading}
          page={page}
          pageSize={pageSize}
          total={total}
          currentUserId={currentUserId}
          actorIsPrivileged={actorIsPrivileged}
          hasFilters={hasFilters}
          onPageChange={handlePageChange}
          onCreate={openCreateModal}
          onClearFilters={resetFilters}
          onEdit={openEditModal}
          onToggleLock={handleToggleLock}
          onDeactivate={handleDeactivate}
          toolbar={
            <AdminUserFilters
              searchInput={searchInput}
              status={status}
              role={role}
              hasFilters={hasFilters}
              showInactive={showInactive}
              onSearchChange={handleSearchChange}
              onStatusChange={handleStatusChange}
              onRoleChange={handleRoleChange}
              onReset={resetFilters}
            />
          }
        />
      )}

      <AdminUserFormModal
        open={isFormOpen}
        user={editingUser}
        currentUserId={currentUserId}
        actorIsPrivileged={actorIsPrivileged}
        onCancel={closeFormModal}
        onCreate={handleCreate}
        onUpdate={handleUpdate}
      />
    </div>
  )
}

export default AdminUsersPage
