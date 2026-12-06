import { NextRequest, NextResponse } from "next/server";
import basicAuth from "basic-auth";
import { createHash, timingSafeEqual } from "node:crypto";

function same(a: string, b: string) {
  return timingSafeEqual(
    createHash("sha256").update(a).digest(),
    createHash("sha256").update(b).digest(),
  );
}
export function proxy(request: NextRequest) {
  if (process.env.HOSTED_MODE !== "true") return NextResponse.next();
  const user = process.env.PULSE_AUTH_USERNAME || "";
  const password = process.env.PULSE_AUTH_PASSWORD || "";
  const credentials = basicAuth.parse(
    request.headers.get("authorization") || "",
  );
  if (
    !user ||
    password.length < 20 ||
    !credentials ||
    !same(credentials.name, user) ||
    !same(credentials.pass, password)
  ) {
    return new NextResponse("Pulse requiere acceso privado.", {
      status: 401,
      headers: {
        "WWW-Authenticate": 'Basic realm="Pulse", charset="UTF-8"',
        "Cache-Control": "no-store",
      },
    });
  }
  return NextResponse.next();
}
export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};
