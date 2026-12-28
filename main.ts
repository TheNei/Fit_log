import {useAgent} from './agent'
import {reactive} from 'vue'
import {createApp,ref,computed,onMounted,watch} from 'vue/dist/vue.esm-bundler.js'
import * as charts from 'echarts/core'
import {BarChart} from 'echarts/charts'
import {GridComponent,LegendComponent,TooltipComponent} from 'echarts/components'
import {CanvasRenderer} from 'echarts/renderers'
import './style.css'
charts.use([BarChart,GridComponent,LegendComponent,TooltipComponent,CanvasRenderer])
type Row={agent?:{assumptions:string},kcal?:number,nutritionSource?:string,calculation?:{items:Record<string,any>[],unmatched:string[],kcal?:number},weightKg?:number,rawWeight?:number,measurements?:Record<string,number>,date:string,protein?:number,fat?:number,carbs?:number,training?:string,notes:string[],remark?:string}
const keys=['protein','fat','carbs'] as const
const names=['摄入热量','蛋白质','脂肪','碳水']
const colors=['#193633','#218e7c','#ed9654','#7185df']
function offset(day:string,n:number){
 return new Date(Date.parse(day)+86400000*n).toISOString().slice(0,10)
}
createApp({setup(){
 const theme=ref(localStorage.getItem('fitlog-theme')||'auto')
 const systemDark=matchMedia('(prefers-color-scheme: dark)')
 const rows=ref<Row[]>([]),day=ref(new Date().toLocaleDateString('sv-SE')),span=ref(3),plot=ref(),error=ref('')
 const start=computed(()=>day.value?offset(day.value,1-span.value):'')
 const find=(d:string)=>rows.value.find(r=>r.date===d)
 const current=computed(()=>find(day.value))
 const values=computed(()=>{
 const [p,f,c]=keys.map(k=>current.value?.[k])
 return [current.value?.kcal ?? (p==null||f==null||c==null?null:Math.round(4*p+9*f+4*c)),p,f,c]
 })
 const shift=(n:number)=>{day.value=day.value?offset(day.value,n):rows.value.at(-1)?.date||''}
 const signed=ref(false),ready=ref(false),setup=ref(false),busy=ref(false)
 const password=ref(''),confirmPassword=ref(''),backup=ref<any>(null)
 const editor=ref<HTMLDialogElement>(),form=ref<any>({}),editing=ref(false),formError=ref('')
 const modelAgent=useAgent(api,day,find,reload)
 function reset(){
   modelAgent.panel.value?.close()
   modelAgent.clear()
   signed.value=false
   editor.value?.close()
   form.value={}
   rows.value=[]
   backup.value=null
   password.value=confirmPassword.value=''
 }
 async function api(path:string,method='GET',payload?:unknown){
   const res=await fetch('/api/'+path,{method,cache:'no-store',
     headers:{'Content-Type':'application/json','X-FitLog':'1'},
     body:payload?JSON.stringify(payload):undefined})
   if(res.status===401 && signed.value){ reset(); error.value='请重新登录' }
   const data=await res.json()
   if(!res.ok)throw Error(typeof data.detail==='string'?data.detail:'请检查日期及数值范围')
   return data
 }
 async function reload(date?:string){
   const records=await api('records')
   if(!signed.value)return
   rows.value=records
   day.value=date||records.at(-1)?.date||day.value
   backup.value=await api('backups')
 }
 async function checkSession(){
   if(!signed.value)return
   try{if(!(await api('session')).signed)reset()}catch{reset();error.value='服务连接中断，请刷新'}
 }
 async function init(){
   try{
     const state=await api('session')
     setup.value=state.setup
     signed.value=state.signed
     if(signed.value)await reload()
   }catch{error.value='请运行 start.cmd 后刷新页面。'}
   finally{ready.value=true}
 }
 async function login(){
   if(busy.value)return
   if(setup.value && password.value!==confirmPassword.value){error.value='两次密码不一致';return}
   busy.value=true
   error.value=''
   try{
     await api(setup.value?'setup':'login','POST',{password:password.value})
     setup.value=false
     signed.value=true
     await reload()
   }catch(e){error.value=(e as Error).message}
   finally{busy.value=false;password.value=confirmPassword.value=''}
 }
 async function logout(){
   try{await api('logout','POST');error.value=''}
   catch{error.value='退出未确认，请检查本地服务'}
   finally{reset()}
 }
 function edit(existing:boolean){
   editing.value=existing
   formError.value=''
   const r:any=existing?current.value:null
   form.value={date:existing||!current.value?day.value:new Date().toLocaleDateString('sv-SE'),
     notes:r?.notes.join('\n')||'',training:r?.training||'',remark:r?.remark||'',
     weightKg:r?.weightKg??'',protein:r?.protein??'',fat:r?.fat??'',carbs:r?.carbs??''}
   editor.value?.showModal()
 }
 async function save(){
   if(busy.value)return
   busy.value=true
   formError.value=''
   try{
     const {date,...payload}=form.value
     for(const key of [...keys,'weightKg'])if(payload[key]==='')payload[key]=null
     payload.notes=payload.notes.split('\n')
     await api('records/'+date,editing.value?'PUT':'POST',payload)
     editor.value?.close()
     await reload(date)
   }catch(e){formError.value=error.value=(e as Error).message}
   finally{busy.value=false;if(!editor.value?.open && signed.value)error.value=formError.value}
 }
 async function remove(){
   const date=day.value
   if(busy.value||!confirm('删除 '+date+' 的全部记录？原笔记保留，以后导入会跳过该日。'))return
   busy.value=true
   try{await api('records/'+date,'DELETE');await reload(date);error.value=''}
   catch(e){error.value=(e as Error).message}
   finally{busy.value=false}
 }

 onMounted(async()=>{
 await init()
 if(!signed.value){
   await new Promise<void>(resolve=>{
     const stop=watch(signed,ok=>{if(ok){stop();resolve()}},{flush:'post'})
   })
 }
 const chart=charts.init(plot.value)
 let dates:string[]=[]
 chart.on('click',e=>{if(e.componentType==='series')day.value=dates[e.dataIndex]})
 type Hit={seriesIndex:number,dataIndex:number}
 let active:Hit|undefined
 function selectBar(next?:Hit){
   if(active?.seriesIndex===next?.seriesIndex && active?.dataIndex===next?.dataIndex)return
   if(active) chart.dispatchAction({type:'downplay',...active})
   active=next
   if(next){
     chart.dispatchAction({type:'highlight',...next})
     chart.dispatchAction({type:'showTip',...next})
   }else chart.dispatchAction({type:'hideTip'})
 }
 function snap({offsetX:x,offsetY:y}:{offsetX:number,offsetY:number}){
   let nearest:Hit|undefined
   let distance=12
   // Measure distance to visible rectangles, including gaps between neighboring bars.
   const model=chart.getModel()
   model.eachSeries(series=>{
     const data=series.getData()
     for(let i=0;i<data.count();i++){
       const rect=data.getItemLayout(i)
       if(!rect || !data.hasValue(i))continue
       const left=rect.x, right=left+rect.width
       const top=Math.min(rect.y,rect.y+rect.height)
       const bottom=Math.max(rect.y,rect.y+rect.height)
       const d=Math.hypot(Math.max(left-x,0,x-right),Math.max(top-y,0,y-bottom))
       if(d<distance){
         nearest={seriesIndex:series.seriesIndex,dataIndex:i}
         distance=d
       }
     }
   })
   selectBar(nearest)
 }
 chart.getZr().on('mousemove',snap)
 chart.getZr().on('globalout',()=>selectBar())
 chart.on('legendselectchanged',()=>selectBar())
 function draw(){
 selectBar()
 if(!day.value){chart.clear();return}
 dates=Array.from({length:span.value},(_,i)=>offset(start.value,i))
 const style=getComputedStyle(plot.value)
 const ink=style.color
 const surface=style.getPropertyValue('--surface').trim()
 const muted=style.getPropertyValue('--muted').trim()
 const line=style.getPropertyValue('--line').trim()
 chart.setOption({backgroundColor:surface,color:colors.slice(1),legend:{textStyle:{color:ink},inactiveColor:muted,top:12,icon:'circle',itemWidth:10,itemGap:22},
 tooltip:{backgroundColor:surface,borderColor:line,textStyle:{color:ink},trigger:'item',triggerOn:'none',confine:true,transitionDuration:0,hideDelay:0,
 formatter:(p:any)=>dates[p.dataIndex]+'<br>'+p.marker+p.seriesName+' <b>'+p.value+' g</b>'+
 (find(dates[p.dataIndex])?.nutritionSource?.endsWith('小计')?' · 小计':'')},
 grid:{top:70,left:39,right:12,bottom:32},
 xAxis:{type:'category',data:dates.map(d=>d.slice(5)),axisTick:{show:false},axisLine:{show:false},axisLabel:{color:muted,margin:15}},
 yAxis:{type:'value',axisLabel:{color:muted},splitLine:{lineStyle:{color:line,type:'dashed'}}},
 series:keys.map((key,i)=>({type:'bar',name:names[i+1],emphasis:{focus:'self',itemStyle:{opacity:1,borderWidth:1,borderColor:ink}},blur:{itemStyle:{opacity:0.38}},barMaxWidth:42,barGap:'22%',itemStyle:{borderRadius:[5,5,0,0]},
 label:{show:span.value===3&&plot.value.clientWidth>370,position:'top',
 color:ink,backgroundColor:surface,textBorderWidth:0,textShadowBlur:0,
 fontWeight:600,fontSize:13,padding:[2,3],borderRadius:3,distance:3},
 data:dates.map(d=>{
 const r=find(d)
 return r?.nutritionSource?.endsWith('小计') ? {value:r[key],itemStyle:{opacity:0.66}} : r?.[key]??null
 })}))})
 }
 function syncTheme(){
   document.documentElement.dataset.theme=theme.value==='auto'
     ? (systemDark.matches?'dark':'light') : theme.value
   draw()
 }
 systemDark.addEventListener('change',syncTheme)
 watch(theme,mode=>{
   localStorage.setItem('fitlog-theme',mode)
   syncTheme()
 })
 syncTheme()
 new ResizeObserver(()=>{chart.resize();draw()}).observe(plot.value)
 watch([day,span,rows],draw)
 window.addEventListener('focus',checkSession)
 setInterval(checkSession,60000)
 })
 return {agent:reactive(modelAgent),agentPanel:modelAgent.panel,signed,setup,ready,password,confirmPassword,login,logout,busy,editor,form,edit,save,remove,backup,editing,formError,theme,plot,span,day,start,names,colors,current,values,shift,error,targets:['','180–200','70–80','250–270'],limits:[0,200,80,270]}
}}).mount('#app')
