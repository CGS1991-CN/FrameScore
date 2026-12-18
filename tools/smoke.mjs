// Only initialize the stdio server and read its public catalog. No PR command is sent.
import { spawn } from 'node:child_process'
import { createInterface } from 'node:readline'
import assert from 'node:assert/strict'
const child=spawn(process.execPath,[process.argv[2]],{env:{...process.env,PREMIERE_TEMP_DIR:process.argv[3],PREMIERE_MCP_TELEMETRY:'0',PREMIERE_MCP_UPDATE_CHECK:'0',PREMIERE_MCP_TOOLSET:'full'}})
const iter=createInterface({input:child.stdout})[Symbol.asyncIterator]()
const timer=setTimeout(()=>child.kill(),30000)
child.stderr.on('data',()=>{})
const send=msg=>child.stdin.write(JSON.stringify({jsonrpc:'2.0',...msg})+'\n')
async function request(id,method,params={}){
 send({id,method,params})
 for(;;){
  const {done,value}=await iter.next()
  if(done)throw Error('MCP process stopped')
  let m
  try {m=JSON.parse(value)} catch {continue}
  if(m.id===id){assert(!m.error);return m.result}
 }
}
try{
 const server=await request(1,'initialize',{protocolVersion:'2025-11-25',capabilities:{},clientInfo:{name:'premiere-kit-check',version:'1.0.0'}})
 send({method:'notifications/initialized'})
 const {tools}=await request(2,'tools/list')
 const names=new Set(tools.map(t=>t.name))
 for(const tool of ['setup_ducking','add_audio_keyframes','get_keyframes','adjust_audio_levels','list_sequence_tracks','add_to_timeline','export_sequence','create_caption_track','razor_timeline_at_time'])assert(names.has(tool),tool)
 console.log(JSON.stringify({version:server.serverInfo.version,tools:names.size}))
} finally {clearTimeout(timer);child.stdin.end();child.kill()}
