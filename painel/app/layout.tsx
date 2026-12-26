import type { Metadata, Viewport } from "next";
import { IBM_Plex_Sans, Marcellus } from "next/font/google";
import type { ReactNode } from "react";
import "./globals.css";

const fonte = IBM_Plex_Sans({ subsets: ["latin"], weight: ["400", "500", "600"], variable: "--fonte" });
const grife = Marcellus({ subsets: ["latin"], weight: "400", variable: "--grife" });
export const metadata: Metadata = { title: "Trader.AI", description: "Painel do projeto", robots: { index: false, follow: false } };
export const viewport: Viewport = { themeColor: "#0a0a09" };

export default function Raiz({ children }: { children: ReactNode }) {
  return <html lang="pt-BR" className={`${fonte.variable} ${grife.variable}`}><body>{children}</body></html>;
}
