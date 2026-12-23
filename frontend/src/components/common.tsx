import type { ReactNode } from 'react'
import { ArrowRight, CircleAlert, Inbox, UserRound } from 'lucide-react'
import { Button } from './ui/button'

export function Loading({rows=3}:{rows?:number}) {
  return <div role="status" className="grid gap-4 py-2"><span className="sr-only">Загрузка</span>
    {Array.from({length:rows},(_,i)=><div key={i} className="h-24 rounded-2xl bg-muted animate-pulse"/>)}</div>
}

export function Failure({error,retry}:{error:Error;retry:()=>void}){
  return <div role="alert" className="empty"><CircleAlert/><h3>Не удалось загрузить данные</h3>
    <p>{error.message}</p><Button variant="outline" onClick={()=>retry()}>Повторить</Button></div>
}

export function NoMatches({reset}:{reset:()=>void}){
  return <section className="empty"><Inbox/><h3>Ничего не найдено</h3><p>Попробуйте другой запрос или измените фильтры.</p>
    <Button variant="outline" onClick={reset}>Сбросить фильтры</Button></section>
}

export function PageTitle({title,children}:{title:string;children?:ReactNode}){
  return <div className="page-title"><h1>{title}</h1>{children}</div>
}

export function Guest({login}:{login:()=>void}){
  return <section className="guest panel">
    <span className="badge-icon"><UserRound size={23}/></span>
    <div><h3>Войдите в учебный профиль</h3>
    <p>Ваши заказы, прогресс и сертификаты появятся здесь.</p></div>
    <Button variant="outline" onClick={login}>Войти по email <ArrowRight/></Button>
  </section>
}

export function Progress({value}:{value:number}){
  return <div className="flex items-center gap-3 tabular-nums text-xs font-medium">
    <div className="track" role="progressbar" aria-label="Прогресс" aria-valuenow={value} aria-valuemin={0} aria-valuemax={100}>
      <div style={{width:value+'%'}}/>
    </div>{value.toLocaleString('ru-RU')}%
  </div>
}
