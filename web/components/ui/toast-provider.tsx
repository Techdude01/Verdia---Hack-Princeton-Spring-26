"use client";

import { createContext, ReactNode, useContext, useMemo, useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";

import type { RiskLevel } from "@/lib/verdia";

type ToastTone = RiskLevel | "info";

type ToastItem = {
  id: string;
  title: string;
  description: string;
  tone: ToastTone;
};

type ToastInput = Omit<ToastItem, "id">;

const ToastContext = createContext<{ pushToast: (toast: ToastInput) => void } | null>(null);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const prefersReducedMotion = useReducedMotion();

  const value = useMemo(
    () => ({
      pushToast: (toast: ToastInput) => {
        const id = `${Date.now()}-${Math.random().toString(16).slice(2)}`;
        setToasts((current) => [...current, { ...toast, id }]);
        window.setTimeout(() => {
          setToasts((current) => current.filter((item) => item.id !== id));
        }, 4000);
      },
    }),
    [],
  );

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div className="toast-viewport">
        <AnimatePresence>
          {toasts.map((toast) => (
            <motion.div
              key={toast.id}
              className="toast-card"
              data-tone={toast.tone}
              initial={prefersReducedMotion ? false : { opacity: 0, x: 18, y: -4 }}
              animate={{ opacity: 1, x: 0, y: 0 }}
              exit={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, x: 18 }}
              transition={{ duration: prefersReducedMotion ? 0 : 0.24, ease: "easeOut" }}
            >
              <div className="card-label">{toast.title}</div>
              <div className="card-copy">{toast.description}</div>
            </motion.div>
          ))}
        </AnimatePresence>
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  const context = useContext(ToastContext);
  if (!context) {
    throw new Error("useToast must be used within ToastProvider");
  }
  return context;
}
