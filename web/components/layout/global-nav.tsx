"use client";

import Link from "next/link";
import { SignedIn, SignedOut, UserButton } from "@clerk/nextjs";
import { Menu } from "lucide-react";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { usePathname } from "next/navigation";
import { useState } from "react";

import { LogoMark } from "@/components/layout/logo-mark";
import { RoleSwitcher } from "@/components/layout/role-switcher";
import { LiveIndicator } from "@/components/ui/live-indicator";
import type { AppRole } from "@/lib/verdia";

const NAV_LINKS: Record<AppRole, { label: string; href: string }[]> = {
  patient: [
    { label: "Overview", href: "/dashboard#overview" },
    { label: "Timeline", href: "/dashboard#timeline" },
    { label: "Trends", href: "/dashboard/trends" },
  ],
  insurer: [
    { label: "Cohort", href: "/insurer/cohort" },
    { label: "Members", href: "/insurer/members" },
    { label: "Claims", href: "/insurer/claims" },
  ],
};

export function GlobalNav({ role }: { role: AppRole }) {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const prefersReducedMotion = useReducedMotion();
  const links = NAV_LINKS[role];

  return (
    <>
      <nav className="global-nav">
        <span className="nav-corner nav-corner--tl" />
        <span className="nav-corner nav-corner--tr" />
        <span className="nav-corner nav-corner--bl" />
        <span className="nav-corner nav-corner--br" />

        <div className="global-nav__cluster">
          <button type="button" className="mobile-nav-button" onClick={() => setOpen((current) => !current)}>
            <Menu size={16} />
          </button>
          <div className="global-nav__links">
            {links.map((link) => (
              <Link
                key={link.href}
                href={link.href}
                className="global-nav__link"
                data-active={pathname === link.href || pathname.startsWith(link.href.split("#")[0])}
              >
                {link.label}
              </Link>
            ))}
          </div>
        </div>

        <div className="global-nav__logo">
          <LogoMark />
        </div>

        <div className="global-nav__cluster global-nav__cluster--right">
          <span className="role-badge">{role}</span>
          <RoleSwitcher role={role} />
          <LiveIndicator />
          <SignedIn>
            <UserButton />
          </SignedIn>
          <SignedOut>
            <Link href="/sign-in" className="global-nav__link">
              Sign in
            </Link>
          </SignedOut>
        </div>
      </nav>

      <AnimatePresence>
        {open ? (
          <motion.div
            className="mobile-drawer glass-card"
            initial={prefersReducedMotion ? false : { opacity: 0, y: -8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, y: -8 }}
            transition={{ duration: prefersReducedMotion ? 0 : 0.2, ease: "easeOut" }}
          >
            <div className="event-feed">
              {links.map((link) => (
                <Link key={link.href} href={link.href} className="global-nav__link" onClick={() => setOpen(false)}>
                  {link.label}
                </Link>
              ))}
            </div>
          </motion.div>
        ) : null}
      </AnimatePresence>
    </>
  );
}
