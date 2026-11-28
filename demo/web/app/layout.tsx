import type { Metadata, Viewport } from "next";
import { headers } from "next/headers";
// Bootstrap Italia, the kit of the Italian public administration: served from here, no CDN.
import "bootstrap-italia/dist/css/bootstrap-italia.min.css";
import "./globals.css";

// The title is written by the page, with the name of the place and in its language.
export const metadata: Metadata = {
  description:
    "The demo of glofas-ewds: the river nearest a place in GloFAS, how far the model can be trusted there, its discharge and its forecast. Model discharge, not an alert.",
};

export const viewport: Viewport = { width: "device-width", initialScale: 1 };

export default async function Layout({ children }: { children: React.ReactNode }) {
  // Set by proxy.ts from ?lang=; Italian when nothing was asked.
  const lang = (await headers()).get("x-glofas-ewds-lang") === "en" ? "en" : "it";
  return (
    <html lang={lang}>
      <body>{children}</body>
    </html>
  );
}
