import {spawn} from 'node:child_process';
import {createInterface} from 'node:readline';
import {once} from 'node:events';
import {readFileSync as readPaths} from 'node:fs';
import path from 'node:path';
const local = JSON.parse(readPaths(new URL('./paths.json',import.meta.url),'utf8'));
async function status() {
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
     return data;
   }
   const check=await call('verify_premiere_connection',{launchIfNeeded:false});
   console.log(JSON.stringify({server:init.serverInfo,entrypoints:names,check},null,2));
   if(!check.success) process.exitCode=1;
 }finally{await close()}
}
await status();
