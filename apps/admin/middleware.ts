import { NextResponse, type NextRequest } from "next/server";

// Optional HTTP Basic auth: set DASHBOARD_USER and DASHBOARD_PASSWORD in Vercel to protect the dashboard.
export function middleware(req: NextRequest) {
  const user = process.env.DASHBOARD_USER;
  const pass = process.env.DASHBOARD_PASSWORD;
  if (!user || !pass) return NextResponse.next();
  const header = req.headers.get("authorization") ?? "";
  const [scheme, encoded] = header.split(" ");
  if (scheme === "Basic" && encoded) {
    const [u, ...rest] = atob(encoded).split(":");
    if (u === user && rest.join(":") === pass) return NextResponse.next();
  }
  return new NextResponse("Authentication required", {
    status: 401, headers: { "WWW-Authenticate": 'Basic realm="Haniti admin"' },
  });
}

// Only the internal dashboard is protected; the consumer app at "/" is public.
export const config = { matcher: ["/admin", "/admin/:path*"] };
