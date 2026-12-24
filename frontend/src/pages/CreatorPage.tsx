import { useState } from 'react'
import ActorStep from '../components/creator/ActorStep'
import AnalyzeStep from '../components/creator/AnalyzeStep'
import GenerateStep from '../components/creator/GenerateStep'
import PostGenStep from '../components/creator/PostGenStep'
import type { JobResult, Script } from '../lib/api'

const STEPS = [
  { step: 'analyze', label: 'ניתוח' },
  { step: 'actor', label: 'שחקן' },
  { step: 'generate', label: 'יצירה' },
  { step: 'share', label: 'שיתוף' },
] as const

type Wizard =
  | { step: 'analyze' }
  | { step: 'actor'; scripts: Script[]; script: Script }
  | { step: 'generate'; scripts: Script[]; script: Script; actorImageUrl: string }
  | { step: 'share'; script: Script; result: JobResult }

export default function CreatorPage() {
  const [wizard, setWizard] = useState<Wizard>({ step: 'analyze' })
  const current = STEPS.findIndex(s => s.step === wizard.step)

  return (
    <div className="max-w-3xl mx-auto px-4 py-8">
      <div className="flex items-center gap-2 mb-8">
        {STEPS.map(({ step, label }, i) => (
          <div key={step} className="flex items-center gap-2" aria-current={i === current ? 'step' : undefined}>
            <div className={`flex items-center justify-center w-7 h-7 rounded-full text-xs font-bold
              ${i < current ? 'bg-indigo-600 text-white' : i === current ? 'bg-indigo-500 text-white' : 'bg-zinc-800 text-zinc-500'}`}>
              {i + 1}
            </div>
            <span className={`text-sm ${i === current ? 'text-white' : 'text-zinc-500'}`}>{label}</span>
            {i < STEPS.length - 1 && <div className="w-6 h-px bg-zinc-700 mx-1" />}
          </div>
        ))}
      </div>

      {wizard.step === 'analyze' && (
        <AnalyzeStep onComplete={(scripts, script) => setWizard({ step: 'actor', scripts, script })} />
      )}
      {wizard.step === 'actor' && (
        <ActorStep
          script={wizard.script}
          onComplete={actorImageUrl => setWizard({ ...wizard, step: 'generate', actorImageUrl })}
        />
      )}
      {wizard.step === 'generate' && (
        <GenerateStep
          scripts={wizard.scripts}
          selectedScript={wizard.script}
          actorImageUrl={wizard.actorImageUrl}
          onComplete={result => setWizard({ step: 'share', script: wizard.script, result })}
        />
      )}
      {wizard.step === 'share' && <PostGenStep jobResult={wizard.result} selectedScript={wizard.script} />}
    </div>
  )
}
