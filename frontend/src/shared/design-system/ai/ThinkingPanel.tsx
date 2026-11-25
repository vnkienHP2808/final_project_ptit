import { useEffect, useId, useState } from 'react'
import { Icon } from '../core/Icon'

/** One stage of the assistant's work: what it is, how long it took, and the lines it reported. */
export interface ThinkingStep {
  label: string
  /** Seconds the stage took; absent while it runs */
  seconds?: number
  active?: boolean
  details: string[]
}

export interface ThinkingPanelProps {
  steps: ThinkingStep[]
  /** Date.now() when the question was sent */
  startedAt: number
  /** Date.now() when the answer arrived; absent while the assistant is still working (the timer runs) */
  endedAt?: number
  /** Default: open while working, closed once done */
  defaultOpen?: boolean
}

const seconds = (value: number, digits = 0) =>
  value.toLocaleString('vi-VN', { minimumFractionDigits: digits, maximumFractionDigits: digits })

/**
 * "Đang suy nghĩ… / Đã suy nghĩ N giây": the stages the assistant went through, each with its own lines. The lines
 * are progress notes (what was read, searched, checked), never a draft of the answer.
 */
export function ThinkingPanel({ steps, startedAt, endedAt, defaultOpen }: ThinkingPanelProps) {
  const live = endedAt === undefined
  const [open, setOpen] = useState(defaultOpen ?? live)
  const [now, setNow] = useState(() => Date.now())
  const bodyId = useId()

  useEffect(() => {
    if (!live) return
    const timer = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(timer)
  }, [live])

  const elapsed = Math.max(0, ((endedAt ?? now) - startedAt) / 1000)
  return (
    <div className='sb-thinking' data-live={live || undefined}>
      <button
        type='button'
        className='sb-thinking__head'
        aria-expanded={open}
        aria-controls={bodyId}
        onClick={() => setOpen((v) => !v)}
      >
        <Icon name='bulb' size={14} />
        <span className='sb-thinking__title'>
          {live ? 'Đang suy nghĩ…' : `Đã suy nghĩ ${seconds(Math.max(1, Math.round(elapsed)))} giây`}
        </span>
        {live && <span className='sb-thinking__clock'>{seconds(Math.floor(elapsed))} giây</span>}
        <Icon name={open ? 'up' : 'down'} size={12} />
      </button>
      {open && (
        <ol id={bodyId} className='sb-thinking__steps'>
          {steps.map((step, i) => (
            <li key={i} className='sb-thinking__step' data-active={step.active || undefined}>
              <span className='sb-thinking__mark' aria-hidden='true'>
                {step.active ? <span className='sb-spinner' /> : <Icon name='check-circle' size={13} />}
              </span>
              <div className='sb-thinking__body'>
                <div className='sb-thinking__label'>
                  {step.label}
                  {step.seconds !== undefined && (
                    <>
                      {' '}
                      <span className='sb-thinking__time'>{seconds(step.seconds, 1)} giây</span>
                    </>
                  )}
                </div>
                {step.details.length > 0 && (
                  <ul className='sb-thinking__details'>
                    {step.details.map((line, j) => (
                      <li key={j}>{line}</li>
                    ))}
                  </ul>
                )}
              </div>
            </li>
          ))}
        </ol>
      )}
    </div>
  )
}
