import * as Dialog from '@radix-ui/react-dialog'
import type { ReactNode } from 'react'
import { X } from 'lucide-react'
import { Button } from './button'

export function Modal({open,close,title,children,drawer=false}:{
  open:boolean; close:()=>void; title:string; children:ReactNode; drawer?:boolean
}){
  return <Dialog.Root open={open} onOpenChange={v=>{if(!v) close()}}>
    <Dialog.Portal>
      <Dialog.Overlay className="fixed inset-0 z-30 bg-black/55 backdrop-blur-xs"/>
      <Dialog.Content className={drawer?'drawer':'modal'} aria-describedby={undefined}>
        <Dialog.Title className="sr-only">{title}</Dialog.Title>
        <Dialog.Close asChild><Button variant="ghost" size="icon" className="absolute right-3 top-3 z-10" aria-label="Закрыть"><X/></Button></Dialog.Close>
        {children}
      </Dialog.Content>
    </Dialog.Portal>
  </Dialog.Root>
}
