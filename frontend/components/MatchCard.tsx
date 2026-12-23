"use client";

// Resume-JD match display (TODO step 6): embedding cosine similarity as a
// percentage bar, plus matched (green) and missing (amber) skill chips.
// Rendered only when the session has match data (resume + JD were given).

interface MatchCardProps {
  matchScore: number | null;
  matchedSkills: string[];
  missingSkills: string[];
}

export default function MatchCard({
  matchScore,
  matchedSkills,
  missingSkills,
}: MatchCardProps) {
  if (matchScore === null && matchedSkills.length === 0 && missingSkills.length === 0) {
    return null;
  }

  const percent =
    matchScore === null ? null : Math.max(0, Math.min(100, matchScore));
  const barColor =
    percent === null
      ? "bg-slate-400"
      : percent >= 70
        ? "bg-emerald-500"
        : percent >= 45
          ? "bg-amber-500"
          : "bg-red-500";

  return (
    <section
      aria-label="Resume match"
      className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-semibold">Resume–JD match</h2>
        {percent !== null && (
          <span className="text-2xl font-bold">{percent.toFixed(0)}%</span>
        )}
      </div>
      {percent !== null && (
        <div
          className="mt-3 h-3 w-full overflow-hidden rounded-full bg-slate-200"
          role="progressbar"
          aria-valuenow={Math.round(percent)}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-label="Resume match score"
        >
          <div
            className={`h-full transition-all ${barColor}`}
            style={{ width: `${percent}%` }}
          />
        </div>
      )}
      <p className="mt-2 text-sm text-slate-500">
        How closely your resume matches this job description. Questions in
        this interview were biased toward the missing skills below.
      </p>

      {matchedSkills.length > 0 && (
        <div className="mt-4">
          <p className="text-sm font-semibold text-emerald-700">
            Matched skills
          </p>
          <div className="mt-2 flex flex-wrap gap-2">
            {matchedSkills.map((skill) => (
              <span
                key={skill}
                className="rounded-full bg-emerald-100 px-3 py-1 text-sm font-medium text-emerald-900"
              >
                {skill}
              </span>
            ))}
          </div>
        </div>
      )}

      {missingSkills.length > 0 && (
        <div className="mt-4">
          <p className="text-sm font-semibold text-amber-700">
            Missing skills to learn
          </p>
          <div className="mt-2 flex flex-wrap gap-2">
            {missingSkills.map((skill) => (
              <span
                key={skill}
                className="rounded-full bg-amber-100 px-3 py-1 text-sm font-medium text-amber-900"
              >
                {skill}
              </span>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
