import type { Locale } from '../../i18n/translations'
import type { useInstallApp } from './useInstallApp'

export function InstallPanel({locale, app}: {locale: Locale; app: ReturnType<typeof useInstallApp>}) {
  const t = (en: string, ar: string) => locale === 'ar' ? ar : en
  return (
    <section className="content-panel install-panel">
      <div className="install-panel-title">
        <img src="/aql-icon-192.png" alt="" width={48} height={48}/>
        <div>
          <h2>{t('Install AQL AI','تثبيت AQL AI')}</h2>
          <p>{t('Open the workspace in its own window.','افتح مساحة العمل في نافذة مستقلة.')}</p>
        </div>
      </div>
      {app.installed
        ? <p role="status" className="status-success">{t('Installed app','التطبيق مثبت')}</p>
        : app.canInstall || app.busy
          ? <button type="button" className="control-button knowledge-primary" disabled={app.busy} onClick={() => void app.install()}>
              {app.busy ? t('Opening installation…','جارٍ فتح التثبيت…') : t('Install web app','تثبيت تطبيق الويب')}
            </button>
          : <p className="knowledge-note">{t('If your browser supports installation, use its Install app or Add to Home screen menu. Use the production preview, not the development server.','إذا كان متصفحك يدعم التثبيت، استخدم خيار تثبيت التطبيق أو إضافة إلى الشاشة الرئيسية. استخدم معاينة الإنتاج بدلاً من خادم التطوير.')}</p>}
      {app.failed && <p role="status" className="knowledge-note">{t('Installation prompt unavailable. Use the browser menu.','تعذر فتح التثبيت. استخدم قائمة المتصفح.')}</p>}
      <p className="knowledge-note">{t('The app still needs your AQL AI backend to answer. No messages, API keys or documents are cached by the service worker.','لا يزال التطبيق يحتاج إلى خادم AQL AI للإجابة. لا يخزن عامل الخدمة الرسائل أو المفاتيح أو المستندات مؤقتاً.')}</p>
    </section>
  )
}
