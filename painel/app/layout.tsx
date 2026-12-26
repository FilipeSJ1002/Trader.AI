import type { Metadata, Viewport } from "next";
import { IBM_Plex_Sans } from "next/font/google";
import type { ReactNode } from "react";
import "./globals.css";

const fonte = IBM_Plex_Sans({ subsets: ["latin"], weight: ["400", "500", "600"], variable: "--fonte" });
export const metadata: Metadata = { title: "Trader.AI", description: "Painel do projeto", robots: { index: false, follow: false } };
export const viewport: Viewport = { themeColor: [{ media: "(prefers-color-scheme: light)", color: "#f6f6f3" }, { media: "(prefers-color-scheme: dark)", color: "#101010" }] };

export default function Raiz({ children }: { children: ReactNode }) {
  return <html lang="pt-BR" className={fonte.variable}><body>{children}</body></html>;
}
