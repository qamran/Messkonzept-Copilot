import { Panel } from '@/components/ui/panel'
import { type BackupStatus, megabytes, type Usage, when } from '@/lib/runs'

// MKC-40 (feature 57): the backup status and the database and storage usage beside the runs.
// A value the backend could not give is "unknown", never a made-up number. Storage counts the
// stored blobs (large tool outputs); operator PDFs are never stored there.
// MKC-595.8: shown in a Panel, keys in mono muted on hairline rows.

function backupText(backup: BackupStatus | null | undefined): string {
  if (backup === undefined) return 'loading'
  if (backup === null) return 'unknown'
  const last = backup.last_success
  const since = last ? `last success ${when(last.finished_at ?? last.started_at)}` : 'no successful run'
  return `${backup.stale ? 'stale' : backup.state}, ${since}`
}

type Props = { backup: BackupStatus | null | undefined; usage: Usage | undefined }

const KEY = 'py-1.5 pr-4 font-mono text-xs tracking-wider text-muted-foreground uppercase'

export function StatusPanel({ backup, usage }: Props) {
  return (
    <Panel label="System status">
      <dl className="grid grid-cols-[max-content_1fr] text-sm [&>*:not(:nth-last-child(-n+2))]:border-b [&>*]:border-line">
        <dt className={KEY}>Backup</dt>
        <dd className="py-1.5">{backupText(backup)}</dd>
        <dt className={KEY}>Database</dt>
        <dd className="py-1.5 font-mono">{usage ? megabytes(usage.database_bytes) : 'loading'}</dd>
        <dt className={KEY}>Stored blobs</dt>
        <dd className="py-1.5 font-mono">{usage ? megabytes(usage.storage_bytes) : 'loading'}</dd>
      </dl>
    </Panel>
  )
}
