import { useEffect, useState } from 'react'

interface InstallPrompt extends Event {
  prompt(): Promise<unknown>
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed' }>
}

export function useInstallApp() {
  const [prompt, setPrompt] = useState<InstallPrompt | null>(null)
  const [installed, setInstalled] = useState(
    () => window.matchMedia('(display-mode: standalone)').matches,
  )
  const [busy, setBusy] = useState(false)
  const [failed, setFailed] = useState(false)
  useEffect(() => {
    const available = (event: Event) => {
      event.preventDefault()
      setPrompt(event as InstallPrompt)
    }
    const completed = () => {
      setInstalled(true)
      setPrompt(null)
    }
    window.addEventListener('beforeinstallprompt', available)
    window.addEventListener('appinstalled', completed)
    return () => {
      window.removeEventListener('beforeinstallprompt', available)
      window.removeEventListener('appinstalled', completed)
    }
  }, [])
  async function install() {
    if (!prompt || busy || installed) return
    setBusy(true)
    setFailed(false)
    setPrompt(null)
    try {
      await prompt.prompt()
      await prompt.userChoice
      // Only appinstalled or actual display-mode is evidence of installation.
    } catch {
      setFailed(true)
    } finally {
      setBusy(false)
    }
  }
  return {canInstall: Boolean(prompt), installed, busy, failed, install}
}
