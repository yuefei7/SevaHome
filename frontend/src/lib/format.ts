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
