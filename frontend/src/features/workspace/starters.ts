export interface Starter {
  id: 'network' | 'code' | 'study' | 'security'
  title: string
  prompt: string
  symbol: string
}
export function chatStarters(locale: 'en' | 'ar'): Starter[] {
  const ar = locale === 'ar'
  return [
    {id:'network',symbol:'◎',title:ar?'الشبكات':'Networking',
      prompt:ar?'اشرح DNS في ثلاث نقاط.':'Explain DNS in three points.'},
    {id:'code',symbol:'⌘',title:ar?'البرمجة':'Coding',
      prompt:ar?'اشرح دالة Python مع مثال بسيط.':'Explain a Python function with a simple example.'},
    {id:'study',symbol:'▤',title:ar?'التعلم':'Study',
      prompt:ar?'ساعدني في إعداد خطة مراجعة لموضوع أدرسه.':'Help me make a revision plan for a topic I am studying.'},
    {id:'security',symbol:'◇',title:ar?'الأمن':'Security',
      prompt:ar?'اشرح كيف أؤمّن شبكة Wi-Fi المنزلية.':'Explain how to secure a home Wi-Fi network.'},
  ]
}
