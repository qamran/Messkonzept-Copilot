import { Fragment, useEffect, useId, useRef, useState, type FormEvent, type KeyboardEvent, type ReactNode } from 'react'
import { useSearchParams } from 'react-router'

import { Button } from '@/components/ui/button'
import { Panel } from '@/components/ui/panel'
import { StateBlock } from '@/components/ui/state-block'
import { useToast } from '@/components/ui/use-toast'
import { formatLocalDateTime } from '@/lib/dateTime'
import { ROLE_NOTES, ROLES_HINT } from './modelRoles'
import {
  ESTIMATE_CALLS,
  ESTIMATE_INPUT_TOKENS,
  ESTIMATE_OUTPUT_TOKENS,
  PROVIDERS,
  changePrompt,
  changeRole,
  costEstimate,
  loadModels,
  money,
  promptHistory,
  resetPrompt,
  resetRole,
  roleHistory,
  type Change,
  type HistoryEntry,
  type ModelsView,
  type Price,
  type PromptEntry,
  type RoleEntry,
} from '@/lib/modelsAdmin'

// MKC-595.14 (issue #609, decision 287): the "Models and prompts" page. Per role the model,
// its provider, price and version, the prompts it sends and the last change; a change needs a
// reason and is checked on the server (a refused one shows the server's reason). A prompt is
// shown in full, its fixed parts (the data rules, the reply schema) marked and not editable.
// The eval judges and the E6 candidates are read-only; the spend so far is shown against the
// budget. Direction B: panels, hairline tables, the amber primary action.
// MKC-612.1 (issue #613, decision 289): Spend stays above three tabs (Roles, Prompts, Judges
// and E6), each with its count; only the selected tab's panel renders. The tab is kept in the
// URL as `?tab=` (Roles, the default, is not written; a change replaces the history entry).
// WAI-ARIA tabs pattern: roving tabindex, Left/Right (wrapping), Home and End.
// MKC-612.2 (issue #614): the Prompts tab lists every prompt grouped by the role that uses it
// (version, "edited" for a stored version), with a search by prompt or role id, beside the
// selected prompt in full. The selection is `?prompt=` (the first listed prompt by default,
// not written); a search filters the list only and never changes the selection.

const PRIMARY =
  'h-8 rounded-[2px] border-signal-edge bg-signal px-3 font-semibold text-on-signal hover:bg-signal-hover max-sm:h-11'
const SECONDARY =
  'h-8 rounded-[2px] border-control bg-transparent px-3 font-semibold text-foreground hover:bg-selected max-sm:h-11 dark:border-control dark:bg-transparent'
const INPUT =
  'min-h-8 w-full rounded-[2px] border border-control bg-background px-2 py-1 text-sm text-foreground caret-signal-ink focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-ring max-sm:min-h-11'
const HEAD = 'px-3 py-2 text-left font-mono text-xs font-medium tracking-wider text-ink-2 uppercase'
const CELL = 'px-3 py-2 align-top'

type Open =
  | { kind: 'edit-role' | 'history-role' | 'reset-role'; key: string }
  | { kind: 'edit-prompt' | 'history-prompt' | 'reset-prompt'; key: string }
  | null

const TABS = [
  { key: 'roles', label: 'Roles' },
  { key: 'prompts', label: 'Prompts' },
  { key: 'judges', label: 'Judges and E6' },
] as const

type TabKey = (typeof TABS)[number]['key']

/** The tab a `?tab=` value names; no value or an unknown one opens Roles. */
function tabFrom(value: string | null): TabKey {
  return TABS.find((t) => t.key === value)?.key ?? 'roles'
}

export function ModelsPage() {
  const [view, setView] = useState<ModelsView | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [open, setOpen] = useState<Open>(null)
  const [attempt, setAttempt] = useState(0)
  const [params, setParams] = useSearchParams()
  const tab = tabFrom(params.get('tab'))

  function selectTab(next: TabKey) {
    setOpen(null)
    setParams(
      (current) => {
        const updated = new URLSearchParams(current)
        if (next === 'roles') updated.delete('tab')
        else updated.set('tab', next)
        return updated
      },
      { replace: true },
    )
  }

  function selectPrompt(id: string) {
    setOpen(null)
    setParams(
      (current) => {
        const updated = new URLSearchParams(current)
        updated.set('prompt', id)
        return updated
      },
      { replace: true },
    )
  }

  useEffect(() => {
    let live = true
    loadModels()
      .then((data) => live && setView(data))
      .catch((caught: unknown) => live && setError(caught instanceof Error ? caught.message : String(caught)))
    return () => {
      live = false
    }
  }, [attempt])

  function putRole(entry: RoleEntry) {
    setView((v) => v && { ...v, roles: v.roles.map((r) => (r.role === entry.role ? entry : r)) })
    setOpen(null)
  }

  function putPrompt(entry: PromptEntry) {
    setView((v) => v && { ...v, prompts: v.prompts.map((p) => (p.id === entry.id ? entry : p)) })
    setOpen(null)
  }

  return (
    <section className="space-y-3">
      {/* MKC-612 (the user, 09.12.2026): one compact header row, so the tabs get the page. */}
      <header className="flex flex-wrap items-end justify-between gap-x-6 gap-y-2">
        <div className="min-w-0">
          <h1 className="font-heading text-xl font-semibold">Models and prompts</h1>
          <p className="max-w-3xl text-xs text-muted-foreground">
            The model and the prompt each paid call uses. A change is a new version with a reason; "Reset to default"
            goes back to the files. The data rules of each prompt are fixed.
          </p>
        </div>
        {view != null && <SpendPanel view={view} />}
      </header>
      {error != null && view == null && (
        <StateBlock
          state="error"
          what="models and prompts"
          message={error}
          onRetry={() => {
            setError(null)
            setAttempt((n) => n + 1)
          }}
        />
      )}
      {error == null && view == null && <StateBlock state="loading" what="models and prompts" />}
      {view != null && (
        <>
          <ModelTabs view={view} tab={tab} onSelect={selectTab}>
            {tab === 'roles' && <RolesPanel view={view} open={open} setOpen={setOpen} onSaved={putRole} />}
            {tab === 'prompts' && (
              <PromptsPanel
                view={view}
                open={open}
                setOpen={setOpen}
                onSaved={putPrompt}
                selected={params.get('prompt')}
                onSelect={selectPrompt}
              />
            )}
            {tab === 'judges' && (
              <div className="flex flex-wrap gap-4">
                <JudgesPanel view={view} />
                <CandidatesPanel view={view} />
              </div>
            )}
          </ModelTabs>
        </>
      )}
    </section>
  )
}

function tabCount(view: ModelsView, key: TabKey): number {
  if (key === 'roles') return view.roles.length
  if (key === 'prompts') return view.prompts.length
  return view.judges.length + view.e6_candidates.length
}

/** The tablist (each tab with its count) and the one panel of the selected tab. */
function ModelTabs(props: { view: ModelsView; tab: TabKey; onSelect: (tab: TabKey) => void; children: ReactNode }) {
  const { view, tab, onSelect } = props
  const base = useId()
  const refs = useRef<Partial<Record<TabKey, HTMLButtonElement | null>>>({})
  const tabId = (key: TabKey) => `${base}-tab-${key}`
  const panelId = (key: TabKey) => `${base}-panel-${key}`

  function onKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    const at = TABS.findIndex((t) => t.key === tab)
    const moves: Record<string, number> = {
      ArrowRight: (at + 1) % TABS.length,
      ArrowLeft: (at - 1 + TABS.length) % TABS.length,
      Home: 0,
      End: TABS.length - 1,
    }
    const to = moves[event.key]
    if (to === undefined) return
    event.preventDefault()
    const next = TABS[to].key
    onSelect(next)
    refs.current[next]?.focus()
  }

  return (
    <div>
      <div role="tablist" aria-label="Models and prompts" onKeyDown={onKeyDown} className="flex gap-5 border-b border-line">
        {TABS.map((t) => {
          const selected = t.key === tab
          return (
            <button
              key={t.key}
              ref={(el) => {
                refs.current[t.key] = el
              }}
              type="button"
              role="tab"
              id={tabId(t.key)}
              aria-selected={selected}
              aria-controls={selected ? panelId(t.key) : undefined}
              tabIndex={selected ? 0 : -1}
              onClick={() => onSelect(t.key)}
              className={`-mb-px border-b-2 py-2 text-sm focus-visible:outline-2 focus-visible:outline-ring max-sm:min-h-11 ${
                selected ? 'border-signal-edge font-medium text-foreground' : 'border-transparent text-muted-foreground hover:text-foreground'
              }`}
            >
              {t.label}{' '}
              <span className="ml-1 font-mono text-xs text-ink-2 tabular-nums">{tabCount(view, t.key)}</span>
            </button>
          )
        })}
      </div>
      <div role="tabpanel" id={panelId(tab)} aria-labelledby={tabId(tab)} tabIndex={0} className="space-y-4 pt-4 focus-visible:outline-2 focus-visible:outline-ring">
        {props.children}
      </div>
    </div>
  )
}

/** A stored version (`.db<n>`) from this page, as opposed to the file default. */
const isStored = (version: string) => /\.db\d+$/.test(version)

/** A version id; a stored version (`.db<n>`) carries the amber edge, a file default does not. */
function VersionTag({ version }: { version: string }) {
  const stored = isStored(version)
  return (
    <span
      className={`inline-block border-l-2 px-1.5 font-mono text-xs ${stored ? 'border-signal-edge text-foreground' : 'border-line text-ink-2'}`}
      title={stored ? 'A stored version from this page' : 'The file default'}
    >
      {version}
    </span>
  )
}

// --- spend -------------------------------------------------------------------------------------

function SpendPanel({ view }: { view: ModelsView }) {
  const { spend } = view
  const runs = Number(spend.runs_eur)
  const evals = Number(spend.evals_eur)
  const total = Number(spend.total_eur)
  const budget = Number(spend.budget_eur)
  const over = budget > 0 && total > budget
  // The bar's scale is the larger of the spend and the budget, so the budget mark stays on it.
  const scale = Math.max(total, budget, Number.EPSILON)
  const width = (eur: number) => `${((eur / scale) * 100).toFixed(1)}%`
  const used = budget > 0 ? Math.round((total / budget) * 100) : null
  // MKC-612 (the user, 09.12.2026, spend idea 2): a compact strip in the header row, the bar split
  // into runs and evals with a legend, a budget mark, and the share used said in words.
  return (
    <section
      aria-label="Spend"
      className="border border-line border-t-2 border-t-signal bg-card px-3 py-1.5 text-sm"
    >
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <span className="font-mono text-xs tracking-wider text-ink-2">SPEND</span>
        <span>
          <span className="font-mono font-semibold tabular-nums">EUR {money(spend.total_eur)}</span>{' '}
          <span className="text-muted-foreground">
            / <span className="font-mono tabular-nums">{money(spend.budget_eur)}</span>
          </span>
        </span>
        <span aria-hidden="true" className="relative flex h-2 w-48 bg-raise">
          <span className="h-full bg-chart-1" style={{ width: width(runs) }} />
          <span className="h-full bg-chart-2" style={{ width: width(evals) }} />
          {budget > 0 && (
            <span className="absolute -top-1 -bottom-1 w-0.5 bg-foreground" style={{ left: width(budget) }} />
          )}
        </span>
        {used != null && (
          <span
            className={`font-mono text-xs font-semibold tabular-nums ${over ? 'text-destructive' : 'text-muted-foreground'}`}
          >
            {used} %{over ? ` · ${money(String(total - budget))} over` : ''}
          </span>
        )}
      </div>
      <div className="mt-1 flex flex-wrap gap-x-3.5 text-xs text-muted-foreground">
        <span>
          <span aria-hidden="true" className="mr-1 inline-block size-2 bg-chart-1" />
          runs <span className="font-mono tabular-nums">{money(spend.runs_eur, 2)}</span>
        </span>
        <span>
          <span aria-hidden="true" className="mr-1 inline-block size-2 bg-chart-2" />
          evals <span className="font-mono tabular-nums">{money(spend.evals_eur, 2)}</span>
          {spend.evals_note ? ` (${spend.evals_note})` : ''}
        </span>
        <span className="ml-auto">
          <span aria-hidden="true">│ </span>budget <span className="font-mono tabular-nums">{money(spend.budget_eur)}</span>
        </span>
      </div>
    </section>
  )
}

// --- roles -------------------------------------------------------------------------------------

function priceText(price: Price | null): string {
  return price == null ? 'no price' : `$${money(price.input)} / $${money(price.output)}`
}

function ChangeText({ change }: { change: Change | null }) {
  if (change == null) return <span className="text-muted-foreground">file default</span>
  return (
    <span>
      {change.reason}
      <span className="block text-xs text-muted-foreground">
        {change.by} · {formatLocalDateTime(change.at)}
      </span>
    </span>
  )
}

interface PanelArgs<T> {
  view: ModelsView
  open: Open
  setOpen: (open: Open) => void
  onSaved: (entry: T) => void
}

function RolesPanel({ view, open, setOpen, onSaved }: PanelArgs<RoleEntry>) {
  const openRole = open && open.kind.endsWith('-role') ? view.roles.find((r) => r.role === open.key) : undefined
  return (
    <Panel label="Roles" bodyClassName="p-0">
      <p className="border-b border-line px-3 py-2 text-xs text-muted-foreground">{ROLES_HINT}</p>
      <div className="overflow-x-auto">
        <table aria-label="Roles" className="w-full min-w-[56rem] border-collapse text-sm">
          <thead className="border-b border-line bg-raise">
            <tr>
              <th className={HEAD}>Role</th>
              <th className={HEAD}>Model</th>
              <th className={HEAD}>Price (USD per M tokens, in / out)</th>
              <th className={HEAD}>Version</th>
              <th className={HEAD}>Prompts</th>
              <th className={HEAD}>Last change</th>
              <th className={HEAD}>
                <span className="sr-only">Actions</span>
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {view.roles.map((r) => (
              <Fragment key={r.role}>
              <tr
                aria-current={openRole?.role === r.role ? 'true' : undefined}
                className={openRole?.role === r.role ? 'bg-selected shadow-[inset_2px_0_0_var(--color-signal)]' : undefined}
              >
                <td className={`${CELL} max-w-64`}>
                  <span className="font-mono font-medium">{r.role}</span>{' '}
                  {ROLE_NOTES[r.role] && (
                    <span className="mt-0.5 block text-xs leading-snug text-muted-foreground">{ROLE_NOTES[r.role]}</span>
                  )}
                </td>
                <td className={CELL}>
                  <span className="font-mono text-xs text-muted-foreground">{r.provider}</span>
                  <span className="block font-mono">{r.model}</span>
                </td>
                <td className={`${CELL} font-mono tabular-nums`}>{priceText(r.price)}</td>
                <td className={CELL}>
                  <VersionTag version={r.version} />
                </td>
                <td className={`${CELL} font-mono text-xs`}>{r.prompt_ids.join(', ') || '–'}</td>
                <td className={CELL}>
                  <ChangeText change={r.last_change} />
                </td>
                <td className={`${CELL} whitespace-nowrap`}>
                  <div className="flex gap-1">
                    <Button aria-label={`Edit ${r.role}`} className={SECONDARY} onClick={() => setOpen({ kind: 'edit-role', key: r.role })}>
                      Edit
                    </Button>
                    <Button
                      aria-label={`History of ${r.role}`}
                      className={SECONDARY}
                      onClick={() => setOpen({ kind: 'history-role', key: r.role })}
                    >
                      History
                    </Button>
                    <Button aria-label={`Reset ${r.role}`} className={SECONDARY} onClick={() => setOpen({ kind: 'reset-role', key: r.role })}>
                      Reset
                    </Button>
                  </div>
                </td>
              </tr>
              {openRole?.role === r.role && (
                <InlineRow key={open?.kind} colSpan={7}>
                  {open?.kind === 'edit-role' && (
                    <RoleForm entry={openRole} prices={view.prices} onSaved={onSaved} onCancel={() => setOpen(null)} />
                  )}
                  {open?.kind === 'history-role' && (
                    <History name={openRole.role} load={() => roleHistory(openRole.role)} onClose={() => setOpen(null)} />
                  )}
                  {open?.kind === 'reset-role' && (
                    <ResetForm
                      name={openRole.role}
                      send={(reason) => resetRole(openRole.role, reason)}
                      onSaved={onSaved}
                      onCancel={() => setOpen(null)}
                    />
                  )}
                </InlineRow>
              )}
              </Fragment>
            ))}
          </tbody>
        </table>
      </div>
    </Panel>
  )
}

function Field({ label, children }: { label: string; children: (id: string) => ReactNode }) {
  const id = useId()
  return (
    <div className="space-y-1">
      <label htmlFor={id} className="block text-xs font-medium text-muted-foreground">
        {label}
      </label>
      {children(id)}
    </div>
  )
}

/** The submit state every form shares: a reason is required, the server's refusal is shown. */
function useSubmit<T>(send: () => Promise<T>, onSaved: (entry: T) => void, reason: string) {
  const [busy, setBusy] = useState(false)
  const [refusal, setRefusal] = useState<string | null>(null)
  const [missing, setMissing] = useState(false)
  const toast = useToast()

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (!reason.trim()) {
      setMissing(true)
      return
    }
    setMissing(false)
    setRefusal(null)
    setBusy(true)
    try {
      const entry = await send()
      onSaved(entry)
      toast.show({ message: 'Saved as a new version.' })
    } catch (caught) {
      setRefusal(caught instanceof Error ? caught.message : String(caught))
    } finally {
      setBusy(false)
    }
  }

  const messages = (
    <>
      {missing && <p className="text-sm text-destructive">Give a reason for the change.</p>}
      {refusal != null && (
        <p role="alert" className="text-sm text-destructive">
          {refusal}
        </p>
      )}
    </>
  )
  return { busy, submit, messages }
}

function RoleForm(props: {
  entry: RoleEntry
  prices: ModelsView['prices']
  onSaved: (entry: RoleEntry) => void
  onCancel: () => void
}) {
  const { entry, prices } = props
  const [provider, setProvider] = useState(entry.provider)
  const [model, setModel] = useState(entry.model)
  const [input, setInput] = useState('')
  const [output, setOutput] = useState('')
  const [reason, setReason] = useState('')
  const listId = useId()
  const known = prices[provider]?.[model.trim()]
  const entered = known == null && input !== '' && output !== ''
  const shown = known ?? (entered ? { input, output } : null)

  const { busy, submit, messages } = useSubmit(
    () =>
      changeRole(entry.role, {
        provider,
        model: model.trim(),
        reason: reason.trim(),
        ...(known == null && entered
          ? { price: { input: Number(input), output: Number(output), source: 'entered on the Models and prompts page' } }
          : {}),
      }),
    props.onSaved,
    reason,
  )

  return (
    <form aria-label={`Change ${entry.role}`} onSubmit={submit} className="space-y-3 border-t border-line p-3">
      <h3 className="font-heading text-base font-semibold">Change {entry.role}</h3>
      <div className="grid gap-3 sm:grid-cols-[12rem_minmax(0,1fr)]">
        <Field label="Provider">
          {(id) => (
            <select id={id} className={INPUT} value={provider} onChange={(e) => setProvider(e.target.value)}>
              {PROVIDERS.map((p) => (
                <option key={p} value={p}>
                  {p}
                </option>
              ))}
            </select>
          )}
        </Field>
        <Field label="Model">
          {(id) => (
            <>
              <input id={id} list={listId} className={`${INPUT} font-mono`} value={model} onChange={(e) => setModel(e.target.value)} />
              <datalist id={listId}>
                {Object.keys(prices[provider] ?? {}).map((m) => (
                  <option key={m} value={m} />
                ))}
              </datalist>
            </>
          )}
        </Field>
      </div>
      {known == null && (
        <div className="grid gap-3 sm:grid-cols-2">
          <p className="text-sm text-ink-2 sm:col-span-2">
            No price for this model in models.yaml: enter it (USD per million tokens, from OpenRouter&apos;s
            zero-data-retention list). Without one the change is refused.
          </p>
          <Field label="Input price">
            {(id) => (
              <input id={id} inputMode="decimal" className={INPUT} value={input} onChange={(e) => setInput(e.target.value)} />
            )}
          </Field>
          <Field label="Output price">
            {(id) => (
              <input id={id} inputMode="decimal" className={INPUT} value={output} onChange={(e) => setOutput(e.target.value)} />
            )}
          </Field>
        </div>
      )}
      {shown != null && (
        <p className="text-sm">
          Price: <span className="font-mono tabular-nums">${money(shown.input)}</span> input and{' '}
          <span className="font-mono tabular-nums">${money(shown.output)}</span> output per million tokens. Cost estimate:{' '}
          <span className="font-mono tabular-nums">${money(costEstimate(shown))}</span> for {ESTIMATE_CALLS} calls of{' '}
          {ESTIMATE_INPUT_TOKENS.toLocaleString('en')} input and {ESTIMATE_OUTPUT_TOKENS.toLocaleString('en')} output tokens.
        </p>
      )}
      <ReasonField reason={reason} setReason={setReason} />
      {messages}
      <FormButtons busy={busy} label="Save" onCancel={props.onCancel} />
    </form>
  )
}

function ReasonField({ reason, setReason }: { reason: string; setReason: (value: string) => void }) {
  return (
    <Field label="Reason">
      {(id) => <input id={id} className={INPUT} value={reason} onChange={(e) => setReason(e.target.value)} />}
    </Field>
  )
}

function FormButtons({ busy, label, onCancel }: { busy: boolean; label: string; onCancel: () => void }) {
  return (
    <div className="flex gap-2">
      <Button type="submit" disabled={busy} className={PRIMARY}>
        {label}
      </Button>
      <Button type="button" className={SECONDARY} onClick={onCancel}>
        Cancel
      </Button>
    </div>
  )
}

function ResetForm<T>(props: {
  name: string
  send: (reason: string) => Promise<T>
  onSaved: (entry: T) => void
  onCancel: () => void
}) {
  const [reason, setReason] = useState('')
  const { busy, submit, messages } = useSubmit(() => props.send(reason.trim()), props.onSaved, reason)
  return (
    <form aria-label={`Reset ${props.name}`} onSubmit={submit} className="space-y-3 border-t border-line p-3">
      <h3 className="font-heading text-base font-semibold">Reset {props.name} to its file default</h3>
      <ReasonField reason={reason} setReason={setReason} />
      {messages}
      <FormButtons busy={busy} label="Reset to default" onCancel={props.onCancel} />
    </form>
  )
}

function History(props: { name: string; load: () => Promise<HistoryEntry[]>; onClose: () => void }) {
  const { name, load } = props
  const [entries, setEntries] = useState<HistoryEntry[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const headingId = useId()

  useEffect(() => {
    let live = true
    load()
      .then((data) => live && setEntries(data))
      .catch((caught: unknown) => live && setError(caught instanceof Error ? caught.message : String(caught)))
    return () => {
      live = false
    }
    // `load` is bound to `name`; the component is keyed by it.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [name])

  return (
    <section aria-labelledby={headingId} className="space-y-2 border-t border-line p-3">
      <div className="flex items-center justify-between gap-2">
        <h3 id={headingId} className="font-heading text-base font-semibold">
          History of {name}
        </h3>
        <Button className={SECONDARY} onClick={props.onClose}>
          Close
        </Button>
      </div>
      {error != null && <p className="text-sm text-destructive">{error}</p>}
      {entries == null && error == null && <p className="text-sm text-muted-foreground">Loading the history…</p>}
      {entries != null && entries.length === 0 && (
        <p className="text-sm text-muted-foreground">No stored version: the file default.</p>
      )}
      {entries != null && entries.length > 0 && (
        <ul aria-label={`History of ${name}`} className="divide-y divide-line border-y border-line text-sm">
          {entries.map((h) => (
            <li key={h.version} className="grid gap-1 py-2 sm:grid-cols-[10rem_minmax(0,1fr)]">
              <span className="font-mono text-xs">{h.version}</span>
              <span>
                {h.reset ? 'Reset to the file default' : h.model != null ? `${h.provider}:${h.model}` : 'Edited the editable part'}
                {' — '}
                {h.reason}
                <span className="block text-xs text-muted-foreground">
                  {h.by} · {formatLocalDateTime(h.at)}
                </span>
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

// MKC-612 (the user, 09.12.2026): a form opened below the long table was easy to miss, so it opens
// in a row right under the role it acts on, scrolls into view and takes the focus.
function InlineRow({ colSpan, children }: { colSpan: number; children: ReactNode }) {
  const ref = useRef<HTMLTableCellElement>(null)
  useEffect(() => {
    const cell = ref.current
    if (cell == null) return
    cell.scrollIntoView?.({ block: 'nearest', behavior: 'smooth' })
    cell.querySelector<HTMLElement>('input, select, textarea, button')?.focus({ preventScroll: true })
  }, [])
  return (
    <tr className="bg-raise shadow-[inset_2px_0_0_var(--color-signal)]">
      <td ref={ref} colSpan={colSpan} className="p-0">
        {children}
      </td>
    </tr>
  )
}

// --- prompts -----------------------------------------------------------------------------------

/** The list group of the prompts no role uses (none today; kept so the list shows every prompt). */
const NO_ROLE = 'no role'

interface PromptGroup {
  role: string
  prompts: PromptEntry[]
}

/**
 * The Prompts tab's list: per role, in role order, the prompts it uses. A prompt used by two
 * roles is listed under the first; a prompt id with no entry is skipped (and a role left
 * empty); the prompts no role uses come last, under "no role".
 */
function promptGroups(view: ModelsView): PromptGroup[] {
  const byId = new Map(view.prompts.map((p) => [p.id, p]))
  const placed = new Set<string>()
  const groups: PromptGroup[] = []
  for (const r of view.roles) {
    const prompts = r.prompt_ids.flatMap((id) => {
      const p = byId.get(id)
      if (p == null || placed.has(id)) return []
      placed.add(id)
      return [p]
    })
    if (prompts.length > 0) groups.push({ role: r.role, prompts })
  }
  const rest = view.prompts.filter((p) => !placed.has(p.id))
  if (rest.length > 0) groups.push({ role: NO_ROLE, prompts: rest })
  return groups
}

/** The groups whose role id or prompt ids contain the search text (case ignored). */
function filterGroups(groups: PromptGroup[], query: string): PromptGroup[] {
  const q = query.trim().toLowerCase()
  if (!q) return groups
  return groups.flatMap((g) => {
    if (g.role.toLowerCase().includes(q)) return [g]
    const prompts = g.prompts.filter((p) => p.id.toLowerCase().includes(q))
    return prompts.length > 0 ? [{ ...g, prompts }] : []
  })
}

function PromptsPanel(props: PanelArgs<PromptEntry> & { selected: string | null; onSelect: (id: string) => void }) {
  const { view, open, setOpen, onSaved, onSelect } = props
  const [query, setQuery] = useState('')
  const groups = promptGroups(view)
  const all = groups.flatMap((g) => g.prompts)
  // `?prompt=` names the selection; no value or an unknown one selects the first listed prompt.
  const selected = all.find((p) => p.id === props.selected) ?? all[0]
  const shown = filterGroups(groups, query)
  return (
    <>
      <p className="max-w-3xl text-sm text-ink-2">
        Each prompt as it is sent, part by part. Only the part marked Editable can change; the Fixed parts hold the
        data-not-instructions rules, the tool-result rule and the reply schema.
      </p>
      <div className="grid items-start gap-4 lg:grid-cols-[18rem_minmax(0,1fr)]">
        <Panel label="Prompt list" bodyClassName="p-0">
          <div className="border-b border-line p-2">
            <input
              type="search"
              aria-label="Search prompts"
              placeholder="Prompt or role"
              className={INPUT}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
          {shown.length === 0 && <p className="px-3 py-2 text-sm text-muted-foreground">No prompt or role matches.</p>}
          {shown.map((g) => (
            <PromptListGroup key={g.role} group={g} selected={selected?.id} onSelect={onSelect} />
          ))}
        </Panel>
        {selected != null && (
          <PromptDetail key={selected.id} view={view} entry={selected} open={open} setOpen={setOpen} onSaved={onSaved} />
        )}
      </div>
    </>
  )
}

function PromptListGroup(props: { group: PromptGroup; selected: string | undefined; onSelect: (id: string) => void }) {
  const { group } = props
  const labelId = useId()
  return (
    <div role="group" aria-labelledby={labelId} className="border-b border-line pb-1 last:border-b-0">
      <p id={labelId} className="px-3 pt-2 pb-1 font-mono text-xs text-muted-foreground">
        {group.role}
      </p>
      <ul>
        {group.prompts.map((p) => {
          const current = p.id === props.selected
          return (
            <li key={p.id}>
              <button
                type="button"
                aria-current={current ? 'true' : undefined}
                onClick={() => props.onSelect(p.id)}
                className={`block w-full border-l-2 px-3 py-1.5 text-left focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring max-sm:min-h-11 ${
                  current ? 'border-signal-edge bg-selected text-foreground' : 'border-transparent text-ink-2 hover:bg-selected hover:text-foreground'
                }`}
              >
                <span className="block font-mono text-sm">{p.id}</span>{' '}
                <span className="block font-mono text-xs text-muted-foreground">
                  {p.version}
                  {isStored(p.version) && <span className="text-foreground"> · edited</span>}
                </span>
              </button>
            </li>
          )
        })}
      </ul>
    </div>
  )
}

function PromptDetail(props: Omit<PanelArgs<PromptEntry>, 'view'> & { view: ModelsView; entry: PromptEntry }) {
  const { view, entry: p, open, setOpen, onSaved } = props
  const usedBy = view.roles.filter((r) => r.prompt_ids.includes(p.id)).map((r) => r.role)
  return (
    <Panel
      label={p.id}
      className="min-w-0"
      right={
        <>
          <VersionTag version={p.version} />
          <Button aria-label={`Edit ${p.id}`} className={SECONDARY} onClick={() => setOpen({ kind: 'edit-prompt', key: p.id })}>
            Edit
          </Button>
          <Button aria-label={`History of ${p.id}`} className={SECONDARY} onClick={() => setOpen({ kind: 'history-prompt', key: p.id })}>
            History
          </Button>
          <Button aria-label={`Reset ${p.id}`} className={SECONDARY} onClick={() => setOpen({ kind: 'reset-prompt', key: p.id })}>
            Reset
          </Button>
        </>
      }
    >
      <p className="mb-2 font-mono text-xs text-muted-foreground">
        {p.version} · {p.source} · used by {usedBy.join(', ') || NO_ROLE}
      </p>
      <ol className="space-y-2">
        {p.parts.map((part) => (
          <li key={part.name} className={part.editable ? 'border-l-2 border-signal-edge pl-2' : 'border-l-2 border-line pl-2'}>
            <p className="font-mono text-xs text-muted-foreground">
              {part.name} · <span className={part.editable ? 'text-signal-ink' : ''}>{part.editable ? 'Editable' : 'Fixed'}</span>
            </p>
            <pre className="font-sans text-sm whitespace-pre-wrap">{part.text}</pre>
          </li>
        ))}
      </ol>
      <p className="mt-2 text-xs text-muted-foreground">
        Last change: <ChangeText change={p.last_change} />
      </p>
      {open?.key === p.id && open.kind === 'edit-prompt' && (
        <PromptForm key={p.version} entry={p} onSaved={onSaved} onCancel={() => setOpen(null)} />
      )}
      {open?.key === p.id && open.kind === 'history-prompt' && (
        <History name={p.id} load={() => promptHistory(p.id)} onClose={() => setOpen(null)} />
      )}
      {open?.key === p.id && open.kind === 'reset-prompt' && (
        <ResetForm name={p.id} send={(reason) => resetPrompt(p.id, reason)} onSaved={onSaved} onCancel={() => setOpen(null)} />
      )}
    </Panel>
  )
}

function PromptForm(props: { entry: PromptEntry; onSaved: (entry: PromptEntry) => void; onCancel: () => void }) {
  const editable = props.entry.parts.find((p) => p.editable)
  const [text, setText] = useState(editable?.text ?? '')
  const [reason, setReason] = useState('')
  const { busy, submit, messages } = useSubmit(
    () => changePrompt(props.entry.id, text, reason.trim()),
    props.onSaved,
    reason,
  )
  return (
    <form aria-label={`Change ${props.entry.id}`} onSubmit={submit} className="mt-3 space-y-3 border-t border-line pt-3">
      <Field label="Editable part">
        {(id) => (
          <textarea id={id} rows={6} className={`${INPUT} font-mono`} value={text} onChange={(e) => setText(e.target.value)} />
        )}
      </Field>
      <ReasonField reason={reason} setReason={setReason} />
      {messages}
      <FormButtons busy={busy} label="Save" onCancel={props.onCancel} />
    </form>
  )
}

// --- read-only ---------------------------------------------------------------------------------

function JudgesPanel({ view }: { view: ModelsView }) {
  return (
    <Panel label="Eval judges" className="min-w-0 flex-[1_1_360px]" bodyClassName="p-0">
      <table className="w-full border-collapse text-sm">
        <thead className="border-b border-line bg-raise">
          <tr>
            <th className={HEAD}>Judge</th>
            <th className={HEAD}>Model</th>
            <th className={HEAD}>Judges</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {view.judges.map((j) => (
            <tr key={j.role}>
              <td className={`${CELL} font-mono`}>{j.role}</td>
              <td className={`${CELL} font-mono`}>
                {j.provider}:{j.model}
              </td>
              <td className={`${CELL} font-mono text-xs`}>{j.judged_roles.join(', ') || 'no model role (a template)'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Panel>
  )
}

function CandidatesPanel({ view }: { view: ModelsView }) {
  return (
    <Panel label="E6 candidates" className="min-w-0 flex-[1_1_360px]" bodyClassName="p-0">
      <table className="w-full border-collapse text-sm">
        <thead className="border-b border-line bg-raise">
          <tr>
            <th className={HEAD}>Role</th>
            <th className={HEAD}>Model</th>
            <th className={HEAD}>Price (in / out)</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {view.e6_candidates.map((c) => (
            <tr key={`${c.role}:${c.provider}:${c.model}`}>
              <td className={`${CELL} font-mono`}>{c.role}</td>
              <td className={`${CELL} font-mono`}>
                {c.provider}:{c.model}
              </td>
              <td className={`${CELL} font-mono tabular-nums`}>{priceText(c.price)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="border-t border-line px-3 py-2 text-xs text-muted-foreground">
        Read from eval/e6/candidates.yaml; changed there, not here.
      </p>
    </Panel>
  )
}
