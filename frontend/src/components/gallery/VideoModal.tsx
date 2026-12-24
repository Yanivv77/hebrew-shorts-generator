import type { GalleryVideo } from '../../lib/api'
import Modal from '../shared/Modal'

export default function VideoModal({ video, onClose }: { video: GalleryVideo; onClose: () => void }) {
  const date = video.created_at
    ? new Date(video.created_at).toLocaleDateString('he-IL', { day: 'numeric', month: 'long', year: 'numeric' })
    : ''

  return (
    <Modal title={video.title || video.product_name} onClose={onClose}>
      <video src={video.video_url} controls autoPlay className="w-full max-h-[70vh] object-contain bg-black" />
      <div className="pt-4 space-y-2">
        {video.product_name && video.title !== video.product_name && (
          <p className="text-sm text-zinc-400">{video.product_name}</p>
        )}
        {date && <p className="text-xs text-zinc-600">{date}</p>}
      </div>
    </Modal>
  )
}
