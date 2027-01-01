import { modules } from '../features/modules'
import type { ModuleId } from '../features/modules'

export type Locale = 'en' | 'ar'
export type Theme = 'dark' | 'light'

const arabic: Record<
  ModuleId,
  { title: string; label: string; description: string }
> = {
  chat: {
    title: 'المحادثة الذكية',
    label: 'المحادثة',
    description: 'تفاعل مع نماذج الذكاء الاصطناعي المحلية والسحابية.',
  },
  memory: {
    title: 'إدارة الذاكرة',
    label: 'الذاكرة',
    description: 'إدارة الحقائق والتفضيلات والملاحظات.',
  },
  knowledge: {
    title: 'قاعدة المعرفة',
    label: 'المعرفة',
    description: 'إدارة المستندات والاسترجاع والمصادر.',
  },
  agents: {
    title: 'وكلاء الذكاء الاصطناعي',
    label: 'الوكلاء',
    description: 'إدارة المهام وتنفيذ الأدوات.',
  },
  security: {
    title: 'الأمان',
    label: 'الأمان',
    description: 'إدارة الخصوصية وضوابط الأمان.',
  },
  settings: {
    title: 'الإعدادات',
    label: 'الإعدادات',
    description: 'تهيئة مساحة عمل AQL AI.',
  },
}

export function moduleText(locale: Locale, id: ModuleId) {
  if (locale === 'ar') {
    return arabic[id]
  }

  return modules.find((item) => item.id === id)
    ?? modules[0]
}

export function translate(
  locale: Locale,
  english: string,
  arabicText: string,
): string {
  return locale === 'ar' ? arabicText : english
}
