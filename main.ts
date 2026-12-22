import {createApp,ref,computed,onMounted,watch} from 'vue/dist/vue.esm-bundler.js'
import * as charts from 'echarts/core'
import {BarChart} from 'echarts/charts'
import {GridComponent,LegendComponent,TooltipComponent} from 'echarts/components'
import {CanvasRenderer} from 'echarts/renderers'
import './style.css'
charts.use([BarChart,GridComponent,LegendComponent,TooltipComponent,CanvasRenderer])
type Row={date:string,protein?:number,fat?:number,carbs?:number,training?:string,notes:string[],remark?:string}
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
 return [p==null||f==null||c==null?null:Math.round(4*p+9*f+4*c),p,f,c]
 })
 const shift=(n:number)=>{day.value=day.value?offset(day.value,n):rows.value.at(-1)?.date||''}
 onMounted(async()=>{
 const chart=charts.init(plot.value)
 let dates:string[]=[]
 chart.on('click',e=>{if(e.componentType==='series')day.value=dates[e.dataIndex]})
 function draw(){
 if(!day.value){chart.clear();return}
 dates=Array.from({length:span.value},(_,i)=>offset(start.value,i))
 const style=getComputedStyle(plot.value)
 const ink=style.color
 const surface=style.getPropertyValue('--surface').trim()
 const muted=style.getPropertyValue('--muted').trim()
 const line=style.getPropertyValue('--line').trim()
 chart.setOption({backgroundColor:surface,color:colors.slice(1),legend:{textStyle:{color:ink},inactiveColor:muted,top:12,icon:'circle',itemWidth:10,itemGap:22},
 tooltip:{backgroundColor:surface,borderColor:line,textStyle:{color:ink},trigger:'axis',confine:true,valueFormatter:(v:number)=>v==null?'未记录':v+' g'},
 grid:{top:70,left:39,right:12,bottom:32},
 xAxis:{type:'category',data:dates.map(d=>d.slice(5)),axisTick:{show:false},axisLine:{show:false},axisLabel:{color:muted,margin:15}},
 yAxis:{type:'value',axisLabel:{color:muted},splitLine:{lineStyle:{color:line,type:'dashed'}}},
 series:keys.map((key,i)=>({type:'bar',name:names[i+1],barMaxWidth:42,barGap:'22%',itemStyle:{borderRadius:[5,5,0,0]},
 label:{show:span.value===3&&plot.value.clientWidth>370,position:'top',
 color:ink,backgroundColor:surface,textBorderWidth:0,textShadowBlur:0,
 fontWeight:600,fontSize:13,padding:[2,3],borderRadius:3,distance:3},
 data:dates.map(d=>find(d)?.[key]??null)}))})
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
 try{
 const response=await fetch('/records.json',{cache:'no-store'})
 const data:Row[]=await response.json()
 rows.value=data.sort((a,b)=>a.date.localeCompare(b.date))
 day.value=rows.value.at(-1)?.date||day.value
 }catch{error.value='读取失败，请检查 public/records.json 后刷新页面。'}
 })
 return {theme,plot,span,day,start,names,colors,current,values,shift,error,targets:['','180–200','70–80','250–270'],limits:[0,200,80,270]}
}}).mount('#app')
