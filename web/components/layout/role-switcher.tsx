"use client";

import { usePathname, useRouter } from "next/navigation";
import { motion } from "framer-motion";

import type { AppRole } from "@/lib/verdia";

export function RoleSwitcher({ role }: { role: AppRole }) {
  const pathname = usePathname();
  const router = useRouter();

  function switchRole(nextRole: AppRole) {
    if (nextRole === role) return;
    if (nextRole === "insurer") {
      router.push("/insurer");
      return;
    }
    if (pathname.startsWith("/insurer")) {
      router.push("/dashboard");
      return;
    }
    router.push("/dashboard");
  }

  return (
    <div className="role-switcher" aria-label="Demo role switcher">
      <motion.span
        className="role-switcher__indicator"
        layoutId="role-switch-indicator"
        animate={{ x: role === "patient" ? "0%" : "100%" }}
        transition={{ duration: 0.2, ease: "easeOut" }}
      />
      <button
        type="button"
        className="role-switcher__button"
        data-active={role === "patient"}
        onClick={() => switchRole("patient")}
      >
        Patient
      </button>
      <button
        type="button"
        className="role-switcher__button"
        data-active={role === "insurer"}
        onClick={() => switchRole("insurer")}
      >
        Insurer
      </button>
    </div>
  );
}
