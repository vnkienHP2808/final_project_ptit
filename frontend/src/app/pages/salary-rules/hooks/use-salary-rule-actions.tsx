import { useState } from 'react'
import { useConfirm } from '@/shared/design-system'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import salaryRuleService from '@/shared/services/salary-rule.service'
import type { CreateSalaryRuleRequest, SalaryRule } from '@/shared/types/salary-rule.type'
import { getErrorMessage } from '@/shared/utils/error.util'

interface UseSalaryRuleActionsOptions {
  onReload: () => void
  onResetFilters: () => void
}

const useSalaryRuleActions = ({ onReload, onResetFilters }: UseSalaryRuleActionsOptions) => {
  const { showSuccess, showError } = useNotificationHook()
  const confirm = useConfirm()

  const [isFormOpen, setFormOpen] = useState(false)
  const [editingRule, setEditingRule] = useState<SalaryRule | null>(null)
  const [isEffectiveDrawerOpen, setEffectiveDrawerOpen] = useState(false)

  const openCreateModal = () => {
    setEditingRule(null)
    setFormOpen(true)
  }

  const openEditModal = (rule: SalaryRule) => {
    setEditingRule(rule)
    setFormOpen(true)
  }

  const closeFormModal = () => setFormOpen(false)
  const openEffectiveDrawer = () => setEffectiveDrawerOpen(true)
  const closeEffectiveDrawer = () => setEffectiveDrawerOpen(false)

  const handleSave = async (payload: CreateSalaryRuleRequest, id?: number) => {
    try {
      const response = id
        ? await salaryRuleService.update(id, {
            ruleValue: payload.ruleValue,
            effectiveFrom: payload.effectiveFrom,
            effectiveTo: payload.effectiveTo,
            description: payload.description
          })
        : await salaryRuleService.create(payload)
      showSuccess(response.data.message)
      if (!id) onResetFilters()
      onReload()
      return true
    } catch (error) {
      showError(getErrorMessage(error))
      return false
    }
  }

  const handleDelete = async (rule: SalaryRule) => {
    const isConfirmed = await confirm({
      title: `Xóa quy tắc "${rule.label}"?`,
      description:
        'Quy tắc chưa hiệu lực hoặc đã hết hiệu lực sẽ bị xóa vĩnh viễn. Quy tắc đang hiệu lực sẽ được đóng đến hết hôm qua để không làm sai lệch bảng lương đã tính.',
      confirmText: 'Xóa',
      cancelText: 'Hủy',
      tone: 'danger'
    })
    if (!isConfirmed) return
    try {
      const response = await salaryRuleService.remove(rule.id)
      showSuccess(response.data.message)
      onReload()
    } catch (error) {
      showError(getErrorMessage(error))
    }
  }

  return {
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
  }
}

export default useSalaryRuleActions
