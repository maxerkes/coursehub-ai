import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { ArrowDownUp, ArrowRight, ArrowUpRight, CalendarDays, SlidersHorizontal } from 'lucide-react'
import { Link } from 'react-router-dom'
import { api, type Course } from '@/lib/api'
import { date, price } from '@/lib/utils'
import { CourseIcon, Pattern } from '@/components/Art'
import { NoMatches, Loading, Failure, PageTitle } from '@/components/common'
import { Choice, Filters } from '@/components/Filters'
import { Modal } from '@/components/ui/dialog'

const status={open:'Набор открыт',running:'Идёт обучение',finished:'Завершён'}
function CourseStatus({course}:{course:Course}){
  return <span className={'status '+course.status}>{status[course.status]}</span>
}
function CourseCard({course,show}:{course:Course;show:()=>void}){
  return <article className="panel course">
    <div className="course-cover">
      <CourseIcon id={course.id}/><Pattern id={course.id}/>
    </div>
    <div className="course-body">
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <CourseStatus course={course}/>
        <span className="flex items-center gap-1.5 text-xs text-muted-foreground"><CalendarDays size={14}/>{date(course.start_date)}</span>
      </div>
      <h3>{course.title}</h3>
      <p className="line-clamp-2">{course.summary}</p>
      <div className="course-foot"><strong>{price(course.price)}</strong>
        <button className="text-link" onClick={show} aria-label={'Подробнее о курсе '+course.title}>Подробнее <ArrowUpRight size={16}/></button>
      </div>
    </div>
  </article>
}

export function Details({id,close}:{id:number;close:()=>void}){
  const q=useQuery({queryKey:['course',id],queryFn:({signal})=>api.course(id,signal)})
  const course=q.data
  return <Modal title="О курсе" open close={close}>
    {q.isPending?<Loading/>:q.isError?<Failure error={q.error} retry={q.refetch}/>:course&&<>
      <div className="flex gap-4 items-center"><CourseIcon id={course.id}/><CourseStatus course={course}/></div>
      <h2 className="mt-5">{course.title}</h2>
      <div className="details">
        {course.details.map(line=>{
          const i=line.indexOf(': ')
          return <p key={line}>{i>0?<><b>{line.slice(0,i)}</b>{line.slice(i)}</>:line}</p>
        })}
      </div>
    </>}
  </Modal>
}

export function Catalog({preview=false}:{preview?:boolean}){
  const [query,setQuery]=useState('')
  const [filter,setFilter]=useState('all')
  const [sort,setSort]=useState('default')
  const [id,setId]=useState<number>()
  const q=useQuery({queryKey:['courses'],queryFn:({signal})=>api.catalog(signal)})
  const courses=(q.data??[]).filter(c=>(filter==='all'||filter===c.status)&&c.title.toLowerCase().includes(query.trim().toLowerCase()))
    .sort((a,b)=>sort==='asc'?a.price-b.price:sort==='desc'?b.price-a.price:b.start_date.localeCompare(a.start_date))
  return <section>
    {preview?<div className="section-title"><h2>Каталог курсов</h2><Link to="/courses" className="text-link">Все курсы <ArrowRight size={16}/></Link></div>
      :<><PageTitle title="Каталог курсов"/>
        <Filters query={query} change={setQuery} placeholder="Поиск по названию">
          <Choice label="Статус курса" value={filter} change={setFilter} options={{all:'Все статусы',...status}} icon={<SlidersHorizontal/>}/>
          <Choice label="Сортировка" value={sort} change={setSort} options={{default:'По дате старта',asc:'Сначала дешевле',desc:'Сначала дороже'}} icon={<ArrowDownUp/>}/>
        </Filters></>}
    {q.isPending?<Loading/>:q.isError?<Failure error={q.error} retry={q.refetch}/>:courses.length===0?
      <NoMatches reset={()=>{setFilter('all');setQuery('')}}/>:
      <div className="cards">{(preview?courses.slice(0,3):courses).map(c=><CourseCard key={c.id} course={c} show={()=>setId(c.id)}/>)}</div>}
    {id!==undefined&&<Details id={id} close={()=>setId(undefined)}/>}
  </section>
}
