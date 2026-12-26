import { NextResponse } from "next/server";
import { COOKIE } from "@/lib/sessao";

export async function POST() {
  const r = new NextResponse(null, { status: 303, headers: { Location: "/entrar" } });
  r.cookies.delete(COOKIE);
  return r;
}
