"use client";

import dynamic from "next/dynamic";
import { useMemo } from "react";

import { LogoMark } from "@/components/layout/logo-mark";
import { RoleSwitcher } from "@/components/layout/role-switcher";
import { LiveIndicator } from "@/components/ui/live-indicator";
import type { AppRole } from "@/lib/verdia";

const AuthCluster = dynamic(
  () => import("@/components/layout/auth-cluster").then((m) => m.AuthCluster),
  { ssr: false },
);

export function GlobalNav({ role }: { role: AppRole }) {
  const sideLabel = useMemo(() => (role === "insurer" ? "Insurer View" : "Patient View"), [role]);

  return (
    <nav className="global-nav">
      <span className="nav-corner nav-corner--tl" />
      <span className="nav-corner nav-corner--tr" />
      <span className="nav-corner nav-corner--bl" />
      <span className="nav-corner nav-corner--br" />

      <div className="global-nav__cluster">
        <div className="card-label">{sideLabel}</div>
      </div>

      <div className="global-nav__logo">
        <LogoMark />
      </div>

      <div className="global-nav__cluster global-nav__cluster--right">
        <RoleSwitcher role={role} />
        <LiveIndicator />
        <AuthCluster />
      </div>
    </nav>
  );
}
