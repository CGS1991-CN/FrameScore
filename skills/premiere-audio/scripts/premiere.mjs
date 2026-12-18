import {spawn} from 'node:child_process';
import {createInterface} from 'node:readline';
import {once} from 'node:events';
import {readFileSync as readPaths} from 'node:fs';
import path from 'node:path';
const local = JSON.parse(readPaths(new URL('./paths.json',import.meta.url),'utf8'));
async function connect() {
 const child=spawn(local.node,[local.server],{env:{...process.env,PREMIERE_TEMP_DIR:local.commands,PREMIERE_MCP_UPDATE_CHECK:'0',PREMIERE_MCP_TELEMETRY:'0'},stdio:['pipe','pipe','ignore']});
 const lines=createInterface({input:child.stdout})[Symbol.asyncIterator]();
 let id=0;
 function send(obj){child.stdin.write(JSON.stringify({jsonrpc:'2.0',...obj})+'\n')}
 async function request(method,params={}){
   send({id:++id,method,params});
   let timer=setTimeout(()=>{child.kill();},150000);
   try {for(;;){
     const {value,done}=await lines.next();
     if(done)throw Error('MCP process ended. Check logs/host.log');
     let msg;try{msg=JSON.parse(value)}catch{continue}
     if(msg.id!==id)continue;
     if(msg.error)throw Error(JSON.stringify(msg.error));
     return msg.result;
   }}finally{clearTimeout(timer)}
 }
 async function close(){child.stdin.end();if(child.exitCode===null){let timer=setTimeout(()=>child.kill(),1200);await once(child,'exit');clearTimeout(timer)}}
 try{
   const init=await request('initialize',{protocolVersion:'2025-11-25',capabilities:{},clientInfo:{name:'premiere-local-check',version:'1.0.0'}});
   send({method:'notifications/initialized'});
   const {tools}=await request('tools/list');
   const names=tools.map(t=>t.name);
   async function call(name,args={}){
     const result=await request('tools/call',names.includes(name)?{name,arguments:args}:{name:'invoke_tool',arguments:{name,arguments:args}});
     const data=result.structuredContent??JSON.parse(result.content[0].text);
     if(result.isError || !data.success || data.failedKeyframes?.length) throw Error(name+' '+JSON.stringify(data).slice(0,600))
     return data;
   }
   return {call,close}
 }catch(e){await close();throw e}
}
// The project remains open and unsaved. No selection, media, cuts or existing automation are replaced.
import {readFileSync,existsSync,realpathSync} from 'node:fs'
import {execFileSync} from 'node:child_process'
import {fileURLToPath} from 'node:url'
import assert from 'node:assert/strict'
const preset=process.env.PREMIERE_WAV_PRESET || local.wavPreset || ''
const [mode='inspect',config,out]=process.argv.slice(2)
assert(['inspect','check','apply','verify','render'].includes(mode),'Use inspect | check CONFIG | apply CONFIG | verify CONFIG | render CONFIG NEW.wav')
const cfg=mode==='inspect'?null:JSON.parse(readFileSync(config,'utf8').replace(/^\uFEFF/,''))
const {call,close}=await connect()
const db=v=>v>0?15+20*Math.log10(v):-Infinity
const near=(a,b,tolerance=.00005)=>Math.abs(a-b)<tolerance
const print=x=>console.log(JSON.stringify(x,null,2))
async function guard(){
  const c=await call('verify_premiere_connection',{launchIfNeeded:false})
  assert(c.project?.path&&c.activeSequence?.id,'No active saved project and sequence')
  if(cfg){
    assert.equal(c.project.path,cfg.project,'Project changed')
    assert.equal(c.activeSequence.id,cfg.sequenceId,'Active sequence changed')
    if(mode==='apply')assert.equal(c.readOnly,false,'Read only')
  }
  return c
}
async function inspect(ids=null){
  const c=await guard()
  const script=`var s=app.project.activeSequence, rows=[], ids=${JSON.stringify(ids)};
    if(!s)return JSON.stringify({success:false});
    for(var i=0;i<s.audioTracks.numTracks;i++){
      var tr=s.audioTracks[i];
      for(var j=0;j<tr.clips.numItems;j++){
        var x=tr.clips[j],source="";
        if(ids&&ids["_"+x.nodeId]!==true) continue;
        try{source=x.projectItem.getMediaPath();}catch(e){}
        rows.push({trackIndex:i,trackName:tr.name,name:x.name,clipId:x.nodeId,file:source,start:x.start.seconds,end:x.end.seconds,sourceIn:x.inPoint.seconds,sourceOut:x.outPoint.seconds,speed:x.getSpeed(),reverse:!!x.isSpeedReversed(),disabled:!!x.disabled,muted:!!tr.isMuted(),locked:!!tr.isLocked()});
      }
    }
    return JSON.stringify({success:true,project:app.project.path,sequenceId:s.sequenceID,name:s.name,fps:254016000000/Number(s.timebase),clips:rows,zh:__namesMatch("音量","Volume")&&__namesMatch("级别","Level")&&!__namesMatch("通道音量","Volume")});`
  const snap=await call('execute_extendscript',{script})
  assert.equal(snap.project,c.project.path)
  assert.equal(snap.sequenceId,c.activeSequence.id)
  return snap
}
const readLevel=clipId=>call('get_keyframes',{clipId,componentName:'Volume',paramName:'Level'})
function matches(actual,wanted){
  if(!wanted.keyframes)return !actual.isTimeVarying&&near(db(actual.staticValue),wanted.level,.01)
  return actual.isTimeVarying&&actual.keyframes.length===wanted.keyframes.length&&wanted.keyframes.every(({time,level},i)=>{
    const k=actual.keyframes[i]
    return near(time,k.time.seconds,.001)&&(near(db(k.value),level,.05)||Math.max(db(k.value),level)<-80)
  })
}
function validate(snap,clips){
  assert(near(snap.fps,cfg.fps,.000001),'Frame rate changed')
  assert.equal(snap.clips.length,clips.length,'Missing or ambiguous clip ID')
  for(const x of clips){
    const r=snap.clips.find(v=>v.clipId===x.clipId)
    assert(r&&r.file&&x.file&&path.isAbsolute(x.file)&&path.relative(realpathSync(r.file),realpathSync(x.file))==='','Source mismatch for '+x.clipId)
    assert(!r.reverse&&!r.disabled&&!r.locked&&!r.muted&&r.speed===1,'Not an enabled, unlocked, 1x forward clip')
    assert(near(x.start,r.start)&&near(x.end,r.end)&&near(x.sourceIn??0,r.sourceIn)&&near(r.sourceOut,r.sourceIn+r.end-r.start),'Sequence/source trim mismatch for '+x.clipId)
    for(const k of ['start','end'])assert(near(x[k]*cfg.fps,Math.round(x[k]*cfg.fps),.0001),'Requires frame-aligned edits')
    if(x.trackIndex!==undefined)assert.equal(x.trackIndex,r.trackIndex)
    if(x.sourceOut!==undefined)assert(near(x.sourceOut,r.sourceOut))
  }
}
async function run(){
  if(mode==='inspect')return print(await inspect())
  if(mode==='render'){
    await guard()
    assert(path.isAbsolute(out)&&/\.wav$/i.test(out)&&existsSync(path.dirname(out))&&!existsSync(out)&&existsSync(preset),'Require a new absolute WAV path and installed preset')
    const script=`var s=app.project.activeSequence,f=${JSON.stringify(out)};if(!s||app.project.path!==${JSON.stringify(cfg.project)}||s.sequenceID!==${JSON.stringify(cfg.sequenceId)}||new File(f).exists)return JSON.stringify({success:false});var result=s.exportAsMediaDirect(f,${JSON.stringify(preset)},0);return JSON.stringify({success:new File(f).exists,result:String(result),file:f});`
    return print(await call('execute_extendscript',{script}))
  }
  const clips=[...(cfg.voice||[]),...(cfg.music||[])]
  assert(clips.length&&clips.every(x=>typeof x.clipId==='string'&&/^[a-z0-9-]+$/i.test(x.clipId)),'Use the clip IDs reported by inspect')
  const ids=Object.fromEntries(clips.map(x=>['_'+x.clipId,true]))
  const snap=await inspect(ids)
  validate(snap,clips)
  const plan=JSON.parse(execFileSync(local.python,['-X','utf8',fileURLToPath(new URL('./mix.py',import.meta.url)),'plan',config],{encoding:'utf8',maxBuffer:33554432}))
  const queue=[]
  for(const x of [...plan.voice,...plan.music]){
    const v=await readLevel(x.clipId)
    const ready=matches(v,x)
    if(!ready){
      assert(mode!=='verify','Mismatch '+x.clipId)
      assert(!v.isTimeVarying&&near(db(v.staticValue),0,.002),'Existing volume automation or level on '+x.clipId)
    }
    queue.push({wanted:x,ready})
  }
  for(const item of queue){
    const {wanted:x}=item
    if(mode!=='apply'||item.ready)continue
    const current=await inspect({['_'+x.clipId]:true})
    validate(current,clips.filter(c=>c.clipId===x.clipId))
    const v=await readLevel(x.clipId)
    assert(!v.isTimeVarying&&near(db(v.staticValue),0,.002),'Volume changed '+x.clipId)
    await guard()
    if(x.keyframes)await call('add_audio_keyframes',{clipId:x.clipId,keyframes:x.keyframes})
    else await call('adjust_audio_levels',{clipId:x.clipId,level:x.level})
    assert(matches(await readLevel(x.clipId),x),'Readback failed '+x.clipId)
    item.ready=true
    console.error('Verified',x.clipId)
  }
  await guard()
  print({mode,sequence:snap.name,zh:snap.zh,clips:queue.map(({wanted:x,ready})=>({clipId:x.clipId,level:x.level,keyframes:x.keyframes?.length,matched:ready}))})
}
try{await run()}finally{await close()}
