// Simple score bar (0-10). Recharts dashboard comes in TODO.md step 3.

export default function ScoreBar({
  label,
  score,
}: {
  label: string;
  score: number;
}) {
  const pct = Math.max(0, Math.min(100, score * 10));
  const color =
    score >= 7 ? "bg-emerald-500" : score >= 5 ? "bg-amber-500" : "bg-red-500";
  return (
    <div>
      <div className="mb-1 flex items-center justify-between text-sm">
        <span className="capitalize text-slate-600">{label}</span>
        <span className="font-semibold">{score.toFixed(1)} / 10</span>
      </div>
      <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200">
        <div className={`h-full rounded-full ${color}`} style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}
