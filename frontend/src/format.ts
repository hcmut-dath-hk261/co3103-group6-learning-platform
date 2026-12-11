// One place for dates and numbers, always in English whatever the browser language is.
const LOCALE = 'en-US'

const dateFormat = new Intl.DateTimeFormat(LOCALE, { dateStyle: 'medium' })
const dateTimeFormat = new Intl.DateTimeFormat(LOCALE, { dateStyle: 'medium', timeStyle: 'short' })
const numberFormat = new Intl.NumberFormat(LOCALE)

export const formatDate = (value: string | number | Date) => dateFormat.format(new Date(value))
export const formatDateTime = (value: string | number | Date) => dateTimeFormat.format(new Date(value))
export const formatNumber = (value: number) => numberFormat.format(value)
