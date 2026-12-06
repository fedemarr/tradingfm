import type { Metadata } from "next";
import "./globals.css";
export const metadata: Metadata = {
  title: "Pulse · Trading e inversiones",
  description:
    "Tu espacio personal para decidir con contexto y registrar con claridad.",
};
export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="es">
      <body>{children}</body>
    </html>
  );
}
