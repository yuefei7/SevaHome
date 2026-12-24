import { secondaryButton, TextField } from './ui'

/** One search field with its button. The key fills it in again when `value` changes. */
export function SearchBox({
  label,
  value,
  onSearch,
}: {
  label: string
  value: string
  onSearch: (text: string) => void
}) {
  return (
    <form
      key={value}
      role="search"
      className="mt-6 flex max-w-xl items-end gap-2"
      onSubmit={(event) => {
        event.preventDefault()
        onSearch(String(new FormData(event.currentTarget).get('q')).trim())
      }}
    >
      <div className="min-w-0 flex-1">
        <TextField label={label} name="q" type="search" maxLength={100} defaultValue={value} />
      </div>
      <button type="submit" className={`${secondaryButton} py-2.5`}>
        Search
      </button>
    </form>
  )
}
