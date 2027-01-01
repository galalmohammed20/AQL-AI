import test from 'node:test'
import assert from 'node:assert/strict'
import { parseMarkdown, parseInline } from '../src/features/chat/markdown.ts'
import { readPreference, writePreference } from '../src/features/chat/preferences.ts'
test('inline bold, italics, code and Arabic',()=>assert.deepEqual(parseInline('**عربي** *TCP* `x`'),[{kind:'strong',text:'عربي'},{kind:'text',text:' '},{kind:'em',text:'TCP'},{kind:'text',text:' '},{kind:'code',text:'x'}]))
test('heading, lists, paragraph, fence',()=>{const blocks=parseMarkdown('# Title\n\n- a\n- b\n\n1. one\n2. two\n\n```python\nprint(1)\n```\n\nText');assert.deepEqual(blocks.map(b=>b.kind),['heading','list','list','code','paragraph']);assert.equal(blocks[3].text,'print(1)')})
test('unclosed code fence preserved',()=>assert.deepEqual(parseMarkdown('```js\nconst x = 1'),[{kind:'code',text:'const x = 1',language:'js'}]))
test('HTML, link, image remain literal text and not resource nodes',()=>{const payload='<img src=x onerror=alert(1)> [link](javascript:alert(1)) ![x](https://example.test/x)';assert.deepEqual(parseMarkdown(payload),[{kind:'paragraph',text:payload}]);assert.deepEqual(parseInline(payload),[{kind:'text',text:payload}])})
test('line endings normalized',()=>assert.deepEqual(parseMarkdown('a\r\nb'),[{kind:'paragraph',text:'a\nb'}]))
test('preferences tolerate unavailable storage',()=>assert.equal(readPreference('locale',['ar','en'],'en'),'en'))
test('preferences restrict invalid values and write only UI values',()=>{const old=Object.getOwnPropertyDescriptor(globalThis,'localStorage');const data=new Map();Object.defineProperty(globalThis,'localStorage',{configurable:true,value:{getItem:k=>data.get(k)??null,setItem:(k,v)=>data.set(k,v)}});try{writePreference('locale','ar');assert.equal(readPreference('locale',['en','ar'],'en'),'ar');data.set('aql-ui-locale','bad');assert.equal(readPreference('locale',['en','ar'],'en'),'en')}finally{if(old)Object.defineProperty(globalThis,'localStorage',old);else delete globalThis.localStorage}})
