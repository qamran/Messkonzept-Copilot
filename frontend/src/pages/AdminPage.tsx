import { useEffect, useState } from 'react'
import { Link } from 'react-router'

import { KeyValueTable, type KeyValueRow } from '@/components/ui/key-value-table'
import { Panel } from '@/components/ui/panel'
import { apiFetch } from '@/lib/api'

type Me = { id: string; role: string | null; is_admin: boolean }
type MeState = { status: 'loading' } | { status: 'ok'; me: Me } | { status: 'error'; message: string }

/**
 * The admin start page: proves the backend's `require_admin` accepts the token, shows what the
 * backend sees of the user and (MKC-595.10) links to the admin areas.
 */
export function AdminPage() {
  const [result, setResult] = useState('Checking…')

  useEffect(() => {
    let active = true
    apiFetch('/api/admin/ping')
      .then((response) => {
        if (active) setResult(response.ok ? 'Backend admin check passed' : `Backend answered ${response.status}`)
      })
      .catch((error: unknown) => {
        if (active) setResult(error instanceof Error ? error.message : String(error))
      })
    return () => {
      active = false
    }
  }, [])

  return (
    <section className="space-y-4">
      <div className="max-w-[75ch] space-y-1">
        <h1 className="font-heading text-2xl font-semibold">Admin</h1>
        <p className="text-muted-foreground">
          Your access as the backend sees it. The admin pages check it again on every request.
        </p>
      </div>
      <div className="flex flex-wrap items-start gap-4">
        <BackendIdentity result={result} />
        <AdminAreas />
      </div>
    </section>
  )
}

/** MKC-595.10 (canvas B): the admin areas, the routes behind `RequireAdmin` other than this page. */
const ADMIN_AREAS = [
  { to: '/review', label: 'Review', what: 'Approve, edit or reject drafts' },
  { to: '/runs', label: 'Runs', what: 'Start, resume and inspect runs' },
  { to: '/advisor/rules', label: 'Advisor rules', what: 'Verify the rules the two models disagree on' },
  { to: '/eval/sets', label: 'Eval sets', what: 'Answer label disagreements' },
  { to: '/eval/reports', label: 'Eval reports', what: 'Read the committed report of each suite' },
  { to: '/admin/models', label: 'Models and prompts', what: 'Change the model or the prompt of a role' },
] as const

function AdminAreas() {
  return (
    <Panel label="Admin pages" className="min-w-0 flex-[2_1_480px]" bodyClassName="p-0">
      <div className="overflow-x-auto">
        <table className="w-full min-w-[22rem] border-collapse text-sm">
          <thead>
            <tr>
              <th scope="col" className="border-b border-line px-3 py-2 text-left font-mono text-xs font-medium tracking-wider text-muted-foreground uppercase">
                Page
              </th>
              <th scope="col" className="border-b border-line px-3 py-2 text-left font-mono text-xs font-medium tracking-wider text-muted-foreground uppercase">
                What you do there
              </th>
            </tr>
          </thead>
          <tbody>
            {ADMIN_AREAS.map(({ to, label, what }) => (
              <tr key={to} className="border-b border-line last:border-b-0">
                <td className="px-3 py-2 whitespace-nowrap">
                  <Link to={to} className="font-semibold underline underline-offset-3 hover:text-signal-ink">
                    {label}
                  </Link>
                </td>
                <td className="px-3 py-2 text-muted-foreground">{what}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Panel>
  )
}

/**
 * MKC-595.4: moved here from Home: the login state as the backend sees it (`GET /api/me`).
 * MKC-595.10: a canvas B panel with the values in a key-value table and the admin check below.
 */
function BackendIdentity({ result }: { result: string }) {
  const [state, setState] = useState<MeState>({ status: 'loading' })

  useEffect(() => {
    let active = true
    apiFetch('/api/me')
      .then(async (response) => {
        if (!response.ok) {
          throw new Error(`Backend answered ${response.status}`)
        }
        const me = (await response.json()) as Me
        if (active) setState({ status: 'ok', me })
      })
      .catch((error: unknown) => {
        const message = error instanceof Error ? error.message : String(error)
        if (active) setState({ status: 'error', message })
      })
    return () => {
      active = false
    }
  }, [])

  const rows: KeyValueRow[] =
    state.status === 'ok'
      ? [
          { key: 'User ID', value: <span className="font-mono">{state.me.id}</span> },
          { key: 'Role', value: state.me.role ?? 'none' },
          { key: 'Admin', value: state.me.is_admin ? 'yes' : 'no' },
        ]
      : []
  return (
    <Panel label="Signed in: what the backend sees" className="min-w-0 flex-[1_1_340px] sm:max-w-[460px]">
      <div className="space-y-3">
        {state.status === 'loading' && <p className="text-muted-foreground">Checking…</p>}
        {state.status === 'error' && <p className="text-destructive">{state.message}</p>}
        {state.status === 'ok' && <KeyValueTable rows={rows} />}
        <p className="text-sm">
          <span className="font-mono text-xs text-muted-foreground">Admin check: </span>
          <span>{result}</span>
        </p>
      </div>
    </Panel>
  )
}
