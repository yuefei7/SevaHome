import type { Category, OfferedService } from '../api/services'

/** The typed hourly price in rupees for each chosen category id. */
export type Rates = ReadonlyMap<string, string>

export const toOfferedServices = (rates: Rates): OfferedService[] =>
  [...rates].map(([category_id, rupees]) => ({
    category_id,
    hourly_rate_paisa: Math.round(Number(rupees) * 100),
  }))

/** The message for a refused choice or price, from the API's field errors. */
export const servicesError = (fields: Record<string, string>): string | undefined =>
  fields.services ??
  (fields.hourly_rate_paisa && 'Each price must be between Rs 1 and Rs 10,000.')

/** Tick the services to offer, with a price for each one that is ticked. */
export function ServicePicker({
  categories,
  rates,
  onChange,
}: {
  categories: Category[]
  rates: Rates
  onChange: (rates: Rates) => void
}) {
  function change(id: string, rupees: string | null) {
    const next = new Map(rates)
    if (rupees === null) next.delete(id)
    else next.set(id, rupees)
    onChange(next)
  }

  return (
    <ul className="divide-y divide-neutral-200 border-y border-neutral-200">
      {categories.map((category) => {
        const rate = rates.get(category.id)
        return (
          <li
            key={category.id}
            className="flex min-h-22 flex-wrap items-center justify-between gap-x-6 gap-y-3 py-4"
          >
            <label className="flex min-w-60 flex-1 cursor-pointer gap-3">
              <input
                type="checkbox"
                name="services"
                checked={rate !== undefined}
                onChange={(event) => change(category.id, event.target.checked ? '' : null)}
                className="mt-1 size-4.5 shrink-0 accent-brand"
              />
              <span>
                <span className="block font-semibold">{category.name}</span>
                <span className="block text-sm text-neutral-600">{category.description}</span>
              </span>
            </label>
            {rate !== undefined && (
              <label className="flex items-center gap-2">
                <span aria-hidden>Rs</span>
                <input
                  type="number"
                  aria-label={`Hourly price for ${category.name}, in rupees`}
                  required
                  min={1}
                  max={10000}
                  step="any"
                  value={rate}
                  onChange={(event) => change(category.id, event.target.value)}
                  className="w-28 rounded-lg border border-neutral-400 px-3 py-2 tabular-nums focus:border-brand focus:outline-2 focus:outline-offset-0 focus:outline-brand/25"
                />
                <span aria-hidden className="text-neutral-600">
                  an hour
                </span>
              </label>
            )}
          </li>
        )
      })}
    </ul>
  )
}
