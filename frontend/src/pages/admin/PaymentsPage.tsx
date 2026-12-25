import { useCallback, useState } from 'react'
import { listPayments } from '../../api/admin'
import { PAYMENT_METHODS, type PaymentStatus } from '../../api/payments'
import { FilterButton, LoadError, Loading, Pager } from '../../components/ui'
import { formatDay, formatRupees, formatTime } from '../../lib/format'
import { useLoad } from '../../lib/useLoad'

const PAGE_SIZE = 20

const STATUS: Record<PaymentStatus, string> = {
  pending: 'Waiting',
  paid: 'Paid',
  failed: 'Failed',
  cancelled: 'Cancelled',
  refunded: 'Given back',
}

const FILTERS: (PaymentStatus | undefined)[] = [
  undefined,
  'pending',
  'paid',
  'failed',
  'cancelled',
  'refunded',
]

export function PaymentsPage() {
  const [status, setStatus] = useState<PaymentStatus>()
  const [offset, setOffset] = useState(0)
  const load = useCallback(
    () => listPayments({ status, limit: PAGE_SIZE, offset }),
    [status, offset],
  )
  const { state, reload } = useLoad(load)

  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-12 sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight">Payments</h1>
      <p className="mt-2 text-neutral-600">eSewa runs in test mode, so only cash is real money.</p>
      <div className="mt-6 flex flex-wrap gap-2" role="group" aria-label="Filter by status">
        {FILTERS.map((filter) => (
          <FilterButton
            key={filter ?? 'all'}
            active={status === filter}
            onClick={() => {
              setStatus(filter)
              setOffset(0)
            }}
          >
            {filter ? STATUS[filter] : 'All'}
          </FilterButton>
        ))}
      </div>

      {state.status === 'loading' && <Loading />}
      {state.status === 'error' && <LoadError onRetry={reload} />}
      {state.status === 'done' && state.data.total === 0 && (
        <p className="py-16 text-center text-neutral-600">No payments here yet.</p>
      )}
      {state.status === 'done' && state.data.total > 0 && (
        <>
          <div className="mt-6 overflow-x-auto" tabIndex={0} role="region" aria-label="Payment list">
            <table className="w-full text-left whitespace-nowrap">
              <thead className="border-b border-neutral-300 text-sm text-neutral-600">
                <tr>
                  {['Started', 'Service', 'Customer', 'Worker', 'Method', 'Amount', 'Status'].map(
                    (heading) => (
                      <th key={heading} scope="col" className="py-3 pr-6 font-semibold">
                        {heading}
                      </th>
                    ),
                  )}
                </tr>
              </thead>
              <tbody className="divide-y divide-neutral-200">
                {state.data.items.map((payment) => (
                  <tr key={payment.id}>
                    <td className="py-3.5 pr-6 tabular-nums">
                      {formatDay(payment.created_at)}, {formatTime(payment.created_at)}
                    </td>
                    <td className="py-3.5 pr-6">{payment.service}</td>
                    <td className="py-3.5 pr-6">{payment.customer_name}</td>
                    <td className="py-3.5 pr-6">{payment.provider_name}</td>
                    <td className="py-3.5 pr-6">
                      {PAYMENT_METHODS[payment.method]}
                      {payment.gateway_ref && (
                        <span className="block text-sm text-neutral-600">
                          {payment.gateway_ref}
                        </span>
                      )}
                    </td>
                    <td className="py-3.5 pr-6 font-semibold tabular-nums">
                      {formatRupees(payment.amount_paisa)}
                    </td>
                    <td className="py-3.5 pr-6">{STATUS[payment.status]}</td>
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
