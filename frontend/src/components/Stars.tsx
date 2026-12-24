import { Star } from 'lucide-react'
import { useId, useState } from 'react'

const FULL = 'fill-amber-400 text-amber-500'
const EMPTY = 'fill-neutral-100 text-neutral-400'
const LABELS = ['Very bad', 'Bad', 'OK', 'Good', 'Very good']

/** One person's rating. */
export function Stars({ rating }: { rating: number }) {
  return (
    <span className="inline-flex gap-0.5" role="img" aria-label={`${rating} out of 5 stars`}>
      {LABELS.map((label, index) => (
        <Star key={label} className={`size-5 ${index < rating ? FULL : EMPTY}`} aria-hidden />
      ))}
    </span>
  )
}

/** A worker's average, with how many reviews it comes from. */
export function RatingSummary({ average, count }: { average: number | null; count: number }) {
  if (average === null) return <span>No reviews yet</span>
  return (
    <span className="inline-flex items-center gap-1.5">
      <Star className={`size-4.5 shrink-0 ${FULL}`} aria-hidden />
      <span>
        <span className="font-semibold text-charcoal">{average.toFixed(1)}</span>
        <span className="sr-only"> out of 5</span> ({count === 1 ? '1 review' : `${count} reviews`})
      </span>
    </span>
  )
}

/** Choose from one to five stars. Works as radio buttons, so the arrow keys do too. */
export function StarPicker({ name, label }: { name: string; label: string }) {
  const id = useId()
  const [chosen, setChosen] = useState(0)
  const [pointed, setPointed] = useState(0)
  const shown = pointed || chosen
  return (
    <fieldset>
      <legend className="text-sm font-semibold">{label}</legend>
      <div className="mt-1.5 flex items-center" onPointerLeave={() => setPointed(0)}>
        {LABELS.map((text, index) => {
          const value = index + 1
          return (
            <label
              key={text}
              htmlFor={`${id}-${value}`}
              onPointerEnter={(event) => event.pointerType === 'mouse' && setPointed(value)}
              className="relative cursor-pointer rounded-md p-1 first:-ml-1 has-focus-visible:outline-2 has-focus-visible:outline-brand"
            >
              <input
                id={`${id}-${value}`}
                type="radio"
                name={name}
                value={value}
                required
                checked={chosen === value}
                onChange={() => setChosen(value)}
                className="sr-only"
              />
              <Star className={`size-9 ${value <= shown ? FULL : EMPTY}`} aria-hidden />
              <span className="sr-only">
                {value === 1 ? '1 star' : `${value} stars`}, {text}
              </span>
            </label>
          )
        })}
        <span aria-hidden className="ml-3 text-neutral-600">
          {LABELS[shown - 1]}
        </span>
      </div>
    </fieldset>
  )
}
