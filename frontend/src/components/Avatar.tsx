const SIZES = {
  tiny: 'size-11 text-lg',
  small: 'size-16 text-xl',
  large: 'size-28 text-4xl',
}

/** Someone's photo, or their first letter if they have none, with a dot if they are online. */
export function Avatar({
  name,
  photoUrl,
  size = 'small',
  online = false,
}: {
  name: string
  photoUrl: string | null
  size?: keyof typeof SIZES
  online?: boolean
}) {
  const shape = `${SIZES[size]} shrink-0 rounded-full`
  // The name is always written beside it, so the picture itself says nothing new.
  const picture = photoUrl ? (
    <img src={photoUrl} alt="" className={`${shape} object-cover`} />
  ) : (
    <span
      aria-hidden
      className={`${shape} grid place-items-center bg-lavender font-bold text-brand`}
    >
      {[...name][0]?.toUpperCase()}
    </span>
  )
  if (!online) return picture
  return (
    <span className="relative shrink-0">
      {picture}
      <span className="absolute right-0 bottom-0 size-3.5 rounded-full border-2 border-white bg-green-600">
        <span className="sr-only">Online</span>
      </span>
    </span>
  )
}
