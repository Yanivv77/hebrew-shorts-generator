import { act, renderHook } from '@testing-library/react'
import { beforeEach, expect, test, vi } from 'vitest'
import type { ApiKeyName } from './useApiKeys'

beforeEach(() => {
  localStorage.clear()
  vi.resetModules()
})

test('keys saved in one component reach every mounted component', async () => {
  const { saveApiKeys, useApiKeys } = await import('./useApiKeys')
  const { result } = renderHook(() => useApiKeys())
  act(() => saveApiKeys({ gemini: 'g' }))
  expect(result.current.gemini).toBe('g')
})

test.each<ApiKeyName>(['gemini', 'fal', 'elevenlabs', 'upload_post_key', 'upload_post_user'])(
  '%s survives a reload',
  async name => {
    const first = await import('./useApiKeys')
    first.saveApiKeys({ [name]: 'saved' })
    vi.resetModules()
    const reloaded = await import('./useApiKeys')
    const { result } = renderHook(() => reloaded.useApiKeys())
    expect(result.current[name]).toBe('saved')
  },
)
