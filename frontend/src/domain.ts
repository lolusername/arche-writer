import type { Job, Scan, Version } from './types'
export const activeJob = (job: Job) => job.status === 'queued' || job.status === 'running'
export const money = (cents: number) =>
  new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    minimumFractionDigits: 2,
  }).format((Number(cents) || 0) / 100)
export const validScan = (
  version: Version | undefined,
  selector?: string,
  id?: string,
): Scan | undefined =>
  version?.scans
    ?.filter(
      (scan) =>
        scan.version_id === version.id &&
        scan.text_sha256 === version.text_sha256 &&
        (!selector || scan.model_selector === selector) &&
        (!id || scan.id === id),
    )
    .at(-1)
export const labelClass = (label?: string) =>
  label?.toLowerCase() === 'human'
    ? 'human'
    : label?.toLowerCase() === 'mixed'
      ? 'mixed'
      : label?.toLowerCase() === 'ai'
        ? 'ai'
        : 'unscanned'
export function versionLabels(versions: Version[]) {
  const counts = { 'Reviewed version': 0, Rewrite: 0, 'Saved edit': 0 }
  const labels = new Map<string, string>()
  for (const version of versions) {
    if (version.kind === 'original') {
      labels.set(version.id, 'Original')
      continue
    }
    if (version.kind === 'plain') {
      const parent = labels.get(version.parent_id || '')
      labels.set(version.id, parent ? 'Plain text · ' + parent : 'Plain text')
      continue
    }
    const name =
      version.provenance?.strategy === 'frontier_review'
        ? 'Reviewed version'
        : version.kind === 'rewrite'
          ? 'Rewrite'
          : 'Saved edit'
    counts[name] += 1
    labels.set(version.id, name + ' ' + counts[name])
  }
  return labels
}
export function previewApproval(
  preview: { reserve_cents: number; estimated_cents: number },
  capCents: number,
) {
  return (
    [preview.reserve_cents, preview.estimated_cents, capCents].every(
      (v) => Number.isInteger(v) && v >= 0,
    ) && Math.max(preview.reserve_cents, preview.estimated_cents) <= capCents
  )
}
export const relativeDate = (date: string) => {
  const d = new Date(date)
  return Number.isNaN(+d)
    ? ''
    : new Intl.DateTimeFormat('en-US', {
        month: 'short',
        day: 'numeric',
        hour: 'numeric',
        minute: '2-digit',
      }).format(d)
}
