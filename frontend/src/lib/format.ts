import type { NewAddress } from '../api/addresses'

const dateFormat = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'Asia/Kathmandu',
  day: 'numeric',
  month: 'short',
  year: 'numeric',
})

/** The API sends UTC; people see the date in Nepal. */
export const formatDate = (iso: string) => dateFormat.format(new Date(iso))

/** +9779841234567 becomes +977 9841234567. */
export const formatPhone = (phone: string) => phone.replace(/^\+977/, '+977 ')

/** 35000 paisa becomes Rs 350. */
export const formatRupees = (paisa: number) => `Rs ${(paisa / 100).toLocaleString('en-IN')}`

export const formatExperience = (years: number) =>
  years === 0
    ? 'New to this work'
    : years === 1
      ? '1 year of experience'
      : `${years} years of experience`

const inNepal = (options: Intl.DateTimeFormatOptions) =>
  new Intl.DateTimeFormat('en-GB', { timeZone: 'Asia/Kathmandu', ...options })

const dayFormat = inNepal({ weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' })
const timeFormat = inNepal({ hour: 'numeric', minute: '2-digit', hour12: true })

/** Thu, 24 Dec 2026 */
export const formatDay = (iso: string) => dayFormat.format(new Date(iso))

/** 10:00 am */
export const formatTime = (iso: string) => timeFormat.format(new Date(iso))

export const formatHours = (hours: number) => (hours === 1 ? '1 hour' : `${hours} hours`)

/** The date in Nepal, some days from now, as YYYY-MM-DD for date inputs. */
export function nepalDate(daysAhead = 0) {
  const moment = new Date(Date.now() + daysAhead * 24 * 60 * 60 * 1000)
  // Swedish dates are written the way date inputs need them.
  return new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Kathmandu' }).format(moment)
}

/** Index 0 is Monday, as in the API. */
export const WEEKDAYS = [
  'Monday',
  'Tuesday',
  'Wednesday',
  'Thursday',
  'Friday',
  'Saturday',
  'Sunday',
]
/** The week in Nepal starts on Sunday. */
export const WEEK_ORDER = [6, 0, 1, 2, 3, 4, 5]

/** 9 becomes 9:00 am, and 17 becomes 5:00 pm. */
export const formatClock = (hour: number) =>
  `${hour % 12 || 12}:00 ${hour < 12 ? 'am' : 'pm'}`

export const formatAddress = ({ tole, municipality, ward_no, district, landmark }: NewAddress) =>
  `${tole}, ${municipality}-${ward_no}, ${district}${landmark && ` (${landmark})`}`
