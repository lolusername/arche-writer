import { describe, expect, it } from 'vitest'
import { previewApproval, validScan, labelClass } from './domain'
import type { Scan, Version } from './types'

const source = {
  id: 'v-original',
  text_sha256: 'frozen-original-hash',
  scans: [],
} as unknown as Version
const result = {
  id: 'scan-one',
  version_id: source.id,
  text_sha256: source.text_sha256,
  label: 'Human',
} as Scan

describe('binding provider results to exact saved text', () => {
  it('never displays a previous score on a changed draft', () => {
    expect(
      validScan({ ...source, text_sha256: 'edited-text-hash', scans: [result] }),
    ).toBeUndefined()
  })
  it('rejects a misattached result, even when the text hash matches', () => {
    expect(validScan({ ...source, id: 'different-version', scans: [result] })).toBeUndefined()
  })
  it('uses the latest result only among the results for this exact version', () => {
    const latest = { ...result, id: 'scan-two', label: 'Mixed' }
    expect(
      validScan({ ...source, scans: [result, latest, { ...result, text_sha256: 'stale' }] }),
    ).toBe(latest)
  })
  it('does not imply a Human result when no provider classification exists', () => {
    expect(validScan(undefined)).toBeUndefined()
    expect(labelClass(undefined)).toBe('unscanned')
    expect(labelClass('unknown')).toBe('unscanned')
  })
})

describe('explicit scan reservation', () => {
  it('requires the full reserve, including the buffer, to fit the cap', () => {
    expect(previewApproval({ estimated_cents: 748, reserve_cents: 824 }, 800)).toBe(false)
    expect(previewApproval({ estimated_cents: 748, reserve_cents: 824 }, 824)).toBe(true)
  })
  it('does not add the price again to an already complete reservation', () => {
    expect(previewApproval({ estimated_cents: 40, reserve_cents: 44 }, 44)).toBe(true)
  })
  it('permits a confirmed zero-cost preview without payment approval', () => {
    expect(previewApproval({ estimated_cents: 0, reserve_cents: 0 }, 0)).toBe(true)
  })
  it.each([NaN, Infinity, -1, 1.2])('rejects an invalid cent amount: %s', (value) => {
    expect(previewApproval({ estimated_cents: 0, reserve_cents: value }, 100)).toBe(false)
    expect(previewApproval({ estimated_cents: value, reserve_cents: 0 }, 100)).toBe(false)
    expect(previewApproval({ estimated_cents: 0, reserve_cents: 0 }, value)).toBe(false)
  })
})
