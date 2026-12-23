import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { Award, CalendarDays, MessageCircle, RotateCcw, SlidersHorizontal, ReceiptText } from 'lucide-react'
import { api, type Order, type OrderDetails } from '@/lib/api'
import { date,price } from '@/lib/utils'
import { CourseIcon } from '@/components/Art'
import { NoMatches, Loading, Failure, Progress, PageTitle } from '@/components/common'
import { Choice, Filters } from '@/components/Filters'
import { Button } from '@/components/ui/button'

const statuses={paid:'Оплачен',refunded:'Возвращён',cancelled:'Отменён'}
export function OrderStatus({order}:{order:Order}){
  return <span className={'status '+order.status}>{statuses[order.status]}</span>
}
function OrderItem({order,ask}:{order:OrderDetails;ask:(q:string)=>void}){
  const question = order.status==='refunded'?'Когда оформлен возврат по заказу '+order.id+'?':
    order.status==='cancelled'?'Что означает статус заказа '+order.id+'?':
    'Какой у меня прогресс по заказу '+order.id+' и могу ли я получить сертификат?'
  return <article className="panel order">
    <div className="order-top">
      <CourseIcon id={order.course_id}/>
      <div className="grow"><p className="text-xs mb-1">Заказ {order.id}</p><h3>{order.title}</h3></div>
      <OrderStatus order={order}/>
    </div>
    <div className="order-details">
      <div><p>{order.status==='cancelled'?'Дата заказа':'Дата оплаты'}</p><span className="flex items-center gap-2"><CalendarDays size={15}/>{date(order.created_at,false)}</span></div>
      <div><p>Оплачено</p>{order.status==='cancelled'?'Нет оплаты':price(order.amount)}</div>
      <div><p>Прогресс</p><Progress value={order.progress_pct}/></div>
      <Button size="sm" variant="outline" onClick={()=>ask(question)}><MessageCircle/>Спросить AI</Button>
    </div>
    {order.certificate_date&&<p className="note"><Award size={16}/>Сертификат выдан {date(order.certificate_date,false)}</p>}
    {order.refund&&<p className="note"><RotateCcw size={16}/>Возврат {price(order.refund.amount)} оформлен {date(order.refund.created_at,false)}</p>}
  </article>
}

export function Orders({owner,ask}:{owner:string;ask:(q:string)=>void}){
  const [query,setQuery]=useState('')
  const [filter,setFilter]=useState('all')
  const q=useQuery({queryKey:['me',owner,'orders'],queryFn:({signal})=>api.orders(signal)})
  const orders=(q.data??[]).filter(o=>(filter==='all'||filter===o.status)&&(o.id+' '+o.title).toLowerCase().includes(query.trim().toLowerCase()))
  return <>
    <PageTitle title="Мои заказы"/>
    <Filters query={query} change={setQuery} placeholder="Номер заказа или название курса">
      <Choice label="Статус заказа" options={{all:'Все статусы',...statuses}} value={filter} change={setFilter} icon={<SlidersHorizontal/>}/>
    </Filters>
    {q.isPending?<Loading/>:q.isError?<Failure error={q.error} retry={q.refetch}/>:!q.data.length?
      <section className="empty"><ReceiptText/><h3>У вас пока нет заказов</h3><Link className="text-link" to="/courses">Посмотреть курсы</Link></section>:
      !orders.length?<NoMatches reset={()=>{setFilter('all');setQuery('')}}/>:
        <section className="grid gap-4">{orders.map(o=><OrderItem order={o} ask={ask} key={o.id}/>)}</section>}
  </>
}
