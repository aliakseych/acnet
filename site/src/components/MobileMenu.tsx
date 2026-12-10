import { useState } from "react";

interface Link {
  href: string;
  label: string;
}

interface Props {
  links: Link[];
  menuLabel: string;
  closeLabel: string;
  ctaHref: string;
  ctaLabel: string;
}

export default function MobileMenu({ links, menuLabel, closeLabel, ctaHref, ctaLabel }: Props) {
  const [open, setOpen] = useState(false);
  return (
    <div className="md:hidden">
      <button
        type="button"
        aria-expanded={open}
        aria-controls="mobile-nav"
        onClick={() => setOpen((value) => !value)}
        className="rounded border border-navy/20 px-3 py-1 text-sm text-navy"
      >
        {open ? closeLabel : menuLabel}
      </button>
      {open && (
        <nav id="mobile-nav" aria-label="Mobile" className="absolute inset-x-0 top-full border-b border-navy/10 bg-parchment px-5 pb-5 shadow-sm">
          <ul className="flex flex-col gap-1">
            {links.map((link) => (
              <li key={link.href}>
                <a href={link.href} onClick={() => setOpen(false)} className="block py-2 text-base text-ink">
                  {link.label}
                </a>
              </li>
            ))}
            <li>
              <a href={ctaHref} rel="noopener" className="mt-2 inline-block rounded bg-navy px-4 py-2 text-sm font-medium text-parchment">
                {ctaLabel}
              </a>
            </li>
          </ul>
        </nav>
      )}
    </div>
  );
}
