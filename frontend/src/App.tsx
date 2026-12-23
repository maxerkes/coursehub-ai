import { useEffect, useState, type FormEvent } from 'react'
import { Link, NavLink, Navigate, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowRight, BookOpen, ChevronDown, ChevronRight, CircleHelp, FlaskConical, LayoutDashboard, LogOut, Mail, Menu, Monitor, Moon, PanelLeft, ReceiptText, Sparkles, Sun, UserRound } from 'lucide-react'
import { api, type Customer } from '@/lib/api'
import { Modal } from '@/components/ui/dialog'
import { Button } from '@/components/ui/button'
import { Guest, Loading, Failure, PageTitle } from '@/components/common'
import { Catalog } from '@/pages/Catalog'
import { Orders } from '@/pages/Orders'
import { Overview } from '@/pages/Overview'

const nav=[
  {to:'/',label:'Обзор',icon:LayoutDashboard},
  {to:'/courses',label:'Каталог курсов',icon:BookOpen},
  {to:'/orders',label:'Мои заказы',icon:ReceiptText},
  {to:'/assistant',label:'AI-ассистент',icon:Sparkles},
  {to:'/evaluation',label:'Evaluation Lab',icon:FlaskConical},
]

function Sidebar({close,info}:{close:()=>void;info:()=>void}){
  const links=nav.map(({to,label,icon:Icon})=><NavLink key={to} to={to} onClick={close} title={label} aria-label={label} className={({isActive})=>'nav-link'+(isActive?' active':'')}><Icon size={19}/><span>{label}</span></NavLink>)
  return <>
    <Link to="/" onClick={close} className="brand" aria-label="CourseHub AI"><img src="/logo.svg" alt=""/><span>CourseHub</span><b>AI</b></Link>
    <nav aria-label="Основная навигация">{links.slice(0,4)}<div className="divider"/>{links.slice(4)}</nav>
    <button className="local" title="О деморежиме" onClick={()=>{close(); info()}}>
      <Monitor size={18}/><span>Деморежим</span><CircleHelp size={15}/>
    </button>
  </>
}

function Identity({customer,submit,pending,error}:{
  customer:Customer|null;submit:(email:string|null)=>void;pending:boolean;error?:string
}){
  const [email,setEmail]=useState('')
  function send(e:FormEvent){
    e.preventDefault()
    if(!pending)submit(email.trim())
  }
  return <form className="identity" onSubmit={send}>
    <span className="badge-icon"><UserRound/></span>
    <h2>{customer?'Сменить профиль':'Вход по email'}</h2>
    <p>{customer?'Текущий профиль: '+customer.email:'Укажите адрес, на который оформлены заказы.'}</p>
    <label htmlFor="email">Email покупателя</label>
    <div className="field"><Mail size={18}/><input autoFocus id="email" type="email" required autoComplete="email" value={email} placeholder="name@example.com" onChange={e=>setEmail(e.target.value)}/></div>
    <button className="text-link" type="button" onClick={()=>setEmail('anna.belova@example.com')}>Подставить учебный email</button>
    {error&&<p role="alert" className="problem">{error}</p>}
    <Button className="w-full" disabled={pending}>{pending?'Проверяем…':customer?'Сменить профиль':'Войти'}<ArrowRight/></Button>
    {customer&&<Button type="button" variant="ghost" className="w-full" disabled={pending} onClick={()=>submit(null)}><LogOut/>Выйти из профиля</Button>}
    <p className="hint">Локальная демонстрация. Владение адресом не проверяется. Используйте только учебные данные.</p>
  </form>
}

function Placeholder({evaluation=false,question}:{evaluation?:boolean;question?:string}){
  const Icon=evaluation?FlaskConical:Sparkles
  return <div className="placeholder panel">
    <span className="badge-icon"><Icon/></span><h1>{evaluation?'Evaluation Lab':'AI-ассистент'}</h1>
    <p>{evaluation?'Здесь появятся результаты проверок агента и сравнение версий.':'Чат пока в разработке. Здесь можно будет задать вопрос о курсе или заказе.'}</p>
    {!evaluation&&question&&<div className="draft"><strong>Ваш вопрос</strong><p>{question}</p><small>Сообщение ещё не отправлено</small></div>}
    <Button asChild variant="outline"><Link to={question&&!evaluation?'/orders':'/'}>{question&&!evaluation?'Вернуться к заказам':'Вернуться к обзору'}</Link></Button>
  </div>
}

export function App(){
  const [dark,setDark]=useState(()=>document.documentElement.classList.contains('dark'))
  const [compact,setCompact]=useState(false)
  const [dialog,setDialog]=useState<'login'|'menu'|'info'|null>(null)
  const [draft,setDraft]=useState('')
  const location=useLocation()
  const navigate=useNavigate()
  const client=useQueryClient()
  const q=useQuery({queryKey:['session'],queryFn:({signal})=>api.profile(signal),refetchOnWindowFocus:'always'})
  const customer=q.data?.customer??null
  const identity=useMutation({
    mutationFn:api.identify,
    onMutate:async()=>{
      await client.cancelQueries({queryKey:['session']})
      await client.cancelQueries({queryKey:['me']})
      setDraft('')
    },
    onSettled:async data=>{
      client.removeQueries({queryKey:['me']})
      if(data){
        client.setQueryData(['session'],data)
        setDialog(null)
      }else await client.invalidateQueries({queryKey:['session']})
    }
  })
  const title=nav.find(x=>x.to===location.pathname)?.label??'Обзор'
  useEffect(()=>{
    document.title=title+' · CourseHub AI'
    window.scrollTo(0,0)
    if(location.pathname!=='/assistant')setDraft('')
  },[title,location.pathname])
  function login(){identity.reset();setDialog('login')}
  function close(){if(!identity.isPending)setDialog(null)}
  function theme(){
    document.documentElement.classList.toggle('dark',!dark)
    localStorage.setItem('theme',dark?'light':'dark')
    setDark(!dark)
  }
  const sidebar=<Sidebar close={close} info={()=>setDialog('info')}/>
  return <div className={'shell'+(compact?' compact':'')}>
    <a className="skip" href="#content">Перейти к содержимому</a>
    <aside>{sidebar}</aside>
    <div className="workspace">
      <header className="top">
        <Button size="icon" variant="ghost" className="desktop-toggle" onClick={()=>setCompact(!compact)} aria-label={compact?'Развернуть меню':'Свернуть меню'}><PanelLeft/></Button>
        <Button size="icon" variant="ghost" className="mobile-toggle" onClick={()=>setDialog('menu')} aria-label="Открыть меню"><Menu/></Button>
        <span className="crumb">Платформа <ChevronRight size={14}/></span><strong>{title}</strong>
        <div className="grow"/>
        <Button size="icon" variant="ghost" onClick={theme} aria-label={dark?'Светлая тема':'Тёмная тема'} title={dark?'Светлая тема':'Тёмная тема'}>{dark?<Sun/>:<Moon/>}</Button>
        <div className="separator"/>
        <button className="profile" disabled={!q.data||q.isError} onClick={login} aria-label={customer?'Профиль '+customer.name:'Войти'}>
          <span className="avatar">{customer?customer.name.split(' ').map(s=>s[0]).join(''):<UserRound size={17}/>}</span>
          <span>{customer?.name??'Войти'}</span><ChevronDown size={15}/>
        </button>
      </header>
      <main id="content" tabIndex={-1}>
        {location.pathname==='/courses'?<Catalog/>:q.isPending||identity.isPending?<Loading/>:
          q.isError?<Failure error={q.error} retry={q.refetch}/>:<Routes key={customer?.email??'guest'}>
            <Route path="/" element={<Overview profile={q.data} login={login}/>}/>
            <Route path="/orders" element={customer?<Orders owner={customer.email} ask={question=>{setDraft(question);navigate('/assistant')}}/>:
              <><PageTitle title="Мои заказы"/><Guest login={login}/></>}/>
            <Route path="/assistant" element={<Placeholder question={customer?draft:''}/>}/>
            <Route path="/evaluation" element={<Placeholder evaluation/>}/>
            <Route path="*" element={<Navigate to="/" replace/>}/>
          </Routes>}
      </main>
    </div>
    <Modal open={dialog==='menu'} close={close} title="Навигация" drawer>{sidebar}</Modal>
    <Modal open={dialog==='login'} close={close} title="Учебный профиль"><Identity customer={customer} submit={identity.mutate} pending={identity.isPending} error={identity.error?.message}/></Modal>
    <Modal open={dialog==='info'} close={close} title="Деморежим">
      <h2>Локальный деморежим</h2><p className="mt-4">Это учебный магазин. Данные профиля доступны по email без проверки его владельца. Заказы и курсы хранятся в локальной базе.</p>
      <p className="mt-3">Дата на странице обзора соответствует дате магазина. При смене профиля история и ожидающие подтверждения сбрасываются.</p>
    </Modal>
  </div>
}
