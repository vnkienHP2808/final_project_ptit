import { Checkbox, Flex, Tag } from 'antd'
import { SafetyCertificateOutlined } from '@ant-design/icons'
import { Controller, type Control } from 'react-hook-form'
import { ROLE_COLORS, ROLE_LABELS } from '@/shared/constants/role.constant'
import type { RoleCode } from '@/shared/types/auth.type'
import { PRIVILEGED_ROLES, ROLE_DESCRIPTIONS } from '../../../../admin-user.constant'
import type { AdminUserFormValues } from '../../admin-user-form.type'
import { SectionTitle } from '../form-layout'

interface RolePickerProps {
  control: Control<AdminUserFormValues>
  availableRoles: RoleCode[]
  actorIsPrivileged: boolean
  error?: string
}

const RolePicker = ({ control, availableRoles, actorIsPrivileged, error }: RolePickerProps) => (
  <div className='rounded-2xl border border-slate-200/80 bg-white p-4'>
    <SectionTitle
      icon={<SafetyCertificateOutlined />}
      title='Vai trò & quyền truy cập'
      description={
        actorIsPrivileged
          ? 'Chọn một hoặc nhiều vai trò phù hợp với công việc của người dùng.'
          : 'Vai trò Nhân sự chỉ được gán các vai trò nghiệp vụ, không gán quyền quản trị.'
      }
    />

    <div className='mt-3'>
      <Controller
        control={control}
        name='roles'
        rules={{
          validate: (value) => (value?.length ?? 0) > 0 || 'Vui lòng chọn ít nhất một vai trò'
        }}
        render={({ field }) => (
          <Checkbox.Group
            value={field.value}
            onChange={(value) => field.onChange(value as RoleCode[])}
            className='!block !w-full'
          >
            <div className='grid grid-cols-1 gap-2 sm:grid-cols-2'>
              {availableRoles.map((role) => {
                const isChecked = (field.value ?? []).includes(role)
                return (
                  <Checkbox
                    key={role}
                    value={role}
                    className={`!m-0 !flex !items-start gap-2 rounded-xl border px-3 py-2.5 transition-colors ${
                      isChecked ? '!border-blue-400 !bg-blue-50/70' : '!border-slate-200 hover:!border-blue-300'
                    }`}
                  >
                    <div className='min-w-0'>
                      <Flex align='center' gap={6} wrap>
                        <Tag color={ROLE_COLORS[role]} className='!mr-0'>
                          {ROLE_LABELS[role]}
                        </Tag>
                        {PRIVILEGED_ROLES.includes(role) && (
                          <span className='text-[10px] font-semibold tracking-wide text-amber-600 uppercase'>
                            Quản trị
                          </span>
                        )}
                      </Flex>
                      <div className='mt-1 text-xs leading-snug text-slate-500'>{ROLE_DESCRIPTIONS[role]}</div>
                    </div>
                  </Checkbox>
                )
              })}
            </div>
          </Checkbox.Group>
        )}
      />
      {error && <div className='mt-1.5 text-xs text-red-500'>{error}</div>}
    </div>
  </div>
)

export default RolePicker
