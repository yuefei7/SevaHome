const SIZES = {
  small: 'size-16 text-xl',
  large: 'size-28 text-4xl',
}

/** A worker's photo, or their first letter if they have not added one. */
export function Avatar({
  name,
  photoUrl,
  size = 'small',
}: {
  name: string
  photoUrl: string | null
  size?: keyof typeof SIZES
}) {
  const shape = `${SIZES[size]} shrink-0 rounded-full`
  // The name is always written beside it, so the picture itself says nothing new.
  if (photoUrl) return <img src={photoUrl} alt="" className={`${shape} object-cover`} />
  return (
    <span
      aria-hidden
      className={`${shape} grid place-items-center bg-lavender font-bold text-brand`}
    >
      {[...name][0]?.toUpperCase()}
    </span>
  )
}
