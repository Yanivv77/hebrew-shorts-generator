import { useSyncExternalStore } from 'react'

const KEY_NAMES = ['gemini', 'fal', 'elevenlabs', 'upload_post_key', 'upload_post_user'] as const
export type ApiKeyName = (typeof KEY_NAMES)[number]
export type ApiKeys = Partial<Record<ApiKeyName, string>>

const storageKey = (name: ApiKeyName) => `apikey_${name}`

let keys: ApiKeys = Object.fromEntries(KEY_NAMES.map(name => [name, localStorage.getItem(storageKey(name)) ?? '']))
const listeners = new Set<() => void>()

export function saveApiKeys(next: ApiKeys) {
  for (const name of KEY_NAMES) localStorage.setItem(storageKey(name), next[name] ?? '')
  keys = { ...next }
  for (const notify of listeners) notify()
}

function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

export function useApiKeys(): ApiKeys {
  return useSyncExternalStore(subscribe, () => keys)
}
