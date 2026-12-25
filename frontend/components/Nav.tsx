"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { clearAuth, getStoredUser, type User } from "@/lib/api";

export default function Nav() {
  const router = useRouter();
  const pathname = usePathname();
  const [user, setUser] = useState<User | null>(null);
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    setUser(getStoredUser());
  }, []);

  useEffect(() => {
    setMenuOpen(false);
  }, [pathname]);

  function logout() {
    clearAuth();
    setUser(null);
    setMenuOpen(false);
    router.push("/");
  }

  const links = [
    ["Dashboard", "/dashboard"],
    ["Coding", "/coding"],
    ["Roadmap", "/roadmap"],
    ["ATS", "/ats"],
    ["Questions", "/question-bank"],
    ["Analytics", "/analytics"],
    ["Extras", "/extras"],
    ["Voice", "/voice"],
    ...(user?.is_admin ? [["Admin", "/admin"]] : []),
  ];

  function linkClass(href: string) {
    const active =
      pathname === href || (href !== "/" && pathname.startsWith(`${href}/`));
    return `rounded-lg px-3 py-2 font-medium transition ${
      active
        ? "bg-indigo-50 text-indigo-700"
        : "text-slate-600 hover:bg-slate-100 hover:text-slate-950"
    }`;
  }

  return (
    <header className="sticky top-0 z-50 border-b border-slate-200/80 bg-white/90 backdrop-blur-xl">
      <div className="relative mx-auto flex h-[72px] max-w-7xl items-center justify-between px-5 lg:px-8">
        <Link href="/" className="flex items-center gap-3 text-slate-950">
          <span className="grid h-9 w-9 place-items-center rounded-xl bg-indigo-600 text-sm font-bold text-white shadow-[0_8px_20px_rgba(79,70,229,0.25)]">
            AI
          </span>
          <span className="text-[17px] font-bold tracking-tight">Mock Interview</span>
        </Link>
        {user ? (
          <nav className="hidden items-center gap-1 text-sm xl:flex" aria-label="Main navigation">
            {links.map(([label, href]) => (
              <Link key={href} href={href} className={linkClass(href)}>
                {label}
              </Link>
            ))}
            <Link
              href="/interview/new"
              className="ml-2 rounded-lg bg-slate-950 px-4 py-2.5 font-semibold text-white shadow-sm transition hover:bg-indigo-600"
            >
              New interview
            </Link>
            <span
              className="ml-2 grid h-9 w-9 place-items-center rounded-full bg-indigo-50 text-xs font-bold text-indigo-700"
              title={user.name}
              aria-label={user.name}
            >
              {user.name.slice(0, 1).toUpperCase()}
            </span>
            <button onClick={logout} className="ml-1 rounded-lg px-3 py-2 font-medium text-slate-600 transition hover:bg-slate-100 hover:text-slate-950">
              Log out
            </button>
          </nav>
        ) : (
          <nav className="hidden items-center gap-2 text-sm xl:flex" aria-label="Account navigation">
            <Link href="/login" className="rounded-lg px-4 py-2 font-semibold text-slate-600 hover:bg-slate-100 hover:text-slate-950">
              Log in
            </Link>
            <Link
              href="/register"
              className="rounded-lg bg-slate-950 px-4 py-2.5 font-semibold text-white shadow-sm transition hover:bg-indigo-600"
            >
              Register
            </Link>
          </nav>
        )}
        <button
          type="button"
          className="grid h-10 w-10 place-items-center rounded-xl border border-slate-200 text-slate-700 transition hover:bg-slate-50 xl:hidden"
          aria-label={menuOpen ? "Close navigation menu" : "Open navigation menu"}
          aria-expanded={menuOpen}
          aria-controls="mobile-navigation"
          onClick={() => setMenuOpen((open) => !open)}
        >
          <span className="text-xl leading-none" aria-hidden="true">{menuOpen ? "×" : "☰"}</span>
        </button>
        {menuOpen && (
          <nav
            id="mobile-navigation"
            aria-label="Main navigation"
            className="absolute inset-x-4 top-[calc(100%-4px)] z-50 max-h-[calc(100vh-88px)] overflow-y-auto rounded-2xl border border-slate-200 bg-white p-3 shadow-xl xl:hidden"
          >
            {user ? (
              <>
                <p className="px-3 py-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
                  Signed in as {user.name}
                </p>
                {links.map(([label, href]) => (
                  <Link
                    key={href}
                    href={href}
                    className={`block ${linkClass(href)}`}
                    onClick={() => setMenuOpen(false)}
                  >
                    {label}
                  </Link>
                ))}
                <Link
                  href="/interview/new"
                  className="mt-2 block rounded-lg bg-indigo-600 px-3 py-2.5 text-center font-semibold text-white hover:bg-indigo-700"
                  onClick={() => setMenuOpen(false)}
                >
                  New interview
                </Link>
                <button
                  onClick={logout}
                  className="mt-2 w-full rounded-lg px-3 py-2 text-left font-medium text-slate-600 hover:bg-slate-100"
                >
                  Log out
                </button>
              </>
            ) : (
              <div className="grid gap-2">
                <Link href="/login" className="rounded-lg px-3 py-2 font-medium text-slate-700 hover:bg-slate-100" onClick={() => setMenuOpen(false)}>
                  Log in
                </Link>
                <Link href="/register" className="rounded-lg bg-slate-950 px-3 py-2.5 text-center font-semibold text-white hover:bg-indigo-600" onClick={() => setMenuOpen(false)}>
                  Create account
                </Link>
              </div>
            )}
          </nav>
        )}
      </div>
    </header>
  );
}
