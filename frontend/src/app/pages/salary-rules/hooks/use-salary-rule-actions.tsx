import { useState } from 'react'
import { App } from 'antd'
import { ExclamationCircleOutlined } from '@ant-design/icons'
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
  const { modal } = App.useApp()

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

  const handleDelete = (rule: SalaryRule) => {
    modal.confirm({
      title: `Xóa quy tắc "${rule.label}"?`,
      icon: <ExclamationCircleOutlined />,
      content:
        'Quy tắc chưa hiệu lực hoặc đã hết hiệu lực sẽ bị xóa vĩnh viễn. Quy tắc đang hiệu lực sẽ được đóng đến hết hôm qua để không làm sai lệch bảng lương đã tính.',
      okText: 'Xóa',
      cancelText: 'Hủy',
      okButtonProps: { danger: true },
      onOk: async () => {
        try {
          const response = await salaryRuleService.remove(rule.id)
          showSuccess(response.data.message)
          onReload()
        } catch (error) {
          showError(getErrorMessage(error))
        }
      }
    })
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
