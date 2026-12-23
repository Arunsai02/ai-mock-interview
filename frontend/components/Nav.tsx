"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { clearAuth, getStoredUser, type User } from "@/lib/api";

export default function Nav() {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);

  useEffect(() => {
    setUser(getStoredUser());
  }, []);

  function logout() {
    clearAuth();
    setUser(null);
    router.push("/");
  }

  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-5xl items-center justify-between px-4 py-3">
        <Link href="/" className="text-lg font-bold text-slate-900">
          AI Mock Interview
        </Link>
        <nav className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
          {user ? (
            <>
              <Link href="/dashboard" className="text-slate-600 hover:text-slate-900">
                Dashboard
              </Link>
              <Link href="/coding" className="text-slate-600 hover:text-slate-900">
                Coding
              </Link>
              <Link href="/roadmap" className="text-slate-600 hover:text-slate-900">
                Roadmap
              </Link>
              <Link href="/ats" className="text-slate-600 hover:text-slate-900">
                ATS
              </Link>
              <Link href="/question-bank" className="text-slate-600 hover:text-slate-900">
                Questions
              </Link>
              <Link href="/analytics" className="text-slate-600 hover:text-slate-900">
                Analytics
              </Link>
              <Link href="/extras" className="text-slate-600 hover:text-slate-900">
                Extras
              </Link>
              <Link href="/voice" className="text-slate-600 hover:text-slate-900">
                Voice
              </Link>
              <Link
                href="/interview/new"
                className="rounded-md bg-slate-900 px-3 py-1.5 font-medium text-white hover:bg-slate-700"
              >
                New interview
              </Link>
              <span className="hidden text-slate-500 sm:inline">{user.name}</span>
              <button onClick={logout} className="text-slate-600 hover:text-slate-900">
                Log out
              </button>
            </>
          ) : (
            <>
              <Link href="/login" className="text-slate-600 hover:text-slate-900">
                Log in
              </Link>
              <Link
                href="/register"
                className="rounded-md bg-slate-900 px-3 py-1.5 font-medium text-white hover:bg-slate-700"
              >
                Register
              </Link>
            </>
          )}
        </nav>
      </div>
    </header>
  );
}
