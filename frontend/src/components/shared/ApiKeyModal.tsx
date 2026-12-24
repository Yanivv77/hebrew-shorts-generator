import { useState } from 'react'
import { type ApiKeyName, saveApiKeys, useApiKeys } from '../../hooks/useApiKeys'
import Modal from './Modal'

const FIELDS: { key: ApiKeyName; label: string; placeholder: string }[] = [
  { key: 'gemini', label: 'Gemini API Key', placeholder: 'AIza...' },
  { key: 'fal', label: 'FAL API Key', placeholder: 'fal-...' },
  { key: 'elevenlabs', label: 'ElevenLabs API Key', placeholder: 'sk_...' },
  { key: 'upload_post_key', label: 'Upload-Post API Key', placeholder: 'your-key' },
  { key: 'upload_post_user', label: 'Upload-Post User ID', placeholder: 'user-id' },
]

export default function ApiKeyModal({ onClose }: { onClose: () => void }) {
  const [local, setLocal] = useState(useApiKeys())

  function save() {
    saveApiKeys(local)
    onClose()
  }

  return (
    <Modal title="הגדרות מפתחות API" onClose={onClose}>
      <div className="space-y-4">
        {FIELDS.map(({ key, label, placeholder }) => (
          <div key={key}>
            <label htmlFor={`key-${key}`} className="block text-sm text-zinc-400 mb-1">{label}</label>
            <input
              id={`key-${key}`}
              type="password"
              value={local[key] || ''}
              placeholder={placeholder}
              onChange={e => setLocal(prev => ({ ...prev, [key]: e.target.value }))}
              className="w-full rounded-lg bg-zinc-800 border border-zinc-700 px-3 py-2 text-sm text-white placeholder:text-zinc-600 focus:outline-hidden focus:border-indigo-500"
            />
          </div>
        ))}
      </div>
      <button
        onClick={save}
        className="mt-6 w-full rounded-lg bg-indigo-600 hover:bg-indigo-500 py-2 text-sm font-medium text-white transition-colors"
      >
        שמור
      </button>
    </Modal>
  )
}
