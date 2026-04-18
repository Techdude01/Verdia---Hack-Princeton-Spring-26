"use client";

import Link from "next/link";
import { SignedIn, SignedOut, UserButton } from "@clerk/nextjs";
import { HeartPulse } from "lucide-react";

import { HealthProfilePanel } from "@/components/HealthProfilePanel";

export function AuthCluster() {
  return (
    <>
      <SignedIn>
        <UserButton>
          <UserButton.UserProfilePage
            label="Health"
            url="health"
            labelIcon={<HeartPulse size={16} />}
          >
            <HealthProfilePanel />
          </UserButton.UserProfilePage>
        </UserButton>
      </SignedIn>
      <SignedOut>
        <Link href="/sign-in" className="global-nav__link">
          Sign in
        </Link>
      </SignedOut>
    </>
  );
}
