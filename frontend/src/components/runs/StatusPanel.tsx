import { type BackupStatus, megabytes, type Usage, when } from '@/lib/runs'

// MKC-40 (feature 57): the backup status and the database and storage usage beside the runs.
// A value the backend could not give is "unknown", never a made-up number. Storage counts the
// stored blobs (large tool outputs); operator PDFs are never stored there.

function backupText(backup: BackupStatus | null | undefined): string {
  if (backup === undefined) return 'loading'
  if (backup === null) return 'unknown'
  const last = backup.last_success
  const since = last ? `last success ${when(last.finished_at ?? last.started_at)}` : 'no successful run'
  return `${backup.stale ? 'stale' : backup.state}, ${since}`
}

type Props = { backup: BackupStatus | null | undefined; usage: Usage | undefined }

export function StatusPanel({ backup, usage }: Props) {
  return (
    <dl className="grid grid-cols-[max-content_1fr] gap-x-4 gap-y-1 rounded-lg border p-3 text-sm">
      <dt className="text-muted-foreground">Backup</dt>
      <dd>{backupText(backup)}</dd>
      <dt className="text-muted-foreground">Database</dt>
      <dd>{usage ? megabytes(usage.database_bytes) : 'loading'}</dd>
      <dt className="text-muted-foreground">Stored blobs</dt>
      <dd>{usage ? megabytes(usage.storage_bytes) : 'loading'}</dd>
    </dl>
  )
}
