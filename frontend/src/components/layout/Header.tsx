import type { Ref } from 'react'
import type { Locale, Theme } from '../../i18n/translations'

import { readinessText, type BackendReadiness } from '../../features/workspace/readiness'

interface HeaderProps {
  readiness: BackendReadiness
  connected: boolean
  onSettings: () => void
  locale: Locale
  theme: Theme
  collapsed: boolean
  mobile: boolean
  inert: boolean
  toggleRef: Ref<HTMLButtonElement>
  onToggleSidebar: () => void
  onLanguageChange: () => void
  onThemeChange: () => void
}

export function Header({
  locale,
  readiness, connected, onSettings,
  theme,
  collapsed,
  mobile, inert, toggleRef,
  onToggleSidebar,
  onLanguageChange,
  onThemeChange,
}: HeaderProps) {
  const sidebarLabel = mobile ? (locale==='ar'?'فتح قائمة التنقل':'Open navigation') : locale === "ar" ? (collapsed ? "توسيع القائمة" : "طي القائمة") : (collapsed ? "Expand sidebar" : "Collapse sidebar")
  return (
    <header className="app-header" inert={inert}>
      <div className="brand-group">
        <button type="button" ref={toggleRef} className="icon-control sidebar-toggle" aria-label={sidebarLabel} title={sidebarLabel} aria-expanded={!collapsed} aria-controls="workspace-sidebar" onClick={onToggleSidebar}>
          <span className="panel-icon" aria-hidden="true" />
        </button>
        <div className="brand-mark" aria-hidden="true">
          <img src="/aql-icon-192.png" alt="" width={42} height={42}/>
        </div>
        <span className="brand-name" dir="ltr">
          AQL AI
        </span>
      </div>

      <div className="header-actions">
        <button type="button" className="workspace-status control-button" onClick={onSettings}
          aria-label={readinessText(readiness, locale) + ' · ' + (connected ? (locale==='ar'?'مفتاح متحقق':'Key verified') : (locale==='ar'?'الاتصال مطلوب':'Connection required'))}
          title={readinessText(readiness, locale)}>
          <span className={`readiness-dot ${readiness}`} aria-hidden="true"/>
          <span className="workspace-status-label">{readinessText(readiness, locale)}<small>{connected ? (locale==='ar'?'مفتاح متحقق':'Key verified') : (locale==='ar'?'الاتصال مطلوب':'Connection required')}</small></span>
        </button>
        <button
          className="control-button"
          type="button"
          onClick={onLanguageChange}
        >
          {locale === 'en' ? 'العربية' : 'English'}
        </button>

        <button
          className="icon-control"
          type="button"
          title={locale === "ar" ? "تغيير المظهر" : "Change theme"}
          aria-label={
            locale === 'ar'
              ? 'تغيير المظهر'
              : 'Change theme'
          }
          onClick={onThemeChange}
        >
          {theme === 'dark' ? '☀' : '☾'}
        </button>
      </div>
    </header>
  )
}
