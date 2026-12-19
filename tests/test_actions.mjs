import test from 'node:test'
import assert from 'node:assert/strict'
import {checkedArgs, modeFor} from '../skills/premiere-codex/scripts/action.mjs'

const check={success:true,project:{path:'/测试 1.prproj'},activeSequence:{id:'S'},readOnly:false}
const job={project:check.project.path,sequenceId:'S',arguments:{sequenceId:'S'}}
test('read is bound to the open project and sequence',()=>{
  assert.deepEqual(checkedArgs('read','list_sequence_tracks',job,check),job.arguments)
  for(const bad of [{...job,project:'x'},{...job,sequenceId:'y'},{...job,arguments:{sequenceId:'y'}}])
    assert.throws(()=>checkedArgs('read','list_sequence_tracks',bad,check))
  assert.throws(()=>checkedArgs('read','list_sequence_tracks',job,{...check,success:false}))
})
test('never use the read command for a write or a generic tool',()=>{
  assert.throws(()=>checkedArgs('read','save_project',job,check))
  for(const name of ['invoke_tool','execute_extendscript','delete_sequence']) {
    assert.equal(modeFor(name),'mcp-only')
    assert.throws(()=>checkedArgs('edit',name,job,check))
  }
})
test('edit requires a writable project and a current sequence for timeline tools',()=>{
  assert.deepEqual(checkedArgs('edit','trim_clip',job,check),job.arguments)
  for(const readOnly of [true,undefined])
    assert.throws(()=>checkedArgs('edit','trim_clip',job,{...check,readOnly}))
  const empty={...check,activeSequence:null}
  const target={...job,sequenceId:null,arguments:{}}
  assert.throws(()=>checkedArgs('edit','trim_clip',target,empty))
  assert.deepEqual(checkedArgs('edit','create_sequence',target,empty),{})
})
