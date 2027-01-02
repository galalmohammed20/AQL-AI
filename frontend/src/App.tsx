import { useEffect, useState } from 'react'

import { AppLayout } from './components/layout/AppLayout'
import { AgentPage } from './features/agents/AgentPage'
import { SystemDashboard } from './features/security/SystemDashboard'
import { useSystemStatus } from './features/security/useSystemStatus'
import { cloudConfigured } from './api/system'
import { ConnectionSettings } from './features/settings/ConnectionSettings'
import { ConversationLibrary } from './features/conversations/ConversationLibrary'
import { MemoryPage } from './features/memory/MemoryPage'
import { KnowledgePage } from './features/knowledge/KnowledgePage'
import { ChatPage } from './features/chat/ChatPage'
import { readPreference, writePreference } from './features/chat/preferences'
import { useChat } from './features/chat/useChat'

import type { ModuleId } from './features/modules'

import { moduleText, translate } from './i18n/translations'
import type { Locale, Theme } from './i18n/translations'

import { useBackendReadiness } from './features/workspace/useBackendReadiness'
import { useInstallApp } from './features/pwa/useInstallApp'
import { InstallPanel } from './features/pwa/InstallPanel'

import './App.css'

function App() {
  const [activeModule, setActiveModule] =
    useState<ModuleId>('chat')

  const [locale, setLocale] =
    useState<Locale>(() => readPreference('locale', ['en', 'ar'], 'en'))

  const [theme, setTheme] =
    useState<Theme>(() => readPreference('theme', ['dark', 'light'], 'dark'))

  const [apiKey, setApiKey] = useState('')
  const [verifiedKey, setVerifiedKey] = useState('')

  const authenticatedKey = verifiedKey === apiKey ? apiKey : ''
  const system = useSystemStatus(authenticatedKey)
  const chat = useChat(authenticatedKey, cloudConfigured(system.status))

  useEffect(() => {
    document.documentElement.lang = locale

    document.documentElement.dir =
      locale === 'ar' ? 'rtl' : 'ltr'

    document.documentElement.dataset.theme = theme
    document.querySelector('meta[name=theme-color]')?.setAttribute('content', theme === 'dark' ? '#0b1220' : '#f5f7fa')
    writePreference('locale', locale)
    writePreference('theme', theme)
  }, [locale, theme])

  const readiness = useBackendReadiness()
  const installApp = useInstallApp()
  const current = moduleText(locale, activeModule)

  return (
    <AppLayout
      active={activeModule}
      locale={locale}
      theme={theme}
      readiness={readiness}
      connected={Boolean(authenticatedKey)}
      onNavigate={setActiveModule}
      conversationLibrary={navigate=><ConversationLibrary locale={locale} apiKey={verifiedKey === apiKey ? apiKey : ''} chat={chat}
        onChat={() => navigate('chat')} onSettings={() => navigate('settings')} />}
      onLanguageChange={() => {
        setLocale((value) => value === 'en' ? 'ar' : 'en')
      }}
      onThemeChange={() => {
        setTheme((value) => value === 'dark' ? 'light' : 'dark')
      }}
    >
      <section className={activeModule === 'chat' ? 'page-heading chat-heading' : 'page-heading'}>
        <h1>{current.title}</h1>
        {activeModule !== 'chat' && <p>{current.description}</p>}
      </section>

      {activeModule === 'chat' ? (
        <ChatPage locale={locale} chat={chat} apiKey={authenticatedKey} onSettings={() => setActiveModule('settings')} />
      ) : activeModule === 'memory' ? (
        <MemoryPage locale={locale} apiKey={verifiedKey === apiKey ? apiKey : ''} chatBusy={chat.busy}
          onSettings={() => setActiveModule('settings')}
          onAsk={(message) => {
            if (chat.busy) return
            if (chat.draft.trim() && !window.confirm(translate(locale, 'Replace the current draft?', 'استبدال المسودة الحالية؟'))) return
            chat.setDraft(message)
            chat.setUseMemory(true)
            setActiveModule('chat')
          }}/>
      ) : activeModule === 'knowledge' ? (
        <KnowledgePage locale={locale} apiKey={verifiedKey === apiKey ? apiKey : ''} chatBusy={chat.busy}
          onSettings={() => setActiveModule('settings')}
          onAsk={(message) => {
            if (chat.busy) return
            if (chat.draft.trim() && !window.confirm(translate(locale, 'Replace the current draft?', 'استبدال المسودة الحالية؟'))) return
            chat.setDraft(message)
            chat.setUseRag(true)
            setActiveModule('chat')
          }}/>
      ) : activeModule === 'agents' ? (
        <AgentPage locale={locale} apiKey={authenticatedKey} chatBusy={chat.busy} onSettings={()=>setActiveModule('settings')}/>
      ) : activeModule === 'security' ? (
        <SystemDashboard locale={locale} apiKey={authenticatedKey} system={system} securityOnly onSettings={()=>setActiveModule('settings')}/>
      ) : activeModule === 'settings' ? (
        <div className="knowledge-workspace">
        <InstallPanel locale={locale} app={installApp} />
        <ConnectionSettings
          locale={locale}
          apiKey={apiKey}
          onKeyChange={(key) => { setVerifiedKey(''); setApiKey(key) }}
          onVerified={setVerifiedKey}
        />
        <SystemDashboard locale={locale} apiKey={authenticatedKey} system={system} onSettings={()=>setActiveModule('settings')}/>
        </div>
      ) : (
        <section className="content-panel">
          <h2>{current.title}</h2>

          <p>
            {translate(
              locale,
              'Backend integration pending.',
              'ربط هذه الوحدة بالخادم قيد التطوير.',
            )}
          </p>
        </section>
      )}
    </AppLayout>
  )
}

export default App
