import type { ReactNode, Ref } from 'react'
import { modules } from '../../features/modules'
import type { ModuleId } from '../../features/modules'

import { moduleText } from '../../i18n/translations'
import type { Locale } from '../../i18n/translations'

const moduleIcons: Record<ModuleId, string> = {
  chat: '◫', memory: '◇', knowledge: '▤', agents: '⌘', security: '⬡', settings: '⚙',
}

interface SidebarProps {
  panelRef: Ref<HTMLElement>
  mobile: boolean
  open: boolean
  onClose: () => void
  active: ModuleId
  locale: Locale
  onNavigate: (module: ModuleId) => void
  conversationLibrary?: ReactNode
}

export function Sidebar({
  panelRef, mobile, open, onClose,
  active,
  locale,
  onNavigate,
  conversationLibrary,
}: SidebarProps) {
  return (
    <aside ref={panelRef} className="sidebar" id="workspace-sidebar" inert={mobile&&!open}
      role={mobile&&open?'dialog':undefined} aria-modal={mobile&&open?true:undefined}
      aria-label={mobile&&open?(locale==='ar'?'قائمة التنقل':'Navigation menu'):undefined}>
      {mobile&&<button className="control-button drawer-close" type="button" onClick={onClose}>{locale==='ar'?'إغلاق القائمة':'Close navigation'}</button>}
      <nav
        className="navigation"
        aria-label={
          locale === 'ar' ? 'التنقل الرئيسي' : 'Main navigation'
        }
      >
        {modules.map((module) => (
          <button
            key={module.id}
            type="button"
            className={
              module.id === active
                ? 'nav-item active'
                : 'nav-item'
            }
            aria-current={
              module.id === active ? 'page' : undefined
            }
            title={moduleText(locale, module.id).label}
            aria-label={moduleText(locale, module.id).label}
            onClick={() => onNavigate(module.id)}
          >
            <span className="nav-icon" aria-hidden="true">{moduleIcons[module.id]}</span>
            <span className="nav-label">{moduleText(locale, module.id).label}</span>
          </button>
        ))}
      </nav>
      {conversationLibrary}
    </aside>
  )
}
