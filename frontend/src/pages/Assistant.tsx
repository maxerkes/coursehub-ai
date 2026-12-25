import { useEffect, useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import Markdown from 'react-markdown'
import gfm from 'remark-gfm'
import { ArrowUp, LoaderCircle, Plus, ReceiptText, Sparkles } from 'lucide-react'
import { api, type Card, type Mode } from '@/lib/api'
import { Inspector, Sources } from '@/components/Inspector'
import { Failure, Loading, PageTitle } from '@/components/common'
import { Button } from '@/components/ui/button'

function Refund({card,deadline,busy,resolve}:{card:Card;deadline:number;busy:boolean;resolve:(action:'confirm'|'cancel')=>void}){
  const [now,setNow]=useState(Date.now)
  const seconds=Math.max(0,Math.ceil((deadline-now)/1000))
  const expired=seconds===0
  useEffect(()=>{
    if(expired)return
    const id=setInterval(()=>setNow(Date.now()),500)
    return ()=>clearInterval(id)
  },[expired])
  return <section className="refund-box">
    <h3 className="flex items-center gap-2"><ReceiptText size={18}/>Возврат · {card.order_id}</h3>
    <h2>{card.amount.toLocaleString('ru')} ₽</h2>
    {expired?<p>Срок подтверждения истёк. Запросите возврат заново.</p>:<>
      <p>Деньги ещё не возвращены. Осталось {seconds} с.</p>
      <div className="flex flex-wrap gap-2">
        <Button disabled={busy} onClick={()=>resolve('confirm')}>Подтвердить возврат</Button>
        <Button disabled={busy} variant="outline" onClick={()=>resolve('cancel')}>Отменить</Button>
      </div>
    </>}
  </section>
}

type Action={message:string}|{mode:Mode}|{id:string;action:'confirm'|'cancel'}
const resolutions:Record<string,string>={confirmed:'Возврат подтверждён',cancelled:'Возврат отменён',invalid:'Проверьте статус заказа'}

export default function Assistant({draft}:{draft:string}){
  const client=useQueryClient()
  const [input,setInput]=useState(draft)
  const log=useRef<HTMLDivElement>(null)
  const q=useQuery({queryKey:['conversation'],queryFn:api.conversation,gcTime:0,staleTime:0})
  const op=useMutation({
    mutationFn:(a:Action)=>'message' in a?api.chat(a.message):'mode' in a?api.reset(a.mode):api.resolve(a.id,a.action),
    onSuccess:(_,a)=>{if(!('action' in a))setInput('')},
    onSettled:async()=>{
      await Promise.all(['conversation','session','me'].map(key=>client.invalidateQueries({queryKey:[key]})))
    }
  })
  const data=q.data
  const busy=op.isPending
  const last=data?.turns.at(-1)
  useEffect(()=>{
    if(log.current)log.current.scrollTop=log.current.scrollHeight
  },[last,busy,data?.confirmation])
  if(q.isPending)return <Loading/>
  if(q.isError)return <Failure error={q.error} retry={q.refetch}/>
  if(!data)return null
  const card=data.confirmation
  function reset(mode:Mode){
    if(!last||window.confirm('Очистить историю и сбросить ожидающие подтверждения?'))op.mutate({mode})
  }
  function send(){
    if(!busy&&input.trim())op.mutate({message:input.trim()})
  }
  return <div className="assistant">
    <PageTitle title="AI-ассистент">
      <div className="flex flex-wrap gap-2">
        <select aria-label="Режим диалога" disabled={busy} value={data.mode} onChange={e=>reset(e.target.value as Mode)}>
          <option value="full_context">full_context</option><option value="rag">rag</option>
        </select>
        <Button variant="outline" disabled={busy} onClick={()=>reset(data.mode)}><Plus/>Новый диалог</Button>
      </div>
    </PageTitle>
    <div className="panel chat">
      <div className="thread" ref={log} role="log">
        {!last&&!busy&&<div className="welcome">
          <span className="badge-icon"><Sparkles/></span><h2>Чем помочь?</h2>
          <p>Подберу курс, проверю заказ или помогу с возвратом.</p>
          <div className="flex flex-wrap justify-center gap-2">
            {['Какие курсы по SQL есть?','Покажи мои заказы','Как получить сертификат?'].map(s=>
              <Button key={s} size="sm" variant="outline" onClick={()=>setInput(s)}>{s}</Button>)}
          </div>
        </div>}
        {data.turns.map(t=><article key={t.trace.run_id}>
          <div className="bubble">{t.question}</div>
          <strong className="flex items-center gap-2 text-accent"><Sparkles size={16}/>CourseHub AI</strong>
          <div className="markdown" role={t.status==='error'||t.status==='limit'?'alert':undefined}>
            {t.status==='limit'&&<b>Достигнут лимит · {t.trace.finish_reason}</b>}
            {t.trace.finish_reason==='llm_timeout'&&<b>Модель не ответила вовремя.</b>}
            <Markdown remarkPlugins={[gfm]} skipHtml disallowedElements={['img']}>
              {t.answer.replace(/<think>[\s\S]*?(?:<\/think>|$)/gi,'')}
            </Markdown>
          </div>
          <Sources items={t.sources}/>
          <Inspector trace={t.trace}/>
          {t.card_id&&card?.id!==t.card_id&&<strong>{resolutions[t.resolution??'']??'Срок истёк или карточка заменена'}</strong>}
        </article>)}
        {card&&<Refund key={card.id} card={card} deadline={data.deadline} busy={busy} resolve={action=>op.mutate({id:card.id,action})}/>}
        {busy&&<div role="status" className="flex gap-2 items-center text-accent"><LoaderCircle className="animate-spin" size={18}/>Выполняю запрос…</div>}
      </div>
      {op.error&&<p className="problem px-5" role="alert">{op.error.message} Перед повтором проверьте заказы.</p>}
      <form className="composer" onSubmit={e=>{e.preventDefault();send()}}>
        <textarea rows={2} maxLength={4000} aria-label="Сообщение" placeholder="Напишите вопрос…" value={input} disabled={busy}
          onChange={e=>setInput(e.target.value)} onKeyDown={e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.nativeEvent.isComposing){e.preventDefault();send()}}}/>
        <Button size="icon" aria-label="Отправить" disabled={busy||!input.trim()}><ArrowUp/></Button>
      </form>
    </div>
    <p className="hint mt-3 text-center">Enter отправляет сообщение · Shift + Enter добавляет строку</p>
  </div>
}
