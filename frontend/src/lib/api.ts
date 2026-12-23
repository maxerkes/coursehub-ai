export type Customer = { name:string; email:string }
export type Profile = {customer: Customer|null; shop_date:string}
export type Course = {id:number; title:string; status:'open'|'running'|'finished'; price:number; start_date:string; summary:string}
export type CourseDetails = Course & {details:string[]}
export type Order = { id:string; course_id:number; title:string; status:'paid'|'refunded'|'cancelled'
  amount:number; created_at:string; progress_pct:number; start_date:string }
export type OrderDetails = Order & { certificate_date:string|null; refund:{created_at:string;amount:number;order_id:string}|null }
export type Overview = { course_count:number; order_count:number; certificate_count:number; progress:number|null; recent:Order[] }
export type Certificate = {order_id:string; course_id:number;title:string;created_at:string}

export class ApiError extends Error {
  status:number
  constructor(status:number,message:string) { super(message); this.status=status }
}

async function request<T>(path:string, signal?:AbortSignal, sid?:string, body?:object):Promise<T>{
  const headers = new Headers()
  if(sid) headers.set('X-Session-Id',sid)
  if(body) headers.set('Content-Type','application/json')
  let res:Response
  try {
    res = await fetch('/api'+path,{signal:AbortSignal.any([AbortSignal.timeout(10000), ...(signal?[signal]:[])]),
      headers,method:body?'POST':'GET',body:body?JSON.stringify(body):undefined,cache:'no-store'})
  }catch{
    throw new ApiError(0,'Сервер не отвечает. Проверьте подключение и повторите попытку.')
  }
  if(!res.ok){
    if(res.status>=500) throw new ApiError(res.status,'Сервер недоступен. Проверьте, запущен ли FastAPI.')
    if(res.status===422) throw new ApiError(422,'Проверьте адрес. Нужен email покупателя из учебной базы.')
    if(res.status===401 || (sid && res.status===404)) throw new ApiError(res.status,'Сессия истекла. Обновите страницу и войдите снова.')
    throw new ApiError(res.status,'Не удалось получить данные.')
  }
  return res.json()
}

async function profile(signal:AbortSignal){
  let sid=sessionStorage.getItem('coursehub_session')
  if(sid){
    try {return await request<Profile>('/session',signal,sid)}
    catch(e){if(!(e instanceof ApiError && e.status===404)) throw e}
  }
  const created=await request<{session_id:string}>('/sessions',signal,undefined,{})
  sid=created.session_id
  sessionStorage.setItem('coursehub_session',sid)
  return request<Profile>('/session',signal,sid)
}

function sessionId(){
  const sid=sessionStorage.getItem('coursehub_session')
  if(!sid) throw new ApiError(401,'Обновите страницу, чтобы восстановить сессию.')
  return sid
}

export const api={
  profile,
  identify:(email:string|null)=>request<Profile>('/session/identify',undefined,sessionId(),{email}),
  catalog:(signal:AbortSignal)=>request<Course[]>('/courses',signal),
  course:(id:number,signal:AbortSignal)=>request<CourseDetails>('/courses/'+id,signal),
  orders:(signal:AbortSignal)=>request<OrderDetails[]>('/me/orders',signal,sessionId()),
  overview:(signal:AbortSignal)=>request<Overview>('/me/overview',signal,sessionId()),
  certificates:(signal:AbortSignal)=>request<Certificate[]>('/me/certificates',signal,sessionId())
}
