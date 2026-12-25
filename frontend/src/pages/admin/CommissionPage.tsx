import { useCallback, useState } from 'react'
import { listCommission, markCommissionPaid, type WorkerCommission } from '../../api/commission'
import { toFormErrors } from '../../api/errors'
import { ErrorMessage, LoadError, Loading, Pager, secondaryButton } from '../../components/ui'
import { formatRupees } from '../../lib/format'
import { useLoad } from '../../lib/useLoad'

const PAGE_SIZE = 20

export function CommissionPage() {
  const [offset, setOffset] = useState(0)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string>()
  const load = useCallback(() => listCommission({ limit: PAGE_SIZE, offset }), [offset])
  const { state, reload, refresh } = useLoad(load)

  async function markPaid({ provider_id, owed_paisa }: WorkerCommission) {
    setBusy(true)
    setError(undefined)
    try {
      await markCommissionPaid(provider_id, owed_paisa)
    } catch (failure) {
      setError(toFormErrors(failure).form)
    } finally {
      refresh()
      setBusy(false)
    }
  }

  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-12 sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight">Commission</h1>
      <p className="mt-2 max-w-2xl text-neutral-600">
        A worker’s first 3 finished jobs are free. After those, Sewa Home gets 10% of each job.
        Workers owe it for cash jobs. For online payments it is already taken off.
      </p>
      {error && (
        <div className="mt-6">
          <ErrorMessage>{error}</ErrorMessage>
        </div>
      )}
      {state.status === 'loading' && <Loading />}
      {state.status === 'error' && <LoadError onRetry={reload} />}
      {state.status === 'done' && state.data.total === 0 && (
        <p className="py-16 text-center text-neutral-600">No worker has finished a job yet.</p>
      )}
      {state.status === 'done' && state.data.total > 0 && (
        <>
          <div
            className="mt-6 overflow-x-auto"
            tabIndex={0}
            role="region"
            aria-label="Commission list"
          >
            <table className="w-full text-left whitespace-nowrap">
              <thead className="border-b border-neutral-300 text-sm text-neutral-600">
                <tr>
                  {['Worker', 'Finished jobs', 'Commission so far', 'Owes now'].map((heading) => (
                    <th key={heading} scope="col" className="py-3 pr-6 font-semibold">
                      {heading}
                    </th>
                  ))}
                  <th scope="col">
                    <span className="sr-only">Action</span>
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-neutral-200">
                {state.data.items.map((row) => (
                  <tr key={row.provider_id} className="h-16">
                    <td className="pr-6 font-semibold">{row.provider_name}</td>
                    <td className="pr-6 tabular-nums">{row.finished_jobs}</td>
                    <td className="pr-6 tabular-nums">{formatRupees(row.total_paisa)}</td>
                    <td className="pr-6 font-semibold tabular-nums">
                      {formatRupees(row.owed_paisa)}
                    </td>
                    <td className="text-right">
                      {row.owed_paisa > 0 && (
                        <button
                          type="button"
                          className={secondaryButton}
                          disabled={busy}
                          aria-label={`Mark ${formatRupees(row.owed_paisa)} from ${row.provider_name} as paid`}
                          onClick={() => void markPaid(row)}
                        >
                          Mark as paid
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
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
