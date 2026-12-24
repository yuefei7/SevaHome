import { useState } from 'react'
import { getMyAvailability, saveMyAvailability, type WorkingDay } from '../../api/availability'
import {
  ErrorMessage,
  LoadError,
  Loading,
  SubmitButton,
  SuccessMessage,
} from '../../components/ui'
import { formatClock, WEEK_ORDER, WEEKDAYS } from '../../lib/format'
import { useForm } from '../../lib/useForm'
import { useLoad } from '../../lib/useLoad'

export function MyAvailabilityPage() {
  const { state, reload } = useLoad(getMyAvailability)
  if (state.status === 'loading') return <Loading />
  if (state.status === 'error') return <LoadError onRetry={reload} />
  return <WeekForm initial={state.data} />
}

type Hours = { start: number; end: number }

const toClock = (hour: number) => `${String(hour).padStart(2, '0')}:00:00`
const range = (from: number, to: number) => Array.from({ length: to - from + 1 }, (_, i) => from + i)

function WeekForm({ initial }: { initial: WorkingDay[] }) {
  const [saved, setSaved] = useState(false)
  const [week, setWeek] = useState(
    () =>
      new Map<number, Hours>(
        initial.map((day) => [
          day.weekday,
          { start: parseInt(day.start_time), end: parseInt(day.end_time) },
        ]),
      ),
  )
  const { errors, busy, onSubmit } = useForm(async () => {
    setSaved(false)
    await saveMyAvailability(
      [...week].map(([weekday, { start, end }]) => ({
        weekday,
        start_time: toClock(start),
        end_time: toClock(end),
      })),
    )
    setSaved(true)
  })

  function change(weekday: number, hours: Hours | null) {
    setSaved(false)
    setWeek((current) => {
      const next = new Map(current)
      if (hours) next.set(weekday, hours)
      else next.delete(weekday)
      return next
    })
  }

  const problem = errors.form ?? Object.values(errors.fields)[0]
  return (
    <div className="mx-auto w-full max-w-2xl px-4 py-12">
      <h1 className="text-3xl font-bold tracking-tight">Working hours</h1>
      <p className="mt-2 text-neutral-600">
        Tick the days you work. Customers can book you only inside these hours, every week.
      </p>
      <form onSubmit={onSubmit} className="mt-8">
        <ul className="divide-y divide-neutral-200 border-y border-neutral-200">
          {WEEK_ORDER.map((weekday) => {
            const name = WEEKDAYS[weekday]!
            const hours = week.get(weekday)
            return (
              <li
                key={weekday}
                className="flex min-h-18 flex-wrap items-center justify-between gap-x-6 gap-y-3 py-3"
              >
                <label className="flex min-w-36 cursor-pointer items-center gap-3 font-semibold">
                  <input
                    type="checkbox"
                    checked={hours !== undefined}
                    onChange={(event) =>
                      change(weekday, event.target.checked ? { start: 9, end: 17 } : null)
                    }
                    className="size-4.5 shrink-0 accent-brand"
                  />
                  {name}
                </label>
                {hours ? (
                  <div className="flex items-center gap-2">
                    <HourSelect
                      label={`${name}, from`}
                      value={hours.start}
                      options={range(0, 22)}
                      onChange={(start) =>
                        // The end moves along if the new start would pass it.
                        change(weekday, { start, end: Math.max(hours.end, start + 1) })
                      }
                    />
                    <span className="text-neutral-600">to</span>
                    <HourSelect
                      label={`${name}, to`}
                      value={hours.end}
                      options={range(hours.start + 1, 23)}
                      onChange={(end) => change(weekday, { ...hours, end })}
                    />
                  </div>
                ) : (
                  <span className="text-neutral-600">Day off</span>
                )}
              </li>
            )
          })}
        </ul>
        <p className="mt-4 text-neutral-600">
          Bookings you already have stay as they are when you change these hours.
        </p>
        <div className="mt-6 space-y-5">
          {problem && <ErrorMessage>{problem}</ErrorMessage>}
          {saved && <SuccessMessage>Working hours saved</SuccessMessage>}
          <SubmitButton busy={busy}>Save working hours</SubmitButton>
        </div>
      </form>
    </div>
  )
}

function HourSelect({
  label,
  value,
  options,
  onChange,
}: {
  label: string
  value: number
  options: number[]
  onChange: (hour: number) => void
}) {
  return (
    <select
      aria-label={label}
      value={value}
      onChange={(event) => onChange(Number(event.target.value))}
      className="rounded-lg border border-neutral-400 bg-white px-3 py-2 tabular-nums focus:border-brand focus:outline-2 focus:outline-offset-0 focus:outline-brand/25"
    >
      {options.map((hour) => (
        <option key={hour} value={hour}>
          {formatClock(hour)}
        </option>
      ))}
    </select>
  )
}
