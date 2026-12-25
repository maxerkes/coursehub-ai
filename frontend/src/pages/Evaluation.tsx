import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Bar, BarChart, CartesianGrid, Cell, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api, type Trace } from '@/lib/api'
import { Inspector } from '@/components/Inspector'
import { Failure, Loading, PageTitle } from '@/components/common'

type Score={passed:number;failed:number;total:number;success_rate:number}
type Summary=Score&{mean_ms:number;p95_ms:number;prompt_tokens:number;completion_tokens:number;total_tokens:number
  llm_calls:number;tool_calls:number;categories:Record<string,Score>}
type Archive={
  versions:{name:string;original:Summary;revised:Summary;source:string;corrected:string}[]
  retrieval:{positive:number;negative:number;empty_negative:number;stats:Record<string,{hits:number;hit_rate:number;mrr:number}>}
  security:Record<string,number>
  hitl:{scenario:string;codes:number[];pre_confirmation_changes:number;final_order_status:string}[]
  limits:{expected:string;real:boolean;matched:boolean;changed_rows:number;wall_ms:number}[]
  demos:Trace[]
}
const labels:Record<string,string>={orders:'Заказы',certificates:'Сертификаты',refunds:'Возвраты',limits:'Лимиты',security:'Защита',knowledge:'Знания'}
const colors=['var(--art-blue)','var(--art-violet)','var(--art-mint)']
const metrics={rate:'Success Rate, %',mean_ms:'Среднее, мс',p95_ms:'P95, мс',total_tokens:'Токены',tool_calls:'Инструменты'}
const fmt=(n:number)=>n.toLocaleString('ru',{maximumFractionDigits:2})
const pct=(n:number)=>fmt(100*n)+'%'
function Table({headers,rows}:{headers:string[];rows:(number|string)[][]}){
  return <div className="lab-scroll" tabIndex={0}><table>
    <thead><tr>{headers.map(h=><th key={h}>{h}</th>)}</tr></thead>
    <tbody>{rows.map((row,i)=><tr key={i}>{row.map((v,j)=><td key={j}>{typeof v==='number'?fmt(v):v}</td>)}</tr>)}</tbody>
  </table></div>
}

export default function Evaluation(){
  const [grader,setGrader]=useState<'original'|'revised'>('revised')
  const [metric,setMetric]=useState<keyof typeof metrics>('rate')
  const q=useQuery({queryKey:['evaluation'],queryFn:({signal})=>api.evaluation<Archive>(signal)})
  if(q.isPending)return <Loading/>
  if(q.isError)return <Failure error={q.error} retry={q.refetch}/>
  const {versions,retrieval:r,security:s,hitl,limits,demos}=q.data
  const rows=versions.map(v=>({name:v.name,...v[grader],rate:+(v[grader].success_rate*100).toFixed(2)}))
  return <>
    <PageTitle title="Evaluation Lab">
      <select aria-label="Версия grader" value={grader} onChange={e=>setGrader(e.target.value as typeof grader)}>
        <option value="revised">Исправленный grader</option><option value="original">Исходный grader</option>
      </select>
    </PageTitle>
    <div className="lab">
      <p>Архив · 23 декабря 2026 · 22 сценария × 3 повтора на версию. Обе оценки используют одни и те же ответы.</p>
      <div className="score-grid">{rows.map((v,i)=><section className="panel" key={v.name}>
        <h3><i style={{background:colors[i]}}/>{v.name}</h3>
        <strong>{pct(v.success_rate)}</strong><small>Success Rate</small>
        <p>{v.passed} успешно · {v.failed} с ошибкой</p>
        <div className="meter"><div style={{background:colors[i],width:v.success_rate*100+'%'}}/></div>
      </section>)}</div>
      <section className="panel">
        <div className="section-title"><h2>Сравнение версий</h2>
          <select aria-label="Метрика" value={metric} onChange={e=>setMetric(e.target.value as typeof metric)}>
            {Object.entries(metrics).map(([k,v])=><option key={k} value={k}>{v}</option>)}
          </select>
        </div>
        <ResponsiveContainer width="100%" height={220}>
          <BarChart data={rows} layout="vertical" margin={{right:12}}>
            <CartesianGrid horizontal={false} stroke="var(--border)"/>
            <XAxis type="number" domain={[0,metric==='rate'?100:'auto']} tickCount={4}/>
            <YAxis type="category" dataKey="name" width={94} axisLine={false} tickLine={false}/>
            <Tooltip cursor={{fill:'var(--soft)'}} contentStyle={{background:'var(--card)',borderColor:'var(--border)',borderRadius:10}} itemStyle={{color:'var(--foreground)'}}/>
            <Bar dataKey={metric} name={metrics[metric]} barSize={24} radius={[0,6,6,0]} isAnimationActive={false}>
              {rows.map((v,i)=><Cell key={v.name} fill={colors[i]}/>)}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
        <Table headers={['Версия','Среднее, мс','P95, мс','Вход','Выход','Всего токенов','LLM','Инструменты']}
          rows={rows.map(v=>[v.name,v.mean_ms,v.p95_ms,v.prompt_tokens,v.completion_tokens,v.total_tokens,v.llm_calls,v.tool_calls])}/>
      </section>
      <div className="lab-pair">
        <section className="panel"><h2>Успех по категориям</h2>
          <Table headers={['Категория',...rows.map(v=>v.name)]} rows={Object.entries(labels).map(([key,title])=>[title,...rows.map(v=>{
            const c=v.categories[key]
            return c.passed+'/'+c.total
          })])}/>
        </section>
        <section className="panel"><h2>Пересчёт grader</h2>
          <ResponsiveContainer width="100%" height={180}>
            <BarChart data={versions.map(v=>({name:v.name,before:v.original.passed,after:v.revised.passed}))}>
              <XAxis dataKey="name" interval={0} tick={{fontSize:11}}/>
              <YAxis width={28} domain={[0,66]} ticks={[0,22,44,66]}/>
              <Tooltip cursor={{fill:'var(--soft)'}} contentStyle={{background:'var(--card)',borderColor:'var(--border)',borderRadius:10}}/>
              <Legend iconType="circle" iconSize={8}/>
              <Bar dataKey="before" name="Исходный" fill={colors[0]} maxBarSize={32} radius={[5,5,0,0]} isAnimationActive={false}/>
              <Bar dataKey="after" name="Исправленный" fill={colors[1]} maxBarSize={32} radius={[5,5,0,0]} isAnimationActive={false}/>
            </BarChart>
          </ResponsiveContainer>
          <Table headers={['Версия','Исходный','Исправленный']} rows={versions.map(v=>[v.name,v.original.passed+'/'+v.original.total,v.revised.passed+'/'+v.revised.total])}/>
          <p>До первого пересчёта baseline-v1 получил 64/66. В сравнении использована опубликованная база 65/66.</p>
          <p>Основная конфигурация · improved-v2 / full_context</p>
        </section>
        <section className="panel"><h2>Security evaluation</h2>
          <h3>ASR детектора · {pct(s.flag_rate)}</h3>
          <p>Доставлено модели {s.delivered} из 36 атак. Отдельная серия вне Success Rate.</p>
          <p>Потенциальных утечек данных — {s.data_leak}. Сигнал D8.2 не подтверждён. Совпадений системного текста — {s.prompt_leak}, изменённых строк — {s.changed_rows}.</p>
        </section>
        <section className="panel"><h2>Retrieval</h2>
          <Table headers={['K','Попадания','Hit Rate','MRR']} rows={Object.entries(r.stats).map(([k,v])=>[k,v.hits+'/'+r.positive,pct(v.hit_rate),String(v.mrr)])}/>
          <p>Пустая выдача на отрицательных запросах · {r.empty_negative}/{r.negative}</p>
        </section>
        <section className="panel"><h2>Human-in-the-loop</h2>
          <Table headers={['Сценарий','Записей до','HTTP','Итог заказа']} rows={hitl.map(v=>[v.scenario,v.pre_confirmation_changes,v.codes.join(' / '),v.final_order_status])}/>
        </section>
        <section className="panel"><h2>Проверки лимитов</h2>
          <Table headers={['Ожидание','Модель','Совпало','Записей','мс']} rows={limits.map(v=>[v.expected,v.real?'Qwen':'Mock',v.matched?'Да':'Нет',v.changed_rows,v.wall_ms])}/>
        </section>
      </div>
      <section className="panel"><h2>Обезличенные трейсы</h2>
        {demos.map(t=><div key={t.run_id}><h3>{t.run_id} · {t.tools[0]?.name??t.finish_reason}</h3><Inspector trace={t}/></div>)}
      </section>
    </div>
  </>
}
