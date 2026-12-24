import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, test, vi } from 'vitest'
import { saveApiKeys } from '../../hooks/useApiKeys'
import PostGenStep from './PostGenStep'

HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
  this.open = true
}
HTMLDialogElement.prototype.close ??= function (this: HTMLDialogElement) {
  this.open = false
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

test('publishing sends the generated video with the Upload-Post credentials', async () => {
  const fetchMock = vi.fn<typeof fetch>(async () => Response.json({ ok: true }))
  vi.stubGlobal('fetch', fetchMock)
  saveApiKeys({ upload_post_key: 'key', upload_post_user: 'me' })

  render(<PostGenStep jobResult={{ video_url: '/videos/1/final.mp4' }} selectedScript={{ title: 'T', caption: 'C' }} />)
  await userEvent.click(screen.getByRole('button', { name: 'שתף ברשתות' }))
  await userEvent.click(screen.getByRole('button', { name: 'פרסם' }))
  await screen.findByText('הסרטון נשלח בהצלחה!')

  const [url, init] = fetchMock.mock.calls[0] ?? []
  expect(url).toBe('/api/ugc/social/post')
  expect(JSON.parse(String(init?.body))).toMatchObject({
    video_url: '/videos/1/final.mp4',
    platforms: ['tiktok'],
    caption: 'C',
  })
  const headers = new Headers(init?.headers)
  expect(headers.get('X-Upload-Post-Key')).toBe('key')
  expect(headers.get('X-Upload-Post-User')).toBe('me')
})
