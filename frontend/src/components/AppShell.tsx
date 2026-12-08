import { Show, SignInButton, UserButton } from '@clerk/react'
import type { ReactNode } from 'react'
import { Link, useLocation } from 'react-router'

import { ThemeToggle } from '@/components/ThemeToggle'
import { Button } from '@/components/ui/button'
import { VersionWarning } from '@/components/VersionWarning'

/** Page frame: app name, navigation and the Clerk sign-in or user button. */
export function AppShell({ children }: { children: ReactNode }) {
  // MKC-30.17: the review page uses the window's width; the other pages keep a reading column.
  const wide = useLocation().pathname.startsWith('/review')
  const frame = wide ? 'mx-auto max-w-[1800px] px-4 sm:px-6' : 'mx-auto max-w-4xl px-4'
  return (
    <div className="min-h-svh bg-background text-foreground">
      <VersionWarning />
      <header className="border-b">
        <div className={`${frame} flex items-center justify-between gap-4 py-3`}>
          <Link to="/" className="font-heading text-lg font-semibold">
            Messkonzept-Copilot
          </Link>
          <nav className="flex items-center gap-3 text-sm">
            <Link to="/catalogue" className="text-muted-foreground hover:text-foreground">
              Catalogue
            </Link>
            <Link to="/review" className="text-muted-foreground hover:text-foreground">
              Review
            </Link>
            <Link to="/runs" className="text-muted-foreground hover:text-foreground">
              Runs
            </Link>
            <Link to="/eval/sets" className="text-muted-foreground hover:text-foreground">
              Eval sets
            </Link>
            <Link to="/eval/reports" className="text-muted-foreground hover:text-foreground">
              Eval reports
            </Link>
            <Link to="/admin" className="text-muted-foreground hover:text-foreground">
              Admin
            </Link>
            <ThemeToggle />
            <Show when="signed-out">
              <SignInButton mode="modal">
                <Button size="sm">Sign in</Button>
              </SignInButton>
            </Show>
            <Show when="signed-in">
              <UserButton />
            </Show>
          </nav>
        </div>
      </header>
      <main className={`${frame} py-8`}>{children}</main>
    </div>
  )
}
