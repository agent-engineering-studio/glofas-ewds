import type { Metadata, Viewport } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "glofas-ewds · il fiume di un luogo",
  description:
    "The demo of glofas-ewds: the river nearest a place in GloFAS, how far the model can be trusted there, its discharge and its forecast. Model discharge, not an alert.",
};

export const viewport: Viewport = { width: "device-width", initialScale: 1 };

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="it">
      <body>{children}</body>
    </html>
  );
}
