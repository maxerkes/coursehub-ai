import { useEffect, useRef } from 'react'
import { Binary, BrainCircuit, ChartNoAxesCombined, CodeXml, Container, Cpu, Database, GitBranch, Layers, Terminal } from 'lucide-react'

const icons=[CodeXml,Database,Container,BrainCircuit,GitBranch,ChartNoAxesCombined,Cpu,Terminal,Binary,Layers]
const colors=['blue','mint','blue','violet','peach','mint','violet','peach','blue','mint']

export function CourseIcon({id}:{id:number}){
  const Icon=icons[id-1]??Layers
  return <span aria-hidden className={'course-icon '+colors[id-1]}><Icon size={24} strokeWidth={1.7}/></span>
}

export function Pattern({id}:{id:number}){
  const type=[0,1,2,1,2,0,2,1,0,1][id-1]
  return <svg className="pattern" viewBox="0 0 240 110" fill="none" stroke="currentColor" aria-hidden>
    {Array.from({length:28},(_,i)=>{
      if(type===0) return <path key={i} d={`M -15 ${105-i*1.1} C 130 ${145-i*6}, 135 ${-88+i*6}, 270 ${42+i*2}`}/>
      if(type===1) return <ellipse key={i} cx="167" cy="58" rx="77" ry="33" transform={`rotate(${i*5-36} 167 58)`}/>
      return <rect key={i} x="-48" y="-48" width="96" height="96" rx="14" transform={`translate(${164+i*.35},${-17+i*4.4}) scale(1.05,.55) rotate(${45+i*.7})`}/>
    })}
  </svg>
}

// Orthographic projection of a trefoil with a ribbed surface, drawn once at 2x.
export function Knot(){
  const ref = useRef<HTMLCanvasElement>(null)
  useEffect(()=>{
    const ctx=ref.current?.getContext('2d')
    if(!ctx) return
    const tau=Math.PI*2
    const {sin,cos}=Math
    function point(t:number){
      const x=sin(t)+2*sin(2*t),y=cos(t)-2*cos(2*t),z=-1.24*sin(3*t)
      return [x*.96-y*.28,x*.28+y*.96,z]
    }
    const rings=Array.from({length:320},(_,i)=>{
      const t=i*tau/320
      const center=point(t)
      const delta=point(t+.001).map((v,n)=>v-center[n])
      const [x,y,z]=delta.map(v=>v/Math.hypot(...delta))
      const h=Math.hypot(x,y)
      const vertices=Array.from({length:73},(_,j)=>{
        const angle=j*tau/72
        const u=cos(angle),v=sin(angle)
        const nx=(-y*u-x*z*v)/h,ny=(x*u-y*z*v)/h,nz=h*v
        return [225+(center[0]+nx*.76)*53,129+(center[1]+ny*.76)*38,nx,ny,nz]
      })
      return {vertices,z:center[2],t}
    })
    ctx.setTransform(2,0,0,2,0,0)
    ctx.clearRect(0,0,450,280)
    const sorted=rings.map((ring,i)=>({...ring,next:rings[(i+1)%rings.length]})).sort((a,b)=>a.z-b.z)
    for(const {vertices,next,z,t} of sorted){
      for(let j=0;j<72;j++){
        const [px,py,nx,ny,nz]=vertices[j]
        if(nz<-.05)continue
        const [qx,qy]=vertices[j+1], [rx,ry]=next.vertices[j+1], [sx,sy]=next.vertices[j]
        const lit=Math.max(0,-nx*.32-ny*.73+nz*.5)
        const light=22+z*6+lit*38+22*Math.pow(lit,8)+12*(1-nz)
        const hue=249+sin(t*2)*12+ny*12
        ctx.beginPath();ctx.moveTo(px,py);ctx.lineTo(qx,qy);ctx.lineTo(rx,ry);ctx.lineTo(sx,sy);ctx.closePath()
        ctx.fillStyle=ctx.strokeStyle=`hsl(${hue} 79% ${light}%)`
        ctx.lineWidth=.85;ctx.stroke();ctx.fill()
        ctx.beginPath();ctx.moveTo(px,py);ctx.lineTo(qx,qy)
        ctx.strokeStyle=`hsla(${hue} 100% 93% / ${.28+lit*.6})`
        ctx.lineWidth=.75;ctx.stroke()
      }
    }
  },[])
  return <canvas aria-hidden className="knot" width="900" height="560" ref={ref}/>
}
