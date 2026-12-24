import { useState } from 'react'
import {
  type AdminCategory,
  type CategoryInput,
  createCategory,
  deleteCategory,
  listAllCategories,
  updateCategory,
} from '../../api/admin'
import { toFormErrors } from '../../api/errors'
import {
  CheckboxField,
  ErrorMessage,
  LoadError,
  Loading,
  secondaryButton,
  SubmitButton,
  TextField,
} from '../../components/ui'
import { useForm } from '../../lib/useForm'
import { useLoad } from '../../lib/useLoad'

export function CategoriesPage() {
  const { state, reload } = useLoad(listAllCategories)
  const [adding, setAdding] = useState(false)

  if (state.status === 'loading') return <Loading />
  if (state.status === 'error') return <LoadError onRetry={reload} />
  return (
    <div className="mx-auto w-full max-w-4xl px-4 py-12 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-3xl font-bold tracking-tight">Services</h1>
        {!adding && (
          <button type="button" className={secondaryButton} onClick={() => setAdding(true)}>
            Add a service
          </button>
        )}
      </div>
      {adding && (
        <CategoryForm
          submitLabel="Add service"
          save={createCategory}
          onSaved={() => {
            setAdding(false)
            reload()
          }}
          onCancel={() => setAdding(false)}
        />
      )}
      <ul className="mt-6 divide-y divide-neutral-200 border-y border-neutral-200">
        {state.data.map((category) => (
          <CategoryRow key={category.id} category={category} onChanged={reload} />
        ))}
      </ul>
      {state.data.length === 0 && (
        <p className="py-16 text-center text-neutral-600">No services yet. Add the first one.</p>
      )}
    </div>
  )
}

function workersText(count: number) {
  if (count === 0) return 'No workers yet'
  return count === 1 ? '1 worker' : `${count} workers`
}

function CategoryRow({ category, onChanged }: { category: AdminCategory; onChanged: () => void }) {
  const [editing, setEditing] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string>()

  async function run(action: () => Promise<unknown>) {
    setBusy(true)
    setError(undefined)
    try {
      await action()
      onChanged()
    } catch (failure) {
      setError(toFormErrors(failure).form)
      setBusy(false)
    }
  }

  if (editing) {
    return (
      <li className="pb-6">
        <CategoryForm
          category={category}
          submitLabel="Save changes"
          save={(data) => updateCategory(category.id, data)}
          onSaved={onChanged}
          onCancel={() => setEditing(false)}
        />
      </li>
    )
  }
  return (
    <li className="py-4">
      <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
        <div className="min-w-60 flex-1">
          <h2 className="font-semibold">
            {category.name}
            {!category.is_active && (
              <span className="ml-2 font-normal text-neutral-600">(hidden)</span>
            )}
          </h2>
          <p className="text-neutral-600">{category.description}</p>
          <p className="text-sm text-neutral-600">
            {workersText(category.provider_count)}
            {category.is_care_service && ', care service'}
          </p>
        </div>
        <div className="flex gap-2">
          <button type="button" className={secondaryButton} onClick={() => setEditing(true)}>
            Edit
          </button>
          <button
            type="button"
            className={secondaryButton}
            disabled={busy}
            onClick={() =>
              run(() => updateCategory(category.id, { is_active: !category.is_active }))
            }
          >
            {category.is_active ? 'Hide' : 'Show'}
          </button>
          {!category.is_active && category.provider_count === 0 && (
            <button
              type="button"
              className={`${secondaryButton} text-red-700`}
              disabled={busy}
              onClick={() => run(() => deleteCategory(category.id))}
            >
              Delete
            </button>
          )}
        </div>
      </div>
      {error && (
        <div className="mt-3">
          <ErrorMessage>{error}</ErrorMessage>
        </div>
      )}
    </li>
  )
}

function CategoryForm({
  category,
  submitLabel,
  save,
  onSaved,
  onCancel,
}: {
  category?: AdminCategory
  submitLabel: string
  save: (data: CategoryInput) => Promise<unknown>
  onSaved: () => void
  onCancel: () => void
}) {
  const { errors, busy, onSubmit } = useForm(async (values, form) => {
    await save({
      name: values.name!,
      description: values.description!,
      is_care_service: form.has('is_care_service'),
    })
    onSaved()
  })
  return (
    <form onSubmit={onSubmit} className="mt-6 max-w-xl space-y-5">
      {errors.form && <ErrorMessage>{errors.form}</ErrorMessage>}
      <TextField
        label="Name"
        name="name"
        required
        minLength={2}
        maxLength={60}
        defaultValue={category?.name}
        error={errors.fields.name}
      />
      <TextField
        label="Short description"
        name="description"
        maxLength={300}
        defaultValue={category?.description}
        error={errors.fields.description}
      />
      <CheckboxField
        name="is_care_service"
        defaultChecked={category?.is_care_service}
        label="Care for children or older people, which needs extra safety details"
      />
      <div className="flex gap-2">
        <div>
          <SubmitButton busy={busy}>{submitLabel}</SubmitButton>
        </div>
        <button type="button" className={secondaryButton} disabled={busy} onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  )
}
