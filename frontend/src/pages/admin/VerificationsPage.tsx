import { useCallback, useEffect, useState } from 'react'
import {
  type AdminVerification,
  approveVerification,
  getDocument,
  listVerifications,
  rejectVerification,
} from '../../api/admin'
import { toFormErrors } from '../../api/errors'
import { DOCUMENT_TYPES, type ReviewStatus } from '../../api/verification'
import {
  ErrorMessage,
  FilterButton,
  LoadError,
  Loading,
  Pager,
  secondaryButton,
  TextArea,
} from '../../components/ui'
import { formatDate } from '../../lib/format'
import { useForm } from '../../lib/useForm'
import { useLoad } from '../../lib/useLoad'

const PAGE_SIZE = 20

const FILTERS: { status: ReviewStatus; label: string; empty: string }[] = [
  { status: 'pending', label: 'Waiting', empty: 'No IDs are waiting to be checked.' },
  { status: 'approved', label: 'Approved', empty: 'No IDs have been approved yet.' },
  { status: 'rejected', label: 'Rejected', empty: 'No IDs have been rejected.' },
]

export function VerificationsPage() {
  const [filter, setFilter] = useState(FILTERS[0]!)
  const [offset, setOffset] = useState(0)
  const load = useCallback(
    () => listVerifications({ status: filter.status, limit: PAGE_SIZE, offset }),
    [filter, offset],
  )
  const { state, reload } = useLoad(load)

  // Deciding the last one on a page would otherwise leave an empty page.
  function refresh() {
    if (state.status === 'done' && state.data.items.length === 1 && offset > 0) {
      setOffset(offset - PAGE_SIZE)
    } else reload()
  }

  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-12 sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight">ID checks</h1>
      <div className="mt-6 flex flex-wrap gap-2" role="group" aria-label="Filter by status">
        {FILTERS.map((option) => (
          <FilterButton
            key={option.status}
            active={option === filter}
            onClick={() => {
              setFilter(option)
              setOffset(0)
            }}
          >
            {option.label}
          </FilterButton>
        ))}
      </div>
      {state.status === 'loading' && <Loading />}
      {state.status === 'error' && <LoadError onRetry={reload} />}
      {state.status === 'done' && state.data.total === 0 && (
        <p className="py-16 text-center text-neutral-600">{filter.empty}</p>
      )}
      {state.status === 'done' && state.data.total > 0 && (
        <>
          <ul className="mt-6 divide-y divide-neutral-200 border-y border-neutral-200">
            {state.data.items.map((item) => (
              <Submission key={item.id} item={item} onDecided={refresh} />
            ))}
          </ul>
          <Pager
            offset={offset}
            pageSize={PAGE_SIZE}
            shown={state.data.items.length}
            total={state.data.total}
            onChange={setOffset}
          />
        </>
      )}
    </div>
  )
}

function Submission({ item, onDecided }: { item: AdminVerification; onDecided: () => void }) {
  const [document, setDocument] = useState<{ url: string; type: string }>()
  const [rejecting, setRejecting] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string>()

  // The browser holds the file until its address is released.
  useEffect(() => () => void (document && URL.revokeObjectURL(document.url)), [document])

  async function run(action: () => Promise<void>) {
    setBusy(true)
    setError(undefined)
    try {
      await action()
    } catch (failure) {
      setError(toFormErrors(failure).form ?? 'Something went wrong. Reload the page and try again.')
    } finally {
      setBusy(false)
    }
  }

  const openDocument = () =>
    run(async () => {
      const file = await getDocument(item.id)
      setDocument({ url: URL.createObjectURL(file), type: file.type })
    })
  const approve = () =>
    run(async () => {
      await approveVerification(item.id)
      onDecided()
    })

  const documentName = DOCUMENT_TYPES[item.document_type]
  return (
    <li className="py-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold">{item.provider_name}</h2>
          <p className="text-neutral-600">
            {documentName}, {item.district}. Sent {formatDate(item.created_at)}
            {item.reviewed_at && `, ${item.status} ${formatDate(item.reviewed_at)}`}
          </p>
          {item.note && <p className="mt-1 whitespace-pre-line">Reason: {item.note}</p>}
        </div>
        <div className="flex flex-wrap gap-2">
          {item.has_document &&
            (document ? (
              <button
                type="button"
                className={secondaryButton}
                onClick={() => setDocument(undefined)}
              >
                Close document
              </button>
            ) : (
              <button
                type="button"
                className={secondaryButton}
                disabled={busy}
                onClick={openDocument}
              >
                Open document
              </button>
            ))}
          {item.status === 'pending' && !rejecting && (
            <>
              <button
                type="button"
                className={secondaryButton}
                disabled={busy}
                onClick={() => setRejecting(true)}
              >
                Reject
              </button>
              <button
                type="button"
                className="rounded-lg bg-brand px-4 py-2 font-semibold text-white hover:bg-brand-dark disabled:opacity-40"
                disabled={busy}
                onClick={approve}
              >
                Approve
              </button>
            </>
          )}
        </div>
      </div>
      {error && (
        <div className="mt-4">
          <ErrorMessage>{error}</ErrorMessage>
        </div>
      )}
      {rejecting && (
        <RejectForm
          id={item.id}
          onRejected={onDecided}
          onCancel={() => setRejecting(false)}
        />
      )}
      {document &&
        (document.type === 'application/pdf' ? (
          <a
            href={document.url}
            target="_blank"
            rel="noreferrer"
            className="mt-4 inline-block font-semibold text-brand underline underline-offset-2"
          >
            Open the PDF in a new tab
          </a>
        ) : (
          <img
            src={document.url}
            alt={`${documentName} of ${item.provider_name}`}
            className="mt-4 max-h-[80vh] max-w-full rounded-lg border border-neutral-200"
          />
        ))}
    </li>
  )
}

function RejectForm({
  id,
  onRejected,
  onCancel,
}: {
  id: string
  onRejected: () => void
  onCancel: () => void
}) {
  const { errors, busy, onSubmit } = useForm(async (values) => {
    await rejectVerification(id, values.reason!)
    onRejected()
  })
  return (
    <form onSubmit={onSubmit} className="mt-4 max-w-xl space-y-4">
      {errors.form && <ErrorMessage>{errors.form}</ErrorMessage>}
      <TextArea
        label="Why is this ID not accepted?"
        name="reason"
        rows={3}
        required
        minLength={5}
        maxLength={500}
        hint="The worker will see this, so say what to fix."
        error={errors.fields.reason}
      />
      <div className="flex gap-2">
        <button
          type="submit"
          disabled={busy}
          className="rounded-lg bg-red-700 px-4 py-2 font-semibold text-white hover:bg-red-800 disabled:opacity-40"
        >
          Reject ID
        </button>
        <button type="button" className={secondaryButton} disabled={busy} onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  )
}
