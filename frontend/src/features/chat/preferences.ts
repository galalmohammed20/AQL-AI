export function readPreference<T extends string>(key: string, allowed: readonly T[], fallback: T): T {
  try {
    const value = globalThis.localStorage.getItem('aql-ui-' + key)
    return (allowed as readonly string[]).includes(value ?? '') ? value as T : fallback
  } catch { return fallback }
}
export function writePreference(key: 'locale' | 'theme', value: string) {
  try { globalThis.localStorage.setItem('aql-ui-' + key, value) } catch { /* storage unavailable */ }
}
