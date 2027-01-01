import test from 'node:test'
import assert from 'node:assert/strict'
import {resultFields,repeatsToolResult} from '../src/features/agents/agentPresentation.ts'

const calc={tool_name:'add_numbers',status:'success',output:{result:43}}
const network={tool_name:'network_info',status:'success',output:{network:'192.0.2.0/24',version:4,network_address:'192.0.2.0',prefix_length:24,netmask:'255.255.255.0',total_addresses:'256'}}
const finish=(result,answer)=>({status:'completed',tool_results:[result],answer})
test('calculator label and result in both languages',()=>{
  assert.deepEqual(resultFields(calc,'en'),[{key:'result',label:'Result',value:'43'}])
  assert.equal(resultFields(calc,'ar')[0].label,'الناتج')
})
test('CIDR fields preserve exact IPv6 decimal count',()=>{
  const count=(2n**128n).toString()
  const result={...network,output:{...network.output,total_addresses:count}}
  assert.equal(resultFields(result,'ar').at(-1).value,count)
  assert.equal(resultFields(result,'en').length,6)
})
test('non-success result has no presentation fields',()=>{
  assert.deepEqual(resultFields({...calc,status:'error',output:null},'en'),[])
})
test('only matching deterministic JSON is collapsed',()=>{
  assert.equal(repeatsToolResult(finish(calc,'{"result":43}')),true)
  assert.equal(repeatsToolResult(finish(calc,'Result: 43')),false)
  assert.equal(repeatsToolResult(finish(calc,'{"result":44}')),false)
  assert.equal(repeatsToolResult(finish(network,JSON.stringify({...network.output,total_addresses:256}))),true)
  assert.equal(repeatsToolResult(finish(network,JSON.stringify({...network.output,extra:'x'}))),false)
})
