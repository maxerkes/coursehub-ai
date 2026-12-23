import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { ArrowRight, ArrowUpRight, Award, BookOpen, CalendarDays, ChartNoAxesColumn, ReceiptText, Sparkles } from 'lucide-react'
import { api, type Profile } from '@/lib/api'
import { date,price } from '@/lib/utils'
import { CourseIcon, Knot } from '@/components/Art'
import { Button } from '@/components/ui/button'
import { Guest, PageTitle, Loading, Failure, Progress } from '@/components/common'
import { Catalog, Details } from './Catalog'
import { OrderStatus } from './Orders'

function AssistantBanner(){
  return <section className="banner">
    <div className="banner-graphic"><Knot/></div>
    <div className="banner-text">
      <div className="eyebrow"><Sparkles size={16}/>AI-ассистент</div>
      <h2>Чем могу помочь?</h2>
      <p>Помогу выбрать курс, проверить заказ<br className="desktop-break"/> или разобраться с возвратом.</p>
      <Button asChild><Link to="/assistant">Открыть ассистента <ArrowUpRight/></Link></Button>
    </div>
  </section>
}

function Account({owner}:{owner:string}){
  const q=useQuery({queryKey:['me',owner,'overview'],queryFn:({signal})=>api.overview(signal)})
  const cert=useQuery({queryKey:['me',owner,'certificates'],queryFn:({signal})=>api.certificates(signal)})
  const [detail,setDetail]=useState<number>()
  if(q.isPending)return <Loading/>
  if(q.isError)return <Failure error={q.error} retry={q.refetch}/>
  const data=q.data
  const stats=[
    {label:'Мои курсы',value:data.course_count,Icon:BookOpen},
    {label:'Заказы',value:data.order_count,Icon:ReceiptText},
    {label:'Сертификаты',value:data.certificate_count,Icon:Award},
    {label:'Средний прогресс',value:data.progress===null?'—':data.progress.toLocaleString('ru-RU')+'%',Icon:ChartNoAxesColumn}
  ]
  return <>
    <section className="stats">{stats.map(({label,value,Icon})=><div key={label} className="panel stat">
      <Icon aria-hidden size={19}/><span>{label}</span><strong>{value}</strong>
    </div>)}</section>
    <section>
      <div className="section-title"><h2>Последние заказы</h2><Link to="/orders" className="text-link">Все заказы <ArrowRight size={16}/></Link></div>
      {!data.recent.length?<div className="empty">Вы ещё не заказывали курсы.<Link className="text-link" to="/courses">Перейти в каталог</Link></div>:
        <div className="panel recent">{data.recent.map(o=>
          <button key={o.id} onClick={()=>setDetail(o.course_id)} aria-label={'О курсе '+o.title}>
            <CourseIcon id={o.course_id}/>
            <div className="recent-name"><strong>{o.title}</strong><p>{o.id} · {date(o.created_at)}</p></div>
            <Progress value={o.progress_pct}/>
            <OrderStatus order={o}/>
            <span className="amount">{o.status==='cancelled'?'Без оплаты':price(o.amount)}</span>
          </button>)}</div>}
    </section>
    {cert.isError?<Failure error={cert.error} retry={cert.refetch}/>:cert.data?.length?
      <section><div className="section-title"><h2>Мои сертификаты</h2></div>
        <div className="grid gap-3 md:grid-cols-2">{cert.data.map(c=>
          <button key={c.order_id} className="panel flex items-center text-left gap-4 p-5 hover:bg-muted" onClick={()=>setDetail(c.course_id)}>
            <Award className="text-accent"/><div><h3>{c.title}</h3><p>Выдан {date(c.created_at,false)}</p></div>
          </button>)}</div>
      </section>:null}
    {detail!==undefined&&<Details id={detail} close={()=>setDetail(undefined)}/>}
  </>
}

export function Overview({profile,login}:{profile:Profile;login:()=>void}){
  const {customer,shop_date}=profile
  return <>
    <PageTitle title={customer?'Здравствуйте, '+customer.name.split(' ')[0]+'!':'Обзор'}>
      <span className="shop-date" title="Дата учебного магазина"><CalendarDays size={16}/>{date(shop_date,false)}</span>
    </PageTitle>
    <div className="dashboard">
      <AssistantBanner/>
      {customer?<Account key={customer.email} owner={customer.email}/>:<><Guest login={login}/><Catalog preview/></>}
    </div>
  </>
}
