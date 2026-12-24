import { X } from 'lucide-react'
import { type ReactNode, useEffect, useRef } from 'react'

type Props = { title: string; onClose: () => void; children: ReactNode }

export default function Modal({ title, onClose, children }: Props) {
  const ref = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    const dialog = ref.current
    dialog?.showModal()
    return () => dialog?.close()
  }, [])

  return (
    <dialog
      ref={ref}
      aria-label={title}
      onCancel={onClose}
      className="m-auto w-full max-w-md rounded-xl bg-zinc-900 border border-zinc-800 p-6 shadow-2xl backdrop:bg-black/60 backdrop:backdrop-blur-xs"
    >
      <div className="flex items-center justify-between mb-5">
        <h2 className="text-lg font-semibold text-white">{title}</h2>
        <button onClick={onClose} aria-label="סגור" className="text-zinc-400 hover:text-white">
          <X size={20} />
        </button>
      </div>
      {children}
    </dialog>
  )
}
