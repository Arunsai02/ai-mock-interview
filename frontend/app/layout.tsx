import type { Metadata } from "next";

import Nav from "@/components/Nav";

import "./globals.css";

export const metadata: Metadata = {
  title: "AI Mock Interview",
  description:
    "Practice role-based mock interviews with scored feedback and weak-topic tracking.",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>
        <Nav />
        <main className="mx-auto max-w-5xl px-4 py-8">{children}</main>
      </body>
    </html>
  );
}
