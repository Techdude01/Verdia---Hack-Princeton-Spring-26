import { ReactNode } from "react";
import Link from "next/link";
import { ArrowRight } from "lucide-react";

import { cn } from "@/lib/utils";

type StructuralButtonProps = {
  children: ReactNode;
  href?: string;
  variant?: "primary" | "secondary";
  className?: string;
};

function StructuralShell({
  children,
  className,
  variant = "primary",
}: {
  children: ReactNode;
  className?: string;
  variant?: "primary" | "secondary";
}) {
  return (
    <span className={cn("structural-button", variant === "primary" ? "structural-button--primary" : "structural-button--secondary", className)}>
      <span className="structural-button__corner structural-button__corner--tl" />
      <span className="structural-button__corner structural-button__corner--tr" />
      <span className="structural-button__corner structural-button__corner--bl" />
      <span className="structural-button__corner structural-button__corner--br" />
      <span className="structural-button__dot structural-button__dot--tl" />
      <span className="structural-button__dot structural-button__dot--tr" />
      <span className="structural-button__dot structural-button__dot--bl" />
      <span className="structural-button__dot structural-button__dot--br" />
      {children}
      <ArrowRight size={16} />
    </span>
  );
}

export function StructuralButton({
  children,
  href,
  variant = "primary",
  className,
}: StructuralButtonProps) {
  if (href) {
    return (
      <Link href={href}>
        <StructuralShell variant={variant} className={className}>
          {children}
        </StructuralShell>
      </Link>
    );
  }

  return (
    <button type="button" className={cn("border-0 bg-transparent p-0")}>
      <StructuralShell variant={variant} className={className}>
        {children}
      </StructuralShell>
    </button>
  );
}
