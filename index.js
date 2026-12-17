import {realpath,stat,readFile,writeFile,mkdtemp,mkdir} from 'node:fs/promises'
import {join,relative,resolve,isAbsolute,extname,basename,dirname,sep} from 'node:path'
import {fileURLToPath} from 'node:url'
import {execFile} from 'node:child_process'
import {promisify} from 'node:util'
const run=promisify(execFile),root=dirname(fileURLToPath(import.meta.url))
export const name='maple-ai'
export const inject=['tools','attachments','llm']
const types={'.png':'image/png','.jpg':'image/jpeg','.jpeg':'image/jpeg','.webp':'image/webp'}
function need(ok,s){if(!ok)throw Error(s)}
async function save(file,data){await writeFile(file,JSON.stringify(data,null,2),{flag:'wx'})}
function parse(s){const r=JSON.parse(s.trim().replace(/^```(?:json)?/i,'').replace(/```$/,''));need(r&&typeof r==='object'&&!Array.isArray(r),'需要 JSON 对象');return r}
function selection(v){for(const x of [v,v?.selection,v?.current,v?.value,v?.settings,v?.model]){const model=x?.model?.model||x?.model;if(typeof x?.provider==='string'&&typeof model==='string')return {provider:x.provider,model}}}
async function route(ctx,exec){
 const session=exec.agent.session,svc=k=>exec.agent.ctx?.get?.(k)||ctx.get?.(k)
 let r;try{const st=svc('sessionProjections')?.stateOf(session,'modelSelection');r=selection(st?.pending)||selection(st)}catch{}
 if(!r){const s=await svc('sessionController')?.inspect?.(session.id);r=selection(s?.modelSelection)||selection(s)}
 need(r,'会话模型未确定，请由当前看图模型按 maple-ai 技能处理');return r
}
async function runEngine(job,image,python,signal){
 let stdout;try{({stdout}=await run(python,['-I','-B',join(root,'skill.py'),job,image],{signal,windowsHide:true,timeout:240000,maxBuffer:1048576,cwd:root}))}
 catch(e){if(e.stdout?.trim().startsWith('{'))throw Error(JSON.parse(e.stdout).reason);throw e}
 const reply=JSON.parse(stdout);need(reply.ok,reply.reason);return reply
}
let busy=false
export async function pipeline(ctx,exec,args,config){
 const session=exec.agent.session,dir=session.header.cwd;need(isAbsolute(dir),'未知工作区');const cwd=await realpath(dir)
 need(!isAbsolute(args.image)&&!args.image.includes(':'),'只接受工作区内相对路径');const image=await realpath(resolve(cwd,args.image)),rel=relative(cwd,image)
 need(rel&&!isAbsolute(rel)&&!rel.split(sep).includes('..'),'图片不在工作区');const mediaType=types[extname(image).toLowerCase()],st=await stat(image)
 need(mediaType&&st.isFile()&&st.size<=20*1024**2,'仅接受20MB以内 PNG/JPEG/WebP')
 const signal=exec.signal,model=await route(ctx,exec);const info=await ctx.llm.resolveModelInfo(model.provider,model.model,signal)
 need(info?.inputModalities?.includes('image'),'未确认当前模型支持图片，使用 maple-ai 技能')
 need(isAbsolute(config.python),'需配置本机 Python 绝对路径')
 const data=await readFile(image);need(data.length===st.size,'输入已变化')
 const valid=mediaType==='image/png'?data.subarray(0,8).toString('hex')==='89504e470d0a1a0a':mediaType==='image/jpeg'?data.subarray(0,3).toString('hex')==='ffd8ff':data.toString('ascii',0,4)==='RIFF'&&data.toString('ascii',8,12)==='WEBP'
 need(valid,'文件签名与图片类型不符')
 const source=await ctx.attachments.saveImage({data,mediaType,name:basename(image)})
 const {width:w,height:h}=source.originalDimensions||source;need(w>0&&h>0&&w*h<=40000000,'图片尺寸异常')
 const job=await mkdtemp(join(cwd,'Maple-AI-')),system=await readFile(join(root,'PROMPT.md'),'utf8')
 const ask=async(prompt,proof)=>{
  signal?.throwIfAborted();const content=[{type:'text',text:'画板 '+w+'×'+h+'。'+prompt},{type:'image',attachment:source}]
  if(proof)content.push({type:'image',attachment:proof});let text=''
  for await(const c of ctx.llm.stream({...model,sessionId:String(session.id),system,messages:[{role:'user',content}],signal})){
    if(c.type==='text-delta')text+=c.text||c.delta||''
    if(c.type==='error'||c.type==='failure'||c.failure)throw Error('视觉请求失败')
    need(text.length<800000,'模型输出过长')
  }
  return parse(text)
 }
 const inv=await ask('INVENTORY');need(Array.isArray(inv.labels)&&inv.labels.length&&Array.isArray(inv.groups)&&inv.groups.length&&Array.isArray(inv.notes),'未提取到可编辑 UI 清单')
 await save(join(job,'inventory.json'),inv)
 let feedback='',candidate=null
 for(let i=1;i<=3;i++){
  const folder=join(job,'v'+i);await mkdir(folder);await save(join(folder,'inventory.json'),inv)
  let result
  try{
   const draw=await ask('DRAW 生成完整对象。清单：'+JSON.stringify(inv)+'。'+feedback)
   const plan={w,h,source:'Maple UI',background:inv.background,required:inv.groups,notes:[...inv.notes,...(draw.notes||[])],sections:draw.sections}
   await save(join(folder,'plan.json'),plan);result=await runEngine(folder,image,config.python,signal)
  }catch(e){signal?.throwIfAborted();feedback='上一版错误，保持清单不变、修正后重新输出：'+String(e.message).slice(0,1200);await save(join(folder,'failure.json'),{feedback});if(/COM|服务器|Illustrator|pywin|ENOENT|超时|视觉请求失败|21474/i.test(feedback))break;continue}
  candidate={...result,job:folder,reviewed:false,model};signal?.throwIfAborted()
  try{
    const proof=await ctx.attachments.saveImage({data:await readFile(join(folder,'result_full.png')),mediaType:'image/png',name:'proof.png'})
    const review=await ask('REVIEW 第一张是参考，第二张是重开图。',proof);need(typeof review.fix==='boolean'&&Array.isArray(review.differences),'复核格式错误');await save(join(folder,'review.json'),review)
    candidate.review=review;candidate.reviewed=true;if(!review.fix)break;feedback='按第一张参考重画，修订：'+JSON.stringify(review.differences).slice(0,1600)
  }catch(e){signal?.throwIfAborted();candidate.reviewError=String(e.message);break}
 }
 need(candidate,'未出图：'+feedback+' 任务目录 '+job);await save(join(job,'result.json'),candidate);return candidate
}
export function apply(ctx,config={}){
 ctx.effect(()=>ctx.tools.register({name:'maple_image_to_ai',description:'枫页：仅在用户明确要求参考图转可编辑 Illustrator .ai 时调用。只填工作区图片路径，当前会话视觉模型读取并重制，调用本地 Illustrator。返回实际文件和差异；如缺视觉接口改用 maple-ai 技能。',timeoutMs:1200000,
 parameters:{type:'object',properties:{image:{type:'string',description:'用户指定的 PNG/JPEG/WebP 相对路径'}},required:['image'],additionalProperties:false},output:{schema:{type:'object',properties:{text:{type:'string'}},required:['text']},render:(_,v)=>[{type:'text',text:v.text}]},
 async execute(args,exec){need(!busy,'Illustrator 正在制作另一页');busy=true;try{return {text:JSON.stringify(await pipeline(ctx,exec,args,config))}}finally{busy=false}}
 }))
}
