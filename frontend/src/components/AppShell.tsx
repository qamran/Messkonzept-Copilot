import { Show, SignInButton, UserButton, useUser } from '@clerk/react'
import type { ReactNode } from 'react'
import { Link, NavLink, useLocation } from 'react-router'

import { AdminMenu } from '@/components/AdminMenu'
import { OpenWorkStrip } from '@/components/OpenWorkStrip'
import { ThemeToggle } from '@/components/ThemeToggle'
import { Button } from '@/components/ui/button'
import { ToastProvider } from '@/components/ui/toast-provider'
import { VersionWarning } from '@/components/VersionWarning'
import { isAdmin } from '@/lib/roles'
import { cn } from '@/lib/utils'

// MKC-595.3: the top-level pages; Home and Advisor match only their own path (not `/advisor/rules`).
// Review and Runs are admin pages: they sit in the admin-only Admin menu (the user, 08.12.2026).
const NAV = [
  { to: '/', label: 'Home', end: true },
  { to: '/catalogue', label: 'Catalogue', end: false },
  { to: '/advisor', label: 'Advisor', end: true },
  { to: '/about', label: "How it's built", end: true },
] as const

// MKC-595.12 (item 2): signed out, the top bar shows only the public demo (and "Sign in").
// MKC-615 (decision 290): the public showcase page "How it's built" too, signed out and in.
const PUBLIC_NAV = [
  { to: '/demo', label: 'Public demo', end: true },
  { to: '/about', label: "How it's built", end: true },
] as const

/** A navigation item; the current page gets the signal underline and the full ink. */
function navItem(active: boolean): string {
  return cn(
    'border-b-2 py-1 text-sm focus-visible:outline-2 focus-visible:outline-ring',
    active ? 'border-signal-edge font-medium text-foreground' : 'border-transparent text-muted-foreground hover:text-foreground',
  )
}

/** MKC-595.11: the public pages carry a status strip in the header (canvas B's public top bar). */
function publicPage(pathname: string): 'demo' | 'sign-in' | null {
  if (pathname === '/demo') return 'demo'
  if (pathname === '/sign-in' || pathname.startsWith('/sign-in/')) return 'sign-in'
  return null
}

// MKC-595 (the user, 08.12.2026): the open-work strip shows only on the admin work pages, not on
// Home (its own open-work panel), Catalogue, Advisor or the public pages.
const WORK_PAGES = ['/review', '/runs', '/advisor/rules', '/eval/sets', '/eval/reports']

function workPage(pathname: string): boolean {
  // `/admin` itself only: its sub-pages (`/admin/models`) are settings, not open work (MKC-612).
  if (pathname === '/admin') return true
  return WORK_PAGES.some((page) => pathname === page || pathname.startsWith(`${page}/`))
}

function StatusCell({ name, value }: { name: string; value: string }) {
  return (
    <span className="inline-flex items-center gap-2 bg-card px-3.5 py-2 text-sm whitespace-nowrap text-ink-2">
      {name} <b className="font-mono font-semibold text-foreground">{value}</b>
    </span>
  )
}

/**
 * Page frame (MKC-595.3, direction B): brand, navigation (with the admin-only Admin menu),
 * theme switch and the Clerk sign-in or user button; the admin-only open-work strip (on the
 * admin work pages); the page; the footer with the public demo. Pages can show a toast through `useToast`.
 */
export function AppShell({ children }: { children: ReactNode }) {
  const { isLoaded, isSignedIn, user } = useUser()
  const admin = Boolean(isSignedIn) && isAdmin(user?.publicMetadata)
  // MKC-30.17: the review page uses the window's width; MKC-595.3: the others go up to 1440 px.
  const { pathname } = useLocation()
  const wide = pathname.startsWith('/review')
  const publicStatus = publicPage(pathname)
  const frame = wide ? 'mx-auto max-w-[1800px] px-4 sm:px-6' : 'mx-auto max-w-[1440px] px-4 sm:px-6'
  return (
    <ToastProvider>
      <div className="flex min-h-svh flex-col bg-background text-foreground">
        <VersionWarning />
        <header className="border-b border-line bg-card">
          <div className={`${frame} flex flex-wrap items-center gap-x-6 gap-y-2 py-2.5`}>
            <Link
              to="/"
              className="inline-flex items-center gap-2 font-heading text-base font-semibold focus-visible:outline-2 focus-visible:outline-ring"
            >
              <span aria-hidden="true" className="size-2.5 bg-signal" />
              Messkonzept-Copilot
            </Link>
            <nav aria-label="Main" className="flex flex-1 flex-wrap items-center gap-x-4 gap-y-1">
              {/* While Clerk loads, no links: a signed-in user never sees the public nav flash. */}
              {(!isLoaded ? [] : isSignedIn ? NAV : PUBLIC_NAV).map(({ to, label, end }) => (
                <NavLink key={to} to={to} end={end} className={({ isActive }) => navItem(isActive)}>
                  {label}
                </NavLink>
              ))}
              {admin && <AdminMenu itemClass={navItem} />}
            </nav>
            {publicStatus && (
              <div role="group" aria-label="Page status" className="flex flex-wrap gap-px border-x border-line bg-line">
                {isLoaded && <StatusCell name="Session" value={isSignedIn ? 'signed in' : 'signed out'} />}
                {publicStatus === 'demo' && <StatusCell name="Model calls" value="none on this page" />}
              </div>
            )}
            <div className="flex items-center gap-3">
              <ThemeToggle />
              <Show when="signed-out">
                <SignInButton mode="modal">
                  <Button size="sm">Sign in</Button>
                </SignInButton>
              </Show>
              <Show when="signed-in">
                <UserButton />
              </Show>
            </div>
          </div>
        </header>
        {/* MKC-595.12 (item 25), MKC-595 (the user, 08.12.2026): on the admin work pages only. */}
        {admin && workPage(pathname) && <OpenWorkStrip frame={frame} />}
        <main className={`${frame} w-full flex-1 py-8`}>{children}</main>
        <footer className="border-t border-line">
          <div className={`${frame} flex items-center gap-4 py-4 text-sm text-muted-foreground`}>
            <Link to="/demo" className="hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring">
              Public demo
            </Link>
          </div>
        </footer>
      </div>
    </ToastProvider>
  )
}
