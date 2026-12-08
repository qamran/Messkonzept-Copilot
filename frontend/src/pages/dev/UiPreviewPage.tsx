// MKC-595: temporary preview, removed in MKC-595.12
import { useState } from 'react'

import {
  ChipGroup,
  KeyValueTable,
  LbsCode,
  OptionGroup,
  Panel,
  StateBlock,
  StatusBadge,
  Toast,
  ToastProvider,
  useToast,
  type StatusVariant,
} from '@/components/ui'

const VARIANTS: StatusVariant[] = ['awaiting', 'needsReview', 'stopped', 'running', 'done', 'failed']

function ToastTrigger() {
  const { show } = useToast()
  return (
    <button
      type="button"
      className="h-8 border border-control px-3 text-sm hover:bg-selected"
      onClick={() => show({ message: 'Record approved.', action: { label: 'Undo', onClick: () => {} } })}
    >
      Show a toast
    </button>
  )
}

/** Every shared component and variant on one dev-only page (switch themes in the header). */
export default function UiPreviewPage() {
  const [generation, setGeneration] = useState('pv')
  const [filter, setFilter] = useState('all')
  return (
    <ToastProvider>
      <div className="space-y-6">
        <h1 className="text-xl font-semibold">UI preview (dev only)</h1>

        <Panel label="OptionGroup" right={<span className="font-mono text-xs text-muted-foreground">36 / 44 px</span>}>
          <OptionGroup
            label="Generation"
            name="preview-generation"
            hint="What the site produces besides consumption."
            options={[
              { value: 'pv', label: 'PV' },
              { value: 'storage', label: 'PV + storage' },
              { value: 'none', label: 'None' },
            ]}
            value={generation}
            onChange={setGeneration}
          />
        </Panel>

        <Panel label="ChipGroup">
          <ChipGroup
            label="Provenance"
            name="preview-filter"
            options={[
              { value: 'all', label: 'All' },
              { value: 'stated', label: 'Stated' },
              { value: 'inferred', label: 'Inferred' },
              { value: 'open', label: 'Open questions' },
            ]}
            value={filter}
            onChange={setFilter}
          />
        </Panel>

        <Panel label="StatusBadge">
          <div className="flex flex-wrap gap-2">
            {VARIANTS.map((v) => (
              <StatusBadge key={v} variant={v} />
            ))}
          </div>
        </Panel>

        <Panel label="LbsCode">
          <div className="flex flex-col gap-2">
            <LbsCode code="9991000000044" provenance="stated" />
            <LbsCode code="9991000000052" provenance="inferred" />
          </div>
        </Panel>

        <Panel label="KeyValueTable">
          <KeyValueTable
            rows={[
              { key: 'operator', value: 'Stromnetz Berlin' },
              { key: 'messkonzept', value: 'MK 2a: PV with full feed-in' },
              { key: 'lbs', value: <LbsCode code="9991000000044" provenance="stated" /> },
              { key: 'pages', value: 'p. 4, p. 7' },
            ]}
          />
        </Panel>

        <Panel label="Toast" right={<ToastTrigger />}>
          <div className="flex flex-col gap-2">
            <Toast message="Saved." />
            <Toast message="Record approved." action={{ label: 'Undo', onClick: () => {} }} onDismiss={() => {}} />
          </div>
        </Panel>

        <Panel label="StateBlock: loading">
          <StateBlock state="loading" what="catalogue" />
        </Panel>
        <Panel label="StateBlock: empty">
          <StateBlock state="empty" message="No records yet." action={{ label: 'Start a run', onClick: () => {} }} />
        </Panel>
        <Panel label="StateBlock: error">
          <StateBlock state="error" what="runs" message="Server error 500" onRetry={() => {}} />
        </Panel>
        <Panel label="StateBlock: error 401">
          <StateBlock state="error" what="runs" message="401 Unauthorized" status={401} onRetry={() => {}} />
        </Panel>
      </div>
    </ToastProvider>
  )
}
