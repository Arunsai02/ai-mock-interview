"use client";

// Monaco editor, dynamically imported so it never runs during SSR and
// stays out of the initial bundle for non-coding pages.
import dynamic from "next/dynamic";

const MonacoEditor = dynamic(() => import("@monaco-editor/react"), {
  ssr: false,
  loading: () => (
    <div className="flex h-[420px] items-center justify-center rounded-md border border-slate-300 bg-slate-50 text-sm text-slate-500">
      Loading editor…
    </div>
  ),
});

const MONACO_LANGUAGES: Record<string, string> = {
  java: "java",
  python: "python",
  javascript: "javascript",
  cpp: "cpp",
};

export default function CodeEditor({
  language,
  value,
  onChange,
}: {
  language: string;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <div className="overflow-hidden rounded-md border border-slate-300">
      <MonacoEditor
        height="420px"
        language={MONACO_LANGUAGES[language] ?? "plaintext"}
        value={value}
        onChange={(next) => onChange(next ?? "")}
        theme="vs-dark"
        options={{
          minimap: { enabled: false },
          fontSize: 14,
          wordWrap: "on",
          automaticLayout: true,
          scrollBeyondLastLine: false,
        }}
      />
    </div>
  );
}
