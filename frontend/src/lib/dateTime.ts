// MKC-595.12 (the user's browser check, item 19): timestamps read as local "dd.MM.yyyy HH:mm".

const two = (n: number) => String(n).padStart(2, '0')

/** An ISO timestamp as local "dd.MM.yyyy HH:mm"; a value that is no date stays as it is. */
export function formatLocalDateTime(iso: string): string {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  return `${two(date.getDate())}.${two(date.getMonth() + 1)}.${date.getFullYear()} ${two(date.getHours())}:${two(date.getMinutes())}`
}
