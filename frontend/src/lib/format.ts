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
