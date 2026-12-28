import {ref,computed} from 'vue'

export function useAgent(api:any,day:any,find:any,reload:any){
 const panel=ref<HTMLDialogElement>()
 const range=ref(1),text=ref(''),reply=ref(''),notice=ref(''),pending=ref(false)
 const entries=ref<any[]>([]),preview=ref<any[]>([])
 const fields=['kcal','protein','fat','carbs']
 const old=(d:string)=>{
   const r=find(d)
   if(!r)return '无'
   const kcal=r.kcal??([r.protein,r.fat,r.carbs].every(Number.isFinite)?Math.round(4*r.protein+9*r.fat+4*r.carbs):'—')
   return [kcal,r.protein??'—',r.fat??'—',r.carbs??'—'].join(' / ')
 }
 const taskName=computed(()=>entries.value.length?entries.value[0].date+' 至 '+entries.value.at(-1).date+' · '+entries.value.length+' 天':'')
 function clear(){
   text.value=reply.value=notice.value=''
   entries.value=[]
   preview.value=[]
 }
 async function generate(){
   clear()
   pending.value=true
   try{
     const task=await api('agent/task?end='+day.value+'&days='+range.value)
     entries.value=task.entries
     text.value=task.prompt+JSON.stringify(task.entries)
   }catch(e){notice.value=(e as Error).message}
   finally{pending.value=false}
 }
 function open(){
   range.value=1
   panel.value?.showModal()
   generate()
 }
 async function copy(){
   try{await navigator.clipboard.writeText(text.value);notice.value='已复制，可粘贴到你选择的 Agent。'}
   catch{notice.value='浏览器未允许复制，请选中任务文本手动复制。'}
 }
 function download(){
   const link=document.createElement('a')
   link.href=URL.createObjectURL(new Blob([text.value],{type:'text/plain;charset=utf-8'}))
   link.download='FitLog-'+day.value+'-'+range.value+'d.txt'
   link.click()
   setTimeout(()=>URL.revokeObjectURL(link.href),1000)
 }
 function check(){
   preview.value=[]
   notice.value=''
   try{
     const list=JSON.parse(reply.value.trim().replace(/^```(?:json)?\s*|\s*```$/gi,''))
     if(!Array.isArray(list)||!list.length||list.length>30)throw Error('请返回 1 至 30 天的 JSON 数组')
     const dates=new Set()
     for(const r of list){
       if(!r||!entries.value.some(e=>r.date===e.date&&r.revision===e.revision))throw Error('日期或版本与当前导出任务不符，请选择原日期范围并核对 revision。')
       if(dates.has(r.date))throw Error('日期重复 '+r.date)
       dates.add(r.date)
       if(!fields.every(k=>Number.isFinite(r[k])&&r[k]>=0&&r[k]<=(k==='kcal'?30000:5000)))throw Error(r.date+' 需要填写四个非负数字，不带单位。')
       if(!['partial','full'].includes(r.coverage)||typeof r.assumptions!=='string'||!r.assumptions.trim()||r.assumptions.length>2000)throw Error(r.date+' 请检查 coverage 和 assumptions。')
       if(Object.keys(r).some(k=>![...fields,'date','revision','coverage','assumptions'].includes(k)))throw Error('含有额外字段，请按导出格式返回。')
     }
     preview.value=list
   }catch(e){notice.value=e instanceof SyntaxError?'无法解析 JSON，请检查括号、引号和逗号。':(e as Error).message}
 }
 async function save(){
   pending.value=true
   try{
     const date=preview.value[0].date
     await api('agent/import','POST',preview.value)
     panel.value?.close()
     clear()
     await reload(date)
   }catch(e){notice.value=(e as Error).message}
   finally{pending.value=false}
 }
 return {panel,range,text,reply,notice,pending,preview,old,taskName,generate,open,copy,download,check,save,clear}
}
