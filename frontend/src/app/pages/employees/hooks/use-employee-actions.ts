import { useState } from 'react'
import { useConfirm, useToast } from '@/shared/design-system'
import employeeService from '@/shared/services/employee.service'
import type { RoleCode } from '@/shared/types/auth.type'
import type { Employee } from '@/shared/types/employee.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import { buildCreatePayload, buildUpdatePayload, type EmployeeFormValues } from '../employee.util'

interface UseEmployeeActionsOptions {
  onReload: () => void
  /** Gọi sau khi xóa thành công (lùi trang hoặc tải lại) */
  onDeleted: () => void
}

// Thêm/sửa, liên kết và gỡ liên kết tài khoản, xóa nhân viên. Câu thông báo giữ nguyên bản cũ.
const useEmployeeActions = ({ onReload, onDeleted }: UseEmployeeActionsOptions) => {
  const toast = useToast()
  const confirm = useConfirm()
  const [isFormOpen, setIsFormOpen] = useState(false)
  const [editing, setEditing] = useState<Employee | null>(null)
  const [linkTarget, setLinkTarget] = useState<Employee | null>(null)
  const [saving, setSaving] = useState(false)
  const [linking, setLinking] = useState(false)

  const openCreate = () => {
    setEditing(null)
    setIsFormOpen(true)
  }

  const openEdit = (record: Employee) => {
    setEditing(record)
    setIsFormOpen(true)
  }

  const closeForm = () => setIsFormOpen(false)

  const openLink = (record: Employee) => setLinkTarget(record)

  const closeLink = () => setLinkTarget(null)

  const handleLink = async (roleCodes: RoleCode[]) => {
    if (!linkTarget) return
    setLinking(true)
    try {
      await employeeService.linkUser(linkTarget.id, roleCodes)
      toast.success(
        `Đã liên kết tài khoản cho ${linkTarget.fullName} và gửi thông tin đăng nhập tới ${linkTarget.email}`
      )
      closeLink()
      onReload()
    } catch (error) {
      toast.danger(getErrorMessage(error))
    } finally {
      setLinking(false)
    }
  }

  const handleUnlink = async (record: Employee) => {
    const ok = await confirm({
      title: 'Gỡ liên kết tài khoản?',
      description: 'Tài khoản sẽ bị vô hiệu hóa, nhân viên không thể đăng nhập bằng tài khoản này.',
      confirmText: 'Gỡ liên kết',
      cancelText: 'Hủy',
      tone: 'danger'
    })
    if (!ok) return
    try {
      await employeeService.unlink(record.id)
      toast.success(`Đã gỡ liên kết tài khoản của ${record.fullName}`)
      onReload()
    } catch (error) {
      toast.danger(getErrorMessage(error))
    }
  }

  const handleDelete = async (record: Employee) => {
    const ok = await confirm({
      title: 'Xóa nhân viên này?',
      description: 'Hồ sơ sẽ bị xóa mềm nếu đã có chấm công/lương.',
      confirmText: 'Xóa',
      cancelText: 'Hủy',
      tone: 'danger'
    })
    if (!ok) return
    try {
      await employeeService.delete(record.id)
      toast.success('Xóa nhân viên thành công')
      onDeleted()
    } catch {
      toast.danger('Xóa nhân viên thất bại')
    }
  }

  /** Lưu hồ sơ; trả true khi đã lưu để form đóng */
  const handleSubmit = async (values: EmployeeFormValues, contractFile: File | null, photoFile: File | null) => {
    setSaving(true)
    try {
      let contractFailed = false
      if (editing) {
        await employeeService.update(editing.id, buildUpdatePayload(values), photoFile)
        // update không nhận hợp đồng, thay riêng qua endpoint /contract
        if (contractFile) {
          try {
            await employeeService.replaceContract(editing.id, contractFile)
          } catch {
            contractFailed = true
          }
        }
      } else {
        await employeeService.create(buildCreatePayload(values), contractFile, photoFile)
      }

      setIsFormOpen(false)

      if (contractFailed) {
        toast.warning('Đã lưu hồ sơ nhưng tải hợp đồng thất bại. Mở lại nhân viên để thử tải lại.')
      } else {
        toast.success(editing ? 'Cập nhật nhân viên thành công' : 'Tạo nhân viên thành công')
      }
      onReload()
      return true
    } catch (error) {
      toast.danger(getErrorMessage(error))
      return false
    } finally {
      setSaving(false)
    }
  }

  return {
    isFormOpen,
    editing,
    linkTarget,
    saving,
    linking,
    openCreate,
    openEdit,
    closeForm,
    openLink,
    closeLink,
    handleLink,
    handleUnlink,
    handleDelete,
    handleSubmit
  }
}

export default useEmployeeActions
