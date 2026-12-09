import { ChevronDown } from 'lucide-react'
import { useEffect, useId, useRef, useState, type KeyboardEvent } from 'react'
import { NavLink, useLocation } from 'react-router'

import { cn } from '@/lib/utils'

/** MKC-595.3: the admin pages, in the order of the menu (Review and Runs from 08.12.2026). */
const ADMIN_PAGES = [
  { to: '/review', label: 'Review' },
  { to: '/runs', label: 'Runs' },
  { to: '/eval/sets', label: 'Eval sets' },
  { to: '/eval/reports', label: 'Eval reports' },
  { to: '/advisor/rules', label: 'Advisor rules' },
  // MKC-595.14 (decision 287): the models and prompts of every paid call.
  { to: '/admin/models', label: 'Models and prompts' },
  // MKC-595.15 (decision 288): the supported operators and their sources (any signed-in user).
  { to: '/operators', label: 'Operators and sources' },
  { to: '/admin', label: 'Admin' },
] as const

/**
 * MKC-595.3: one "Admin" button that opens the list of admin pages (disclosure pattern:
 * `aria-expanded` and `aria-controls`). It closes on Escape (the focus goes back to the button),
 * on a click outside and when the page changes. Below the `sm` width the list opens inline,
 * in the wrapped navigation, not as a floating panel.
 */
export function AdminMenu({ itemClass }: { itemClass: (active: boolean) => string }) {
  const { pathname } = useLocation()
  // The page the menu was opened on: the menu is open only while that page is shown, so a
  // navigation closes it without an effect.
  const [openAt, setOpenAt] = useState<string | null>(null)
  const open = openAt === pathname
  const menuId = useId()
  const wrapper = useRef<HTMLDivElement>(null)
  const button = useRef<HTMLButtonElement>(null)
  const current = ADMIN_PAGES.some(({ to }) => pathname === to || pathname.startsWith(`${to}/`))

  useEffect(() => {
    if (!open) return
    function onPointerDown(event: PointerEvent) {
      if (!wrapper.current?.contains(event.target as Node)) setOpenAt(null)
    }
    document.addEventListener('pointerdown', onPointerDown)
    return () => document.removeEventListener('pointerdown', onPointerDown)
  }, [open])

  function onKeyDown(event: KeyboardEvent) {
    if (event.key === 'Escape' && open) {
      event.stopPropagation()
      setOpenAt(null)
      button.current?.focus()
    }
  }

  return (
    <div ref={wrapper} onKeyDown={onKeyDown} className={cn('sm:relative', open && 'max-sm:basis-full')}>
      <button
        ref={button}
        type="button"
        aria-expanded={open}
        aria-controls={menuId}
        onClick={() => setOpenAt(open ? null : pathname)}
        className={cn(itemClass(current), 'inline-flex items-center gap-1')}
      >
        Admin
        <ChevronDown aria-hidden="true" className={cn('size-3.5 transition-transform', open && 'rotate-180')} />
      </button>
      {open && (
        <ul
          id={menuId}
          className="mt-1 border border-line bg-card py-1 sm:absolute sm:top-full sm:right-0 sm:z-40 sm:w-48 sm:shadow-md"
        >
          {ADMIN_PAGES.map(({ to, label }) => (
            <li key={to}>
              <NavLink
                to={to}
                end
                onClick={() => setOpenAt(null)}
                className={({ isActive }) =>
                  cn(
                    'block border-l-2 px-3 py-1.5 text-sm hover:bg-accent hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring',
                    isActive ? 'border-signal-edge text-foreground' : 'border-transparent text-muted-foreground',
                  )
                }
              >
                {label}
              </NavLink>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
