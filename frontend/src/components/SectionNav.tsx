import { NavLink } from 'react-router'

export interface Section {
  to: string
  label: string
}

/** Links between the pages of one role's account. */
export function SectionNav({ label, sections }: { label: string; sections: Section[] }) {
  return (
    <nav aria-label={label} className="border-b border-neutral-200">
      <div className="mx-auto flex max-w-6xl gap-1 overflow-x-auto px-2 sm:px-4">
        {sections.map(({ to, label }) => (
          <NavLink
            key={to}
            to={to}
            // Pages below a section keep it marked, but /provider is above all the others.
            end={to.lastIndexOf('/') === 0}
            className="border-b-3 border-transparent px-3 py-3.5 font-semibold whitespace-nowrap text-neutral-600 -outline-offset-2 hover:text-charcoal aria-[current=page]:border-brand aria-[current=page]:text-brand"
          >
            {label}
          </NavLink>
        ))}
      </div>
    </nav>
  )
}
