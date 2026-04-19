"use client";

import { ReactNode } from "react";
import { useAuth } from "@clerk/nextjs";

import { AnnouncementTicker } from "@/components/layout/announcement-ticker";
import { GlobalNav } from "@/components/layout/global-nav";
import { LayoutBackdrop } from "@/components/layout/layout-backdrop";
import type { AppRole } from "@/lib/verdia";

export function AppShell({
  children,
  role,
}: {
  children: ReactNode;
  role: AppRole;
}) {
  const { isSignedIn } = useAuth();

  return (
    <div
      className={`app-shell app-shell--${role}${isSignedIn ? "" : " app-shell--with-ticker"}`}
      data-role={role}
    >
      <div aria-hidden="true" className="role-theme-wash" />
      <LayoutBackdrop />
      {!isSignedIn ? <AnnouncementTicker /> : null}
      <GlobalNav role={role} />
      <div className="layout-grid">
        <div className="layout-subgrid">
          <div data-content-grid className="app-shell__page">
            {children}
          </div>
        </div>
      </div>
    </div>
  );
}
