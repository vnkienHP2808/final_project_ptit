import dayjs from 'dayjs'
import { Link } from 'react-router-dom'
import { Icon, PageHeader, Tag } from '@/shared/design-system'
import { ROLE_LABELS } from '@/shared/constants/role.constant'
import type { CurrentUser } from '@/shared/types/auth.type'
import { buildRoleShortcuts, buildUtilityShortcuts, type WorkspaceShortcut } from './workspace-home.util'

interface WorkspaceHomeProps {
  user: CurrentUser | null
}

const ShortcutCard = ({ shortcut }: { shortcut: WorkspaceShortcut }) => (
  <Link to={shortcut.path} className={'app-home-shortcut' + (shortcut.ai ? ' app-home-shortcut--ai' : '')}>
    <span className='app-home-shortcut__icon'>
      <Icon name={shortcut.icon} size={20} />
    </span>
    <span className='app-home-shortcut__text'>
      <span className='app-home-shortcut__title'>{shortcut.label}</span>
      {shortcut.description && <span className='app-home-shortcut__desc'>{shortcut.description}</span>}
    </span>
    <Icon name='arrow-right' size={14} className='app-home-shortcut__arrow' />
  </Link>
)

const WorkspaceHome = ({ user }: WorkspaceHomeProps) => {
  const roles = user?.roles ?? []
  const roleLabels = roles.map((role) => ROLE_LABELS[role]).filter(Boolean)
  const fullName = user?.fullName || user?.username || 'bạn'
  const workShortcuts = buildRoleShortcuts(roles)
  const utilities = buildUtilityShortcuts(roles)

  return (
    <div className='flex w-full min-w-0 flex-col gap-5'>
      <PageHeader
        title={`Xin chào ${fullName}`}
        description={`Hôm nay ${dayjs().format('DD/MM/YYYY')} · Chọn nghiệp vụ bạn muốn bắt đầu.`}
        actions={
          roleLabels.length > 0 ? (
            <div className='flex flex-wrap justify-end gap-2'>
              {roleLabels.map((label) => (
                <Tag key={label} tone='info' icon='idcard'>
                  {label}
                </Tag>
              ))}
            </div>
          ) : undefined
        }
      />

      {workShortcuts.length > 0 && (
        <section aria-labelledby='workspace-work-title' className='flex flex-col gap-3'>
          <h2 id='workspace-work-title' className='text-text-strong text-sm font-semibold'>
            Nghiệp vụ của bạn
          </h2>
          <div className='app-home-shortcuts app-home-shortcuts--work'>
            {workShortcuts.map((shortcut) => (
              <ShortcutCard key={shortcut.path} shortcut={shortcut} />
            ))}
          </div>
        </section>
      )}

      {utilities.length > 0 && (
        <section aria-labelledby='workspace-utilities-title' className='flex flex-col gap-3'>
          <h2 id='workspace-utilities-title' className='text-text-strong text-sm font-semibold'>
            Tiện ích chung
          </h2>
          <div className='app-home-shortcuts'>
            {utilities.map((shortcut) => (
              <ShortcutCard key={shortcut.path} shortcut={shortcut} />
            ))}
          </div>
        </section>
      )}
    </div>
  )
}

export type { WorkspaceHomeProps }
export default WorkspaceHome
