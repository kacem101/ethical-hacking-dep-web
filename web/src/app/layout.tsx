import type { Metadata } from "next";
import { JetBrains_Mono, Plus_Jakarta_Sans } from "next/font/google";
import "./globals.css";
import { ActiveInstancesProvider } from "@/components/ActiveInstancesProvider";
import { AuthProvider } from "@/components/AuthProvider";
import { Navbar } from "@/components/Navbar";

const sans = Plus_Jakarta_Sans({
  subsets: ["latin"],
  variable: "--font-sans",
  display: "swap",
});

const mono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-mono",
  display: "swap",
});

export const metadata: Metadata = {
  title: "Ethical Hacking — Web, Cloud & Network Range",
  description:
    "Shared learning manual, container/K3s lab launcher, and skill tracker for Ethical Hacking across Web, Cloud, and Network security.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${sans.variable} ${mono.variable} dark`}>
      <body className="min-h-dvh bg-[var(--eh-canvas)] font-sans text-[var(--eh-text-primary)] antialiased">
        <AuthProvider>
          <ActiveInstancesProvider>
            <div className="flex min-h-dvh flex-col">
              <Navbar />
              <main className="mx-auto w-full max-w-[1380px] flex-1 px-4 py-6 sm:px-6 lg:px-8">
                {children}
              </main>
            </div>
          </ActiveInstancesProvider>
        </AuthProvider>
      </body>
    </html>
  );
}
