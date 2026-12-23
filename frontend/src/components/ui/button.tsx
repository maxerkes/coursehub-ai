import { Slot } from '@radix-ui/react-slot'
import { cva, type VariantProps } from 'class-variance-authority'
import type { ComponentProps } from 'react'
import { cn } from '@/lib/utils'

const buttonVariants = cva(
  'inline-flex items-center justify-center gap-2 font-medium transition-colors disabled:pointer-events-none disabled:opacity-50 shrink-0 rounded-lg text-sm [&_svg]:size-4',
  {variants:{
    variant:{default:'bg-primary text-primary-foreground hover:bg-primary/85',
      outline:'border border-border bg-card hover:bg-muted', ghost:'hover:bg-muted text-muted-foreground hover:text-foreground'},
    size:{default:'h-10 px-4',sm:'h-9 px-3 text-[13px]',icon:'size-9'}
  },defaultVariants:{variant:'default',size:'default'}}
)
export function Button({className,variant,size,asChild=false,...props}:
    ComponentProps<'button'> & VariantProps<typeof buttonVariants> & {asChild?:boolean}) {
  const Comp=asChild?Slot:'button'
  return <Comp data-slot="button" className={cn(buttonVariants({variant,size}),className)} {...props}/>
}
