"use client";

import { ReactNode } from "react";
import { motion, useReducedMotion } from "framer-motion";

export function PageTransition({ children }: { children: ReactNode }) {
  const prefersReducedMotion = useReducedMotion();

  return (
    <motion.div
      className="page-motion"
      initial={prefersReducedMotion ? false : { opacity: 0, y: 10, scale: 0.995, filter: "blur(4px)" }}
      animate={{ opacity: 1, y: 0, scale: 1, filter: "blur(0px)" }}
      transition={{ duration: prefersReducedMotion ? 0 : 0.46, ease: "easeOut", staggerChildren: 0.06 }}
    >
      {children}
    </motion.div>
  );
}
