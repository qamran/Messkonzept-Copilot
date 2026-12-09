import { useId } from 'react'

import { cn } from '@/lib/utils'

import type { OptionGroupProps } from './option-group'

export type ChipGroupProps = OptionGroupProps

/**
 * MKC-595.2: a wrapping row of toggle buttons (`aria-pressed`) for one choice, used where a
 * segmented control would not fit. The selected chip is an inverse block.
 */
export function ChipGroup({ label, name, options, value, onChange, hint, className }: ChipGroupProps) {
  const labelId = useId()
  const hintId = useId()
  return (
    <div
      role="group"
      aria-labelledby={labelId}
      aria-describedby={hint ? hintId : undefined}
      data-slot="chip-group"
      data-name={name}
      className={className}
    >
      <div id={labelId} className="mb-1.5 text-sm font-medium text-foreground">
        {label}
      </div>
      <div className="flex flex-wrap gap-1.5">
        {options.map((option) => {
          const pressed = option.value === value
          return (
            <button
              key={option.value}
              type="button"
              aria-pressed={pressed}
              onClick={() => onChange(option.value)}
              className={cn(
                'inline-flex h-11 items-center border px-3 text-sm whitespace-nowrap transition-colors outline-none sm:h-8',
                'focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-ring',
                pressed
                  ? 'border-inverse bg-inverse font-medium text-inverse-foreground'
                  : 'border-control bg-card text-ink-2 hover:bg-selected hover:text-foreground',
              )}
            >
              {option.label}
            </button>
          )
        })}
      </div>
      {hint && (
        <p id={hintId} className="mt-1.5 text-xs text-muted-foreground">
          {hint}
        </p>
      )}
    </div>
  )
}
