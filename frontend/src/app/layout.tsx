import type { Metadata } from "next";
import { AuthProvider } from "@/components/auth/AuthProvider";
import "./globals.css";

export const metadata: Metadata = {
  title: "REPORTVAANI — Don't Just Read It. Understand It.",
  description:
    "ChatGPT-style, voice-first, multilingual AI document and health assistant for Indian patients, senior citizens, families, and legal document readers.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-slate-50 text-slate-900 antialiased text-base">
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
