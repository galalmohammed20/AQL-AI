/** Choose a paragraph's dominant writing direction, ignoring numbers and punctuation. */
export function directionForText(text: string): 'rtl' | 'ltr' | 'auto' {
  const rtl = (text.match(/[\p{Script=Arabic}\p{Script=Hebrew}]/gu) ?? []).length
  const ltr = (text.match(/\p{Script=Latin}/gu) ?? []).length
  return rtl > ltr ? 'rtl' : ltr > rtl ? 'ltr' : 'auto'
}
