import { clsx, type ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'

export const cn = (...args: ClassValue[]) => twMerge(clsx(args))
export const price = (amount: number) => amount.toLocaleString('ru-RU') + ' ₽'
export const date = (iso: string, short = true) => new Date(iso + 'T00:00:00')
  .toLocaleDateString('ru-RU', { day:'numeric', month:short ? 'short' : 'long', year:'numeric' }).replace(/ г\.$/, '')
