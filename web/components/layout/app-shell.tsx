import { ReactNode } from "react";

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
  return (
    <>
      <LayoutBackdrop />
      <AnnouncementTicker />
      <GlobalNav role={role} />
      <div className="layout-grid">
        <div className="layout-subgrid">
          <div data-content-grid className="app-shell__page">
            {children}
          </div>
        </div>
      </div>
    </>
  );
}
