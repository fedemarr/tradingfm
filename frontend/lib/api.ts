let token = "";
export async function request<T>(
  path: string,
  workspace: string,
  body?: unknown,
): Promise<T> {
  if (body !== undefined && !token) {
    const response = await fetch("/api/session");
    const json = await response.json();
    if (!response.ok) throw new Error("No se pudo iniciar sesión local");
    token = json.data.token;
  }
  const response = await fetch(
    `/api/${path}${path.includes("?") ? "&" : "?"}workspace=${workspace}`,
    {
      method: body === undefined ? "GET" : "POST",
      headers: { "Content-Type": "application/json", "X-Pulse-Token": token },
      ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    },
  );
  const json = await response.json();
  if (!response.ok) {
    const message =
      typeof json.error === "string"
        ? json.error
        : json.error?.message ||
          (json.detail
            ? JSON.stringify(json.detail)
            : "Servicio no disponible");
    throw new Error(message);
  }
  return json.data as T;
}
export const money = (value: unknown, currency = "") =>
  value === null || value === undefined
    ? "Sin datos"
    : `${new Intl.NumberFormat("es-AR", { maximumFractionDigits: 2 }).format(Number(value))}${currency ? " " + currency : ""}`;
export const date = (value: unknown) =>
  value
    ? new Intl.DateTimeFormat("es-AR", {
        timeZone: "America/Argentina/Buenos_Aires",
        dateStyle: "short",
        timeStyle: "short",
      }).format(new Date(String(value)))
    : "—";
