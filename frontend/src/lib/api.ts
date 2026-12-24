import type { ApiKeyName, ApiKeys } from '../hooks/useApiKeys'

export type Script = {
  title?: string
  hook_text?: string
  full_narration?: string
  actor_description?: string
  target_platform?: string
  style?: string
  duration_seconds?: number
  caption?: string
}

export type AnalyzeSource = { url: string } | { description: string }

export type JobResult = { video_url: string; gallery_id?: string }
type JobLog = { time: number; msg: string }
export type JobStatus =
  | { status: 'queued' | 'processing' | 'failed'; logs: JobLog[]; result: null }
  | { status: 'completed'; logs: JobLog[]; result: JobResult }

export type GalleryVideo = {
  id: string
  title: string
  video_url: string
  thumbnail_url: string
  product_name: string
  created_at: string
}

const KEY_HEADERS: Record<ApiKeyName, string> = {
  gemini: 'X-Gemini-Key',
  fal: 'X-Fal-Key',
  elevenlabs: 'X-Elevenlabs-Key',
  upload_post_key: 'X-Upload-Post-Key',
  upload_post_user: 'X-Upload-Post-User',
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, init)
  if (!res.ok) throw new Error((await res.text()) || `HTTP ${res.status}`)
  return res.json()
}

function post<T>(path: string, body: unknown, keys: ApiKeys): Promise<T> {
  const headers = new Headers({ 'Content-Type': 'application/json' })
  for (const [name, header] of Object.entries(KEY_HEADERS)) {
    const value = keys[name as ApiKeyName]
    if (value) headers.set(header, value)
  }
  return request(path, { method: 'POST', headers, body: JSON.stringify(body) })
}

export function analyzeProduct(source: AnalyzeSource, options: { language: string; actorGender: string }, keys: ApiKeys) {
  const body = { ...source, language: options.language, actor_gender: options.actorGender }
  return post<{ scripts: Script[] }>('/api/ugc/analyze', body, keys)
}

export function getActorOptions(actorDescription: string, keys: ApiKeys) {
  return post<{ images: string[] }>('/api/ugc/actor-options', { actor_description: actorDescription }, keys)
}

export function uploadActor(file: File) {
  const body = new FormData()
  body.append('file', file)
  return request<{ url: string }>('/api/ugc/actor-upload', { method: 'POST', body })
}

export type GeneratePayload = {
  script_index: number
  scripts: Script[]
  actor_image_url: string
  voice_id: string
  video_mode: 'lowcost' | 'premium'
  product_name: string
}

export function generateVideo(payload: GeneratePayload, keys: ApiKeys) {
  return post<{ job_id: string }>('/api/ugc/generate', payload, keys)
}

export function getJobStatus(jobId: string) {
  return request<JobStatus>(`/api/ugc/status/${jobId}`)
}

export function getGallery() {
  return request<GalleryVideo[]>('/api/gallery')
}

export type SocialPost = {
  video_url: string
  platforms: string[]
  title?: string
  caption: string
  scheduled_date?: string
  timezone: string
}

export function socialPost(payload: SocialPost, keys: ApiKeys) {
  return post<unknown>('/api/ugc/social/post', payload, keys)
}
