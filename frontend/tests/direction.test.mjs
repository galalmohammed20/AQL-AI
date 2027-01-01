import test from 'node:test'
import assert from 'node:assert/strict'
import { directionForText } from '../src/features/chat/direction.ts'

test('Arabic with leading English acronym is right to left', () => {
  assert.equal(directionForText('DNS هو نظام أسماء النطاقات على الإنترنت'), 'rtl')
})
test('English with Arabic word stays left to right', () => {
  assert.equal(directionForText('Explain the meaning of شبكة in English'), 'ltr')
})
test('Arabic without Latin is right to left', () => {
  assert.equal(directionForText('مرحباً بالعالم! 123'), 'rtl')
})
test('neutral or balanced writing uses automatic direction', () => {
  for (const value of ['', '123 😊', 'abc عرب']) assert.equal(directionForText(value), 'auto')
})
test('non-Latin scripts without a match use automatic direction', () => {
  assert.equal(directionForText('中文'), 'auto')
})
