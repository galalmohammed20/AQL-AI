export type BackendReadiness = 'checking' | 'ready' | 'unavailable'

// One public readiness request at a time; never uses a bearer key.
// This measures the backend endpoint, not Internet access or model quality.
export async function checkReadiness(
  probe: (signal: AbortSignal) => Promise<boolean>,
  lifetime: AbortSignal,
): Promise<BackendReadiness> {
  if (lifetime.aborted) return 'checking'
  try {
    const ready = await probe(AbortSignal.any([lifetime, AbortSignal.timeout(5000)]))
    return lifetime.aborted ? 'checking' : ready ? 'ready' : 'unavailable'
  } catch {
    return lifetime.aborted ? 'checking' : 'unavailable'
  }
}

export function readinessText(state: BackendReadiness, locale: 'en' | 'ar') {
  const labels = {
    checking: ['Checking backend', 'جارٍ فحص الخادم'],
    ready: ['Backend ready', 'الخادم جاهز'],
    unavailable: ['Backend unavailable', 'الخادم غير متاح'],
  }
  return labels[state][locale === 'ar' ? 1 : 0]
}
