import { useId, type ReactNode } from 'react'

import { cn } from '@/lib/utils'

export interface ChoiceOption {
  value: string
  label: ReactNode
}

export interface OptionGroupProps {
  /** The group's visible name (the fieldset's legend). */
  label: ReactNode
  /** The radios' shared `name`. */
  name: string
  options: ChoiceOption[]
  /** The chosen option's value. */
  value: string
  onChange: (value: string) => void
  /** Optional help text, linked to the group with `aria-describedby`. */
  hint?: ReactNode
  className?: string
}

/**
 * MKC-595.2: a segmented single choice built from native radios in a fieldset, so the browser
 * gives arrow-key movement and the group is named by its legend. The selected segment is an
 * inverse block inset in a 3 px padded track; 36 px tall, 44 px under 640 px.
 */
export function OptionGroup({ label, name, options, value, onChange, hint, className }: OptionGroupProps) {
  const hintId = useId()
  return (
    <fieldset
      data-slot="option-group"
      aria-describedby={hint ? hintId : undefined}
      // MKC-595.12: `mx-0`, not `m-0`, so a parent's `space-y-*` gap below the group holds.
      className={cn('mx-0 min-w-0 border-0 p-0', className)}
    >
      <legend className="mb-1.5 p-0 text-sm font-medium text-foreground">{label}</legend>
      <div className="flex h-11 w-full border border-control bg-raise p-[3px] sm:inline-flex sm:h-9 sm:w-auto">
        {options.map((option) => (
          <label
            key={option.value}
            className={cn(
              'flex flex-1 cursor-pointer items-center justify-center px-3 text-sm whitespace-nowrap text-ink-2 select-none sm:flex-none',
              'transition-colors not-has-checked:hover:bg-selected not-has-checked:hover:text-foreground',
              'has-checked:bg-inverse has-checked:font-medium has-checked:text-inverse-foreground',
              'has-focus-visible:outline-2 has-focus-visible:outline-offset-1 has-focus-visible:outline-ring',
            )}
          >
            <input
              type="radio"
              className="sr-only"
              name={name}
              value={option.value}
              checked={option.value === value}
              onChange={() => onChange(option.value)}
            />
            <span>{option.label}</span>
          </label>
        ))}
      </div>
      {hint && (
        <p id={hintId} className="mt-1.5 text-xs text-muted-foreground">
          {hint}
        </p>
      )}
    </fieldset>
  )
}
