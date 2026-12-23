import type { ReactNode } from 'react'
import { ChevronDown, Search, X } from 'lucide-react'

export function Filters({query,change,placeholder,children}:{
  query:string;change:(v:string)=>void;placeholder:string;children:ReactNode
}){
  return <div className="filters">
    <div className="search field"><Search size={18}/><input aria-label={placeholder} placeholder={placeholder} value={query} onChange={e=>change(e.target.value)}/>
      {query&&<button aria-label="Очистить поиск" onClick={()=>change('')}><X size={16}/></button>}
    </div>
    {children}
  </div>
}

export function Choice({value,change,label,options,icon}:{
  value:string;change:(v:string)=>void;label:string;options:Record<string,string>;icon:ReactNode
}){
  return <div className="choice field">{icon}<select aria-label={label} value={value} onChange={e=>change(e.target.value)}>
    {Object.entries(options).map(([v,title])=><option key={v} value={v}>{title}</option>)}
  </select><ChevronDown size={15}/></div>
}
