import { useEffect, useRef, useState, type ReactNode } from 'react'
import type { ModuleId } from '../../features/modules'
import type { Locale, Theme } from '../../i18n/translations'
import { Header } from './Header'
import type { BackendReadiness } from '../../features/workspace/readiness'
import { Sidebar } from './Sidebar'

interface AppLayoutProps {
  readiness: BackendReadiness
  connected: boolean
  active: ModuleId
  locale: Locale
  theme: Theme
  onNavigate: (module: ModuleId) => void
  onLanguageChange: () => void
  onThemeChange: () => void
  children: ReactNode
  conversationLibrary?: (navigate: (module: ModuleId) => void) => ReactNode
}

const mobileQuery = '(max-width: 768px)'

export function AppLayout({active,locale,theme,readiness,connected,onNavigate,onLanguageChange,onThemeChange,children,conversationLibrary}: AppLayoutProps) {
  const [collapsed, setCollapsed] = useState(false)
  const [mobile, setMobile] = useState(() => window.matchMedia(mobileQuery).matches)
  const [drawer, setDrawer] = useState(false)
  const main = useRef<HTMLElement>(null)
  const sidebar = useRef<HTMLElement>(null)
  const toggle = useRef<HTMLButtonElement>(null)
  const modal = mobile && drawer
  const t=(en:string,ar:string)=>locale==='ar'?ar:en

  useEffect(()=>{
    const media=window.matchMedia(mobileQuery)
    const change=()=>{setMobile(media.matches);setDrawer(false)}
    media.addEventListener('change',change)
    return ()=>media.removeEventListener('change',change)
  },[])
  useEffect(()=>{
    if(main.current)main.current.scrollTop=0
  },[active])
  useEffect(()=>{
    if(!modal)return
    const trigger=toggle.current
    const panel=sidebar.current
    if(!panel)return
    panel.querySelector<HTMLButtonElement>('.drawer-close')?.focus()
    const keydown=(event:KeyboardEvent)=>{
      if(event.key==='Escape'){event.preventDefault();setDrawer(false);return}
      if(event.key!=='Tab')return
      const items=Array.from(panel.querySelectorAll<HTMLElement>('button:not(:disabled), input:not(:disabled), select:not(:disabled), textarea:not(:disabled), a[href], [tabindex="0"]')).filter(node=>node.getClientRects().length>0)
      const first=items[0],last=items.at(-1)
      if(!first||!last){event.preventDefault();return}
      if(event.shiftKey&&(document.activeElement===first||!panel.contains(document.activeElement))){event.preventDefault();last.focus()}
      else if(!event.shiftKey&&(document.activeElement===last||!panel.contains(document.activeElement))){event.preventDefault();first.focus()}
    }
    document.addEventListener('keydown',keydown)
    return ()=>{
      document.removeEventListener('keydown',keydown)
      requestAnimationFrame(()=>trigger?.focus())
    }
  },[modal])
  return (
    <div className={`app-layout${!mobile&&collapsed?' sidebar-collapsed':''}${modal?' drawer-open':''}`}>
      <a className="skip-link" href="#workspace-main" inert={modal} onClick={()=>main.current?.focus()}>{t('Skip to content','تجاوز القائمة إلى المحتوى')}</a>
      <Header readiness={readiness} connected={connected} onSettings={()=>onNavigate('settings')} locale={locale} theme={theme} collapsed={mobile?!drawer:collapsed} mobile={mobile}
        inert={modal} toggleRef={toggle}
        onToggleSidebar={()=>mobile?setDrawer(value=>!value):setCollapsed(value=>!value)}
        onLanguageChange={onLanguageChange} onThemeChange={onThemeChange}/>
      {modal&&<div className="drawer-backdrop" aria-hidden="true" onClick={()=>setDrawer(false)}/>}
      <Sidebar active={active} locale={locale} panelRef={sidebar} mobile={mobile} open={modal}
        onClose={()=>setDrawer(false)}
        onNavigate={module=>{setDrawer(false);onNavigate(module)}}
        conversationLibrary={conversationLibrary?.(module=>{setDrawer(false);onNavigate(module)})}/>
      <main id="workspace-main" tabIndex={-1} ref={main} inert={modal} className={active==='chat'?'app-main chat-main':'app-main'}>
        {children}
      </main>
    </div>
  )
}
