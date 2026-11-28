// The language asked for in the address (?lang=en) is handed to the layout, which
// cannot read the address itself: an English link is English from the first byte.
import { NextResponse, type NextRequest } from "next/server";

export function proxy(request: NextRequest) {
  const headers = new Headers(request.headers);
  headers.set("x-glofas-ewds-lang", request.nextUrl.searchParams.get("lang") === "en" ? "en" : "it");
  return NextResponse.next({ request: { headers } });
}

export const config = { matcher: "/" };
