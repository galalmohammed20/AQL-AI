import { useEffect, useState } from 'react'
import { providerReady } from '../../api/system'
import { checkReadiness, type BackendReadiness } from './readiness'

export function useBackendReadiness() {
  const [state, setState] = useState<BackendReadiness>('checking')
  useEffect(() => {
    const lifetime = new AbortController()
    let timer: ReturnType<typeof setTimeout> | undefined
    async function run() {
      const result = await checkReadiness(providerReady, lifetime.signal)
      if (lifetime.signal.aborted) return
      setState(result)
      timer = setTimeout(() => void run(), 30_000)
    }
    void run()
    return () => {
      lifetime.abort()
      clearTimeout(timer)
    }
  }, [])
  return state
}
