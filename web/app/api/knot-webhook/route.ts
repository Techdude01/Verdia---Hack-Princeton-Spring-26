import { NextRequest, NextResponse } from "next/server";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export async function POST(req: NextRequest) {
  const body = await req.text();
  const sig = req.headers.get("x-knot-signature") || "";
  const res = await fetch(`${API_URL}/webhook/knot`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Knot-Signature": sig },
    body,
  });
  const text = await res.text();
  return new NextResponse(text, { status: res.status });
}
