import { useState } from 'react'
import { ApiClient, ApiError } from '../../api/client'

import { translate } from '../../i18n/translations'
import type { Locale } from '../../i18n/translations'

interface Props {
  locale: Locale
  apiKey: string
  onKeyChange: (key: string) => void
  onVerified: (key: string) => void
}

export function ConnectionSettings({
  locale,
  apiKey,
  onKeyChange,
  onVerified,
}: Props) {
  const [busy, setBusy] = useState(false)
  const [status, setStatus] = useState('')
  const [success, setSuccess] = useState(false)

  const t = (en: string, ar: string) =>
    translate(locale, en, ar)

  async function verify(authenticated: boolean) {
    setBusy(true)
    setStatus('')
    setSuccess(false)

    try {
      const client = new ApiClient(apiKey)

      const valid = authenticated
        ? await client.verifyKey()
        : await client.health()

      setSuccess(valid)
      if (valid && authenticated) onVerified(apiKey)

      setStatus(
        valid
          ? authenticated
            ? t('API key verified', 'تم التحقق من المفتاح')
            : t('Backend connected', 'الخادم متصل')
          : t('Backend unavailable', 'الخادم غير متاح'),
      )
    } catch (error) {
      if (authenticated && error instanceof ApiError && [401,403].includes(error.status)) onVerified('')
      if (error instanceof ApiError && error.status === 401) {
        setStatus(t('Invalid API key', 'مفتاح غير صالح'))
      } else {
        setStatus(t('Connection failed', 'فشل الاتصال'))
      }
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="content-panel connection-panel">
      <h2>{t('Backend Connection', 'اتصال الخادم')}</h2>

      <label htmlFor="backend-key">
        {t('Backend API key', 'مفتاح API للخادم')}
      </label>

      <input
        id="backend-key"
        className="field-input"
        type="password"
        value={apiKey}
        autoComplete="off"
        spellCheck={false}
        disabled={busy}
        dir="ltr"
        onChange={(event) => {
          onKeyChange(event.target.value)
          setStatus('')
        }}
      />

      <div className="connection-actions">
        <button
          className="control-button"
          type="button"
          disabled={busy}
          onClick={() => void verify(false)}
        >
          {t('Health check', 'فحص الخادم')}
        </button>

        <button
          className="control-button"
          type="button"
          disabled={busy || !apiKey.trim()}
          onClick={() => void verify(true)}
        >
          {t('Verify key', 'التحقق من المفتاح')}
        </button>

        <button
          className="control-button"
          type="button"
          disabled={busy}
          onClick={() => {
            onKeyChange('')
            setStatus('')
          }}
        >
          {t('Clear key', 'حذف المفتاح')}
        </button>
      </div>

      <p
        role="status"
        className={success ? 'status-success' : ''}
      >
        {busy ? t('Checking...', 'جارٍ التحقق...') : status}
      </p>
    </section>
  )
}
