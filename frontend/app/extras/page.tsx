"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import {
  api,
  getToken,
  type Bookmark,
  type Company,
  type DailyChallenge,
  type Reminder,
  type SessionSummary,
} from "@/lib/api";

const inputClass =
  "w-full rounded-md border border-slate-300 px-3 py-2 shadow-sm outline-none transition focus:border-slate-900 focus:ring-2 focus:ring-slate-200";
const cardClass = "rounded-xl border border-slate-200 bg-white p-6 shadow-sm";

export default function ExtrasPage() {
  const router = useRouter();
  const [companies, setCompanies] = useState<Company[]>([]);
  const [company, setCompany] = useState<Company | null>(null);
  const [challenge, setChallenge] = useState<DailyChallenge | null>(null);
  const [bookmarks, setBookmarks] = useState<Bookmark[]>([]);
  const [reminders, setReminders] = useState<Reminder[]>([]);
  const [sessions, setSessions] = useState<SessionSummary[]>([]);
  const [languages, setLanguages] = useState<string[]>(["English"]);
  const [language, setLanguage] = useState("English");
  const [reminderTitle, setReminderTitle] = useState("");
  const [reminderAt, setReminderAt] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const load = useCallback(async () => {
    const [companyList, daily, bookmarkList, reminderList, sessionList, languageData] =
      await Promise.all([
        api.listCompanies(),
        api.dailyChallenge(),
        api.listBookmarks(),
        api.listReminders(),
        api.listSessions(),
        api.listLanguages(),
      ]);
    setCompanies(companyList);
    setChallenge(daily);
    setBookmarks(bookmarkList);
    setReminders(reminderList);
    setSessions(sessionList.slice(0, 10));
    setLanguages(languageData.languages);
    setLanguage(languageData.preferred_language);
  }, []);

  useEffect(() => {
    if (!getToken()) {
      router.push("/login");
      return;
    }
    load().catch((err) =>
      setError(err instanceof Error ? err.message : "Failed to load extras"),
    );
  }, [router, load]);

  async function guard(action: () => Promise<void>) {
    setError(null);
    try {
      await action();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something failed");
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Extras</h1>
        <p className="text-sm text-slate-500">
          Company prep, daily challenge, bookmarks, replay, language and reminders.
        </p>
      </div>
      {error && (
        <p className="rounded-md border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">{error}</p>
      )}
      {message && (
        <p className="rounded-md border border-emerald-200 bg-emerald-50 px-4 py-2 text-sm text-emerald-700">{message}</p>
      )}

      {challenge && (
        <section className={cardClass}>
          <h2 className="font-semibold">Daily challenge — {challenge.date}</h2>
          <p className="mt-1 font-medium">{challenge.title}</p>
          <p className="text-sm text-slate-600">{challenge.description}</p>
          <p className="mt-1 text-sm text-slate-500">
            Total completed: {challenge.total_completed}
          </p>
          <button
            disabled={challenge.completed}
            onClick={() =>
              guard(async () => setChallenge(await api.completeDailyChallenge()))
            }
            className="mt-3 rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-700 disabled:opacity-50"
          >
            {challenge.completed ? "Completed today ✓" : "Mark complete"}
          </button>
        </section>
      )}

      <section className={cardClass}>
        <h2 className="font-semibold">Company-specific preparation</h2>
        <div className="mt-3 flex flex-wrap gap-2">
          {companies.map((item) => (
            <button
              key={item.slug}
              onClick={() =>
                guard(async () => setCompany(await api.companyDetail(item.slug)))
              }
              className={`rounded-full px-3 py-1.5 text-sm font-medium ${
                company?.slug === item.slug
                  ? "bg-slate-900 text-white"
                  : "border border-slate-300 hover:bg-slate-100"
              }`}
            >
              {item.name}
            </button>
          ))}
        </div>
        {company && (
          <div className="mt-4 space-y-3 text-sm">
            <p>
              <strong>Focus:</strong> {company.focus.join(", ")} ·{" "}
              <strong>Coding difficulty:</strong> {company.coding_difficulty}
            </p>
            <ul className="list-inside list-disc text-slate-700">
              {company.tips.map((tip) => (
                <li key={tip}>{tip}</li>
              ))}
            </ul>
            <h3 className="font-semibold">Question collection</h3>
            <ol className="list-inside list-decimal space-y-1">
              {(company.questions ?? []).map((question) => (
                <li key={question.id}>
                  {question.question_text}{" "}
                  <span className="text-slate-500">({question.topic})</span>
                </li>
              ))}
            </ol>
            <div className="flex flex-wrap gap-2">
              <Link
                href="/interview/new"
                className="rounded-md bg-slate-900 px-3 py-1.5 font-medium text-white hover:bg-slate-700"
              >
                Start mock interview
              </Link>
              <Link
                href="/coding"
                className="rounded-md border border-slate-300 px-3 py-1.5 font-medium hover:bg-slate-100"
              >
                Practice coding
              </Link>
            </div>
          </div>
        )}
      </section>

      <div className="grid gap-6 lg:grid-cols-2">
        <section className={cardClass}>
          <h2 className="font-semibold">Bookmarks</h2>
          {bookmarks.length === 0 ? (
            <p className="mt-2 text-sm text-slate-500">
              No bookmarks yet — bookmark difficult questions from the{" "}
              <Link href="/question-bank" className="underline">question bank</Link>.
            </p>
          ) : (
            <ul className="mt-2 space-y-2 text-sm">
              {bookmarks.map((bookmark) => (
                <li key={bookmark.id} className="flex items-start justify-between gap-2">
                  <span>
                    {bookmark.question_text}{" "}
                    <span className="text-slate-500">({bookmark.topic})</span>
                  </span>
                  <button
                    onClick={() =>
                      guard(async () => {
                        await api.deleteBookmark(bookmark.id);
                        setBookmarks(bookmarks.filter((b) => b.id !== bookmark.id));
                      })
                    }
                    className="text-slate-500 hover:text-slate-900"
                  >
                    Remove
                  </button>
                </li>
              ))}
            </ul>
          )}

          <h2 className="mt-6 font-semibold">Session replay</h2>
          {sessions.length === 0 ? (
            <p className="mt-2 text-sm text-slate-500">No interviews yet.</p>
          ) : (
            <ul className="mt-2 space-y-1 text-sm">
              {sessions.map((session) => (
                <li key={session.id}>
                  <Link href={`/replay/${session.id}`} className="font-medium hover:underline">
                    Replay: {session.role}
                  </Link>{" "}
                  <span className="text-slate-500">
                    {session.status}
                    {session.overall_score !== null && ` · ${session.overall_score}/10`}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className={cardClass}>
          <h2 className="font-semibold">Interview language</h2>
          <p className="mt-1 text-sm text-slate-500">
            Real-LLM mode generates in this language; mock bank is English.
          </p>
          <select
            aria-label="Preferred language"
            value={language}
            onChange={(e) =>
              guard(async () => {
                const user = await api.setLanguage(e.target.value);
                setLanguage(user.preferred_language ?? e.target.value);
                setMessage(`Language set to ${e.target.value}.`);
              })
            }
            className={`${inputClass} mt-2`}
          >
            {languages.map((item) => (
              <option key={item} value={item}>{item}</option>
            ))}
          </select>

          <h2 className="mt-6 font-semibold">Reminders</h2>
          <div className="mt-2 space-y-2">
            <input
              aria-label="Reminder title"
              value={reminderTitle}
              onChange={(e) => setReminderTitle(e.target.value)}
              placeholder="e.g. Practice coding for 1 hour"
              className={inputClass}
            />
            <input
              aria-label="Reminder time"
              type="datetime-local"
              value={reminderAt}
              onChange={(e) => setReminderAt(e.target.value)}
              className={inputClass}
            />
            <button
              disabled={!reminderTitle.trim() || !reminderAt}
              onClick={() =>
                guard(async () => {
                  const created = await api.createReminder({
                    title: reminderTitle,
                    message: "",
                    remind_at: new Date(reminderAt).toISOString(),
                    channel: "in_app",
                  });
                  setReminders([...reminders, created]);
                  setReminderTitle("");
                  setReminderAt("");
                })
              }
              className="rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-700 disabled:opacity-50"
            >
              Add reminder
            </button>
          </div>
          <ul className="mt-3 space-y-2 text-sm">
            {reminders.map((reminder) => (
              <li key={reminder.id} className="flex flex-wrap items-center justify-between gap-2">
                <span className={reminder.status === "done" ? "line-through" : ""}>
                  {reminder.title}{" "}
                  <span className="text-slate-500">
                    {new Date(reminder.remind_at).toLocaleString()}
                    {reminder.due && " · DUE"}
                  </span>
                </span>
                <span className="flex gap-2">
                  {reminder.status !== "done" && (
                    <button
                      onClick={() =>
                        guard(async () => {
                          const updated = await api.completeReminder(reminder.id);
                          setReminders(reminders.map((r) => (r.id === updated.id ? updated : r)));
                        })
                      }
                      className="font-medium text-slate-600 hover:text-slate-900"
                    >
                      Done
                    </button>
                  )}
                  <button
                    onClick={() =>
                      guard(async () => {
                        await api.sendReminderEmail(reminder.id);
                        setMessage("Reminder email sent.");
                      })
                    }
                    className="font-medium text-slate-600 hover:text-slate-900"
                  >
                    Email me
                  </button>
                  <button
                    onClick={() =>
                      guard(async () => {
                        await api.deleteReminder(reminder.id);
                        setReminders(reminders.filter((r) => r.id !== reminder.id));
                      })
                    }
                    className="font-medium text-slate-600 hover:text-slate-900"
                  >
                    Delete
                  </button>
                </span>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </div>
  );
}
