import type { Metadata } from "next";
import { IBM_Plex_Mono, Plus_Jakarta_Sans } from "next/font/google";
import Link from "next/link";
import BrandLogo from "@/components/BrandLogo";
import "./globals.css";

const jakarta = Plus_Jakarta_Sans({
  subsets: ["latin"],
  variable: "--font-sans",
  weight: ["400", "500", "600", "700"],
});

const plexMono = IBM_Plex_Mono({
  subsets: ["latin"],
  variable: "--font-mono",
  weight: ["400", "500", "600"],
});

export const metadata: Metadata = {
  title: "DocLedger — Document Auto-Fill & Admin Review",
  description: "Zero-cost offline OCR, split-screen verification, and database approval workflow.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${jakarta.variable} ${plexMono.variable}`}>
      <body className="min-h-screen bg-[#f7f6f2] font-sans text-[#0f172a] antialiased">
        <header className="sticky top-0 z-30 border-b border-[#e2e0d8] bg-white/95 backdrop-blur-sm">
          <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3 sm:px-6">
            <Link href="/" className="focus:outline-none">
              <BrandLogo />
            </Link>
            <nav className="flex items-center gap-2 text-sm font-medium">
              <Link
                href="/"
                className="rounded-md px-3 py-1.5 text-[#334155] transition-colors hover:bg-[#f1f0ea] hover:text-[#0f172a]"
              >
                Upload &amp; Check
              </Link>
              <Link
                href="/admin"
                className="rounded-md border border-[#d6d3c9] bg-white px-3.5 py-1.5 text-[#0f172a] transition-colors hover:border-[#0f172a] hover:bg-[#f7f6f2]"
              >
                Review Queue
              </Link>
            </nav>
          </div>
        </header>
        <main className="mx-auto max-w-7xl px-4 py-7 sm:px-6">{children}</main>
      </body>
    </html>
  );
}
