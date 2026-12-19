import {spawn} from 'node:child_process';
import {createInterface} from 'node:readline';
import {once} from 'node:events';
import {readFileSync as readPaths} from 'node:fs';
import {modeFor, checkedArgs} from './action.mjs'
import assert from 'node:assert/strict'
const [mode='status', tool, file, ...extra] = process.argv.slice(2)
const invoke = ['read','edit'].includes(mode)
assert(!extra.length && (
  (mode==='status' && !tool && !file) ||
  (['search','schema'].includes(mode) && tool && !file) ||
  (invoke && file && modeFor(tool)===mode)
), 'Usage: status.mjs [status | search QUERY | schema NAME | read NAME JOB.json | edit NAME JOB.json]')
const job = invoke ? JSON.parse(readPaths(file==='-' ? 0 : file,'utf8').replace(/^\uFEFF/,'')) : null
const local = JSON.parse(readPaths(new URL('./paths.json',import.meta.url),'utf8'));
async function status() {
 const child=spawn(process.execPath,[local.server],{env:{...process.env,...(mode==='status'?{}:{PREMIERE_MCP_TOOLSET:'full'}),PREMIERE_TEMP_DIR:local.commands,PREMIERE_MCP_UPDATE_CHECK:'0',PREMIERE_MCP_TELEMETRY:'0'},stdio:['pipe','pipe','ignore']});
 const lines=createInterface({input:child.stdout})[Symbol.asyncIterator]();
 let id=0;
 function send(obj){child.stdin.write(JSON.stringify({jsonrpc:'2.0',...obj})+'\n')}
 async function request(method,params={}){
   send({id:++id,method,params});
   let timer=setTimeout(()=>{child.kill();},mode==='status'?30000:150000);
   try {for(;;){
     const {value,done}=await lines.next();
     if(done)throw Error('MCP process ended before responding');
     let msg;try{msg=JSON.parse(value)}catch{continue}
     if(msg.id!==id)continue;
     if(msg.error)throw Error(JSON.stringify(msg.error));
     return msg.result;
   }}finally{clearTimeout(timer)}
 }
 async function close(){child.stdin.end();if(child.exitCode===null){let timer=setTimeout(()=>child.kill(),1200);await once(child,'exit');clearTimeout(timer)}}
 try{
   const init=await request('initialize',{protocolVersion:'2025-11-25',capabilities:{},clientInfo:{name:'framescore-check',version:'1.1.0'}});
   send({method:'notifications/initialized'});
   const {tools}=await request('tools/list');
   const names=tools.map(t=>t.name);
   if(mode==='search'||mode==='schema'){
     const results=tools.filter(t=>mode==='schema' ? t.name===tool :
        (t.name+' '+(t.description||'')).toLowerCase().includes(tool.toLowerCase()))
     const matches=results.map(t=>({name:t.name,mode:modeFor(t.name),description:t.description,
       ...(mode==='schema'?{inputSchema:t.inputSchema}:{})}))
     if(mode==='schema')assert(matches.length,'Unknown Premiere tool')
     console.log(JSON.stringify({count:matches.length, matches},null,2))
     return
   }
   if(invoke)assert(names.includes(tool),'Tool missing from this server')
   async function call(name,args={}){
     const result=await request('tools/call',names.includes(name)?{name,arguments:args}:{name:'invoke_tool',arguments:{name,arguments:args}});
     const data=result.structuredContent??JSON.parse(result.content[0].text);
     if(result.isError || data?.success===false || data?.failedKeyframes?.length) process.exitCode=1
     return data;
   }
   const check=await call('verify_premiere_connection',{launchIfNeeded:false});
   if(invoke && !process.exitCode) {
     const args=checkedArgs(mode,tool,job,check)
     const data=await call(tool,args)
     console.log(JSON.stringify(data,null,2))
     return
   }
   console.log(JSON.stringify({server:init.serverInfo,entrypoints:names,check},null,2));
   if(!check.success) process.exitCode=1;
 }finally{await close()}
}
await status();
