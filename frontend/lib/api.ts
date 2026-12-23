// API client + shared types. All backend calls go through here.

export const API_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

const TOKEN_KEY = "mock_interview_token";
const USER_KEY = "mock_interview_user";

export interface User {
  id: number;
  name: string;
  email: string;
  has_resume: boolean;
  is_admin?: boolean;
  preferred_language?: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface Answer {
  id: number;
  answer_text: string;
  correctness: number;
  depth: number;
  clarity: number;
  examples: number;
  average_score: number;
  strengths: string[];
  gaps: string[];
  weak_topics: string[];
  ideal_answer_outline: string;
}

export interface Question {
  id: number;
  question_text: string;
  topic: string;
  order_index: number;
  is_follow_up: boolean;
  answer: Answer | null;
}

export interface SessionSummary {
  id: number;
  role: string;
  topics: string[];
  difficulty: string;
  status: string;
  overall_score: number | null;
  total_questions: number;
  answered_questions: number;
  created_at: string;
  completed_at: string | null;
  // Resume-JD matching (TODO step 6): cosine similarity 0-100, null when
  // no resume was on file or no job description was pasted.
  match_score: number | null;
  matched_skills: string[];
  missing_skills: string[];
}

export interface SessionDetail extends SessionSummary {
  job_description: string | null;
  questions: Question[];
  current_question: Question | null;
  weak_topics: string[];
}

export interface SubmitAnswerResponse {
  evaluation: Answer;
  follow_up_question: string | null;
  session_status: string;
  overall_score: number | null;
  next_question: Question | null;
  answered_questions: number;
  total_questions: number;
}

export interface Dashboard {
  total_sessions: number;
  completed_sessions: number;
  average_score: number | null;
  recent_scores: {
    session_id: number;
    role: string;
    overall_score: number | null;
    created_at: string;
  }[];
  weak_topics: { topic: string; count: number }[];
  topic_averages: { topic: string; average_score: number; answers: number }[];
}

export interface ResumeUploadResponse {
  character_count: number;
  preview: string;
  embedding_stored: boolean;
}

export interface TranscribeResponse {
  text: string;
}

// --- Coding Interview Mode (ROADMAP Phase 1) --------------------------------

export type CodingLanguage = "java" | "python" | "javascript" | "cpp";

export interface CodingQuestion {
  id: number;
  title: string;
  topic: string;
  description: string;
  examples: { input: string; output: string; explanation: string }[];
  constraints: string[];
  starter_code: Record<string, string>;
  test_cases: { stdin: string; expected_stdout: string }[];
  total_hints: number;
  expected_time_complexity: string;
  expected_space_complexity: string;
  source: string;
}

export interface CodingTestResult {
  stdin: string;
  expected_stdout: string | null;
  stdout: string;
  stderr: string;
  compile_output: string;
  status: string;
  passed: boolean | null;
  time_seconds: number | null;
  memory_kb: number | null;
}

export interface CodeFeedback {
  correctness: number;
  quality: number;
  complexity: number;
  strengths: string[];
  gaps: string[];
  complexity_note: string;
  source: string;
}

export interface CodingAttempt {
  id: number;
  session_id: number;
  kind: string;
  language: string;
  code: string;
  custom_input: string | null;
  results: CodingTestResult[];
  passed_count: number | null;
  total_count: number | null;
  feedback: CodeFeedback | null;
  hints_used: number;
  created_at: string;
}

export interface CodingSessionSummary {
  id: number;
  role: string;
  skills: string[];
  language: string;
  difficulty: string;
  status: string;
  title: string;
  topic: string;
  hints_revealed: number;
  best_passed: number | null;
  best_total: number | null;
  attempt_count: number;
  created_at: string;
  completed_at: string | null;
}

export interface CodingSessionDetail extends CodingSessionSummary {
  question: CodingQuestion;
  revealed_hints: string[];
  attempts: CodingAttempt[];
}

export interface CodingHintResponse {
  hint: string | null;
  hints_revealed: number;
  total_hints: number;
  has_more: boolean;
}

// --- Personalized Learning Roadmap (ROADMAP Phase 2) ------------------------

export interface RoadmapTask {
  id: number;
  day_number: number;
  title: string;
  description: string;
  topic: string;
  practice: string;
  completed: boolean;
  completed_at: string | null;
}

export interface Roadmap {
  id: number;
  duration_days: number;
  weak_topics: { topic: string; average_score: number | null; signals: number }[];
  summary: string;
  source: string;
  based_on_sessions: number;
  completion_percent: number;
  tasks: RoadmapTask[];
  created_at: string;
  updated_at: string | null;
}

// --- Token storage (localStorage; fine for this base version) --------------

export function saveAuth(auth: AuthResponse) {
  localStorage.setItem(TOKEN_KEY, auth.access_token);
  localStorage.setItem(USER_KEY, JSON.stringify(auth.user));
}

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function getStoredUser(): User | null {
  if (typeof window === "undefined") return null;
  const raw = localStorage.getItem(USER_KEY);
  return raw ? (JSON.parse(raw) as User) : null;
}

export function clearAuth() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

// --- Fetch helper ------------------------------------------------------------

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getToken();
  const response = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...options.headers,
    },
  });

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      if (typeof body.detail === "string") message = body.detail;
    } catch {
      // keep default message
    }
    throw new Error(message);
  }
  return response.json() as Promise<T>;
}

// --- Endpoints ---------------------------------------------------------------

export const api = {
  register: (name: string, email: string, password: string) =>
    request<AuthResponse>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ name, email, password }),
    }),

  login: (email: string, password: string) =>
    request<AuthResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),

  demoLogin: () =>
    request<AuthResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({
        email: "demo@mockinterview.test",
        password: "Password123",
      }),
    }),

  createSession: (payload: {
    role: string;
    topics: string[];
    difficulty: string;
    job_description?: string;
    num_questions: number;
    language?: string;
  }) =>
    request<SessionDetail>("/sessions", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listSessions: () => request<SessionSummary[]>("/sessions"),

  getSession: (id: number) => request<SessionDetail>(`/sessions/${id}`),

  submitAnswer: (sessionId: number, questionId: number, answerText: string) =>
    request<SubmitAnswerResponse>(`/sessions/${sessionId}/answer`, {
      method: "POST",
      body: JSON.stringify({ question_id: questionId, answer_text: answerText }),
    }),

  dashboard: () => request<Dashboard>("/dashboard"),

  listCompanies: () => request<Company[]>("/extras/companies"),
  companyDetail: (slug: string) => request<Company>(`/extras/companies/${slug}`),
  dailyChallenge: () => request<DailyChallenge>("/extras/daily-challenge"),
  completeDailyChallenge: () =>
    request<DailyChallenge>("/extras/daily-challenge/complete", { method: "POST" }),
  listBookmarks: () => request<Bookmark[]>("/extras/bookmarks"),
  addBookmark: (payload: {
    bank_question_id?: number;
    question_text: string;
    topic: string;
    category: string;
    note?: string;
  }) =>
    request<Bookmark>("/extras/bookmarks", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteBookmark: (id: number) =>
    request<{ deleted: boolean }>(`/extras/bookmarks/${id}`, { method: "DELETE" }),
  sessionReplay: (sessionId: number) =>
    request<SessionReplay>(`/extras/sessions/${sessionId}/replay`),
  listLanguages: () =>
    request<{ languages: string[]; preferred_language: string; note: string }>(
      "/extras/languages",
    ),
  setLanguage: (preferred_language: string) =>
    request<User>("/extras/language", {
      method: "PATCH",
      body: JSON.stringify({ preferred_language }),
    }),
  listReminders: () => request<Reminder[]>("/extras/reminders"),
  createReminder: (payload: {
    title: string;
    message: string;
    remind_at: string;
    channel: string;
  }) =>
    request<Reminder>("/extras/reminders", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  completeReminder: (id: number) =>
    request<Reminder>(`/extras/reminders/${id}/done`, { method: "PATCH" }),
  deleteReminder: (id: number) =>
    request<{ deleted: boolean }>(`/extras/reminders/${id}`, { method: "DELETE" }),
  sendReminderEmail: (id: number) =>
    request<{ sent: boolean }>(`/extras/reminders/${id}/send-email`, {
      method: "POST",
    }),
  adminStats: () => request<AdminStats>("/extras/admin/stats"),

  analytics: (days: number) => request<Analytics>(`/analytics?days=${days}`),

  downloadAnalyticsReport: async (days: number): Promise<void> => {
    const token = getToken();
    const response = await fetch(`${API_URL}/analytics/report.pdf?days=${days}`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!response.ok) throw new Error(`Report download failed (${response.status})`);
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "interview-analytics.pdf";
    link.click();
    URL.revokeObjectURL(url);
  },

  searchQuestionBank: (query: string, category?: string) =>
    request<BankQuestion[]>(
      `/question-bank/search?q=${encodeURIComponent(query)}` +
        (category ? `&category=${encodeURIComponent(category)}` : ""),
    ),

  listQuestionBank: (category?: string) =>
    request<BankQuestion[]>(
      "/question-bank?limit=50" +
        (category ? `&category=${encodeURIComponent(category)}` : ""),
    ),

  addBankQuestion: (payload: {
    category: string;
    topic: string;
    question_text: string;
    answer_outline: string;
    difficulty: string;
  }) =>
    request<BankQuestion>("/question-bank", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  generateGroundedQuestions: (payload: {
    role: string;
    skills: string[];
    category?: string;
    difficulty: string;
    count: number;
  }) =>
    request<GroundedGenerateResponse>("/question-bank/generate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  analyzeSpeech: (payload: {
    transcript: string;
    duration_seconds?: number;
    pause_count?: number;
    longest_pause_seconds?: number;
    session_id?: number;
    question_id?: number;
  }) =>
    request<SpeechAnalysis>("/speech/analyze", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  createCodingSession: (payload: {
    role: string;
    skills: string[];
    language: string;
    difficulty: string;
  }) =>
    request<CodingSessionDetail>("/coding/sessions", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listCodingSessions: () =>
    request<CodingSessionSummary[]>("/coding/sessions"),

  getCodingSession: (id: number) =>
    request<CodingSessionDetail>(`/coding/sessions/${id}`),

  revealCodingHint: (id: number) =>
    request<CodingHintResponse>(`/coding/sessions/${id}/hint`, {
      method: "POST",
    }),

  runCode: (id: number, code: string, language: string, customInput: string) =>
    request<CodingAttempt>(`/coding/sessions/${id}/run`, {
      method: "POST",
      body: JSON.stringify({ code, language, custom_input: customInput }),
    }),

  submitCode: (id: number, code: string, language: string) =>
    request<CodingAttempt>(`/coding/sessions/${id}/submit`, {
      method: "POST",
      body: JSON.stringify({ code, language }),
    }),

  listCodingAttempts: () => request<CodingAttempt[]>("/coding/attempts"),

  generateRoadmap: (durationDays: number) =>
    request<Roadmap>("/roadmap/generate", {
      method: "POST",
      body: JSON.stringify({ duration_days: durationDays }),
    }),

  currentRoadmap: (durationDays: number) =>
    request<Roadmap | null>(`/roadmap/current?duration_days=${durationDays}`),

  updateRoadmapTask: (taskId: number, completed: boolean) =>
    request<Roadmap>(`/roadmap/tasks/${taskId}`, {
      method: "PATCH",
      body: JSON.stringify({ completed }),
    }),

  me: () => request<User>("/auth/me"),

  analyzeResume: (payload: {
    resume_text?: string;
    use_saved_resume?: boolean;
    job_descriptions: { title: string; text: string }[];
  }) =>
    request<AtsAnalysis>("/ats/analyze", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listAtsAnalyses: () => request<AtsAnalysis[]>("/ats"),

  analyzeResumeUpload: async (
    file: File,
    jobDescriptions: { title: string; text: string }[],
  ): Promise<AtsAnalysis> => {
    const token = getToken();
    const formData = new FormData();
    formData.append("file", file);
    formData.append("job_descriptions", JSON.stringify(jobDescriptions));
    const response = await fetch(`${API_URL}/ats/analyze-upload`, {
      method: "POST",
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: formData,
    });
    if (!response.ok) {
      let message = `Analysis failed (${response.status})`;
      try {
        const body = await response.json();
        if (typeof body.detail === "string") message = body.detail;
      } catch { /* keep default */ }
      throw new Error(message);
    }
    return response.json() as Promise<AtsAnalysis>;
  },

  downloadAtsReport: async (id: number): Promise<void> => {
    const token = getToken();
    const response = await fetch(`${API_URL}/ats/${id}/report.pdf`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!response.ok) throw new Error(`Report download failed (${response.status})`);
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `ats-report-${id}.pdf`;
    link.click();
    URL.revokeObjectURL(url);
  },

  // Multipart upload — cannot use the JSON request() helper.
  uploadResume: async (file: File): Promise<ResumeUploadResponse> => {
    const token = getToken();
    const formData = new FormData();
    formData.append("file", file);
    const response = await fetch(`${API_URL}/resume/upload`, {
      method: "POST",
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: formData,
    });
    if (!response.ok) {
      let message = `Upload failed (${response.status})`;
      try {
        const body = await response.json();
        if (typeof body.detail === "string") message = body.detail;
      } catch {
        // keep default message
      }
      throw new Error(message);
    }
    return response.json() as Promise<ResumeUploadResponse>;
  },

  // Voice answers (TODO step 5): upload the recorded blob, get a transcript.
  // Multipart, so it cannot use the JSON request() helper. In mock mode the
  // backend returns 503 with a clear message; typing still works.
  transcribeAudio: async (audio: Blob): Promise<TranscribeResponse> => {
    const token = getToken();
    const extension = audio.type.includes("mp4")
      ? "m4a"
      : audio.type.includes("ogg")
        ? "ogg"
        : audio.type.includes("wav")
          ? "wav"
          : audio.type.includes("mpeg")
            ? "mp3"
            : "webm";
    const formData = new FormData();
    formData.append("file", audio, `answer.${extension}`);
    const response = await fetch(`${API_URL}/transcribe`, {
      method: "POST",
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: formData,
    });
    if (!response.ok) {
      let message = `Transcription failed (${response.status})`;
      try {
        const body = await response.json();
        if (typeof body.detail === "string") message = body.detail;
      } catch {
        // keep default message
      }
      throw new Error(message);
    }
    return response.json() as Promise<TranscribeResponse>;
  },
};


// --- ATS Resume Analyzer (ROADMAP Phase 3) ----------------------------------

export interface AtsAnalysis {
  id: number;
  resume_source: string;
  extracted: {
    skills: string[];
    education: string[];
    experience: string[];
    projects: string[];
    sections_present: string[];
    missing_sections: string[];
    weak_bullets: { bullet: string; weak_phrase: string; suggestion: string }[];
    vague_bullets: { bullet: string; reason: string }[];
    contact: { email: boolean; phone: boolean; links: string[] };
    word_count: number;
  };
  ats_score: number;
  jd_results: {
    title: string;
    score: number;
    matched_skills: string[];
    missing_skills: string[];
    keyword_coverage: number;
    missing_keywords: string[];
    similarity: number;
  }[];
  suggestions: string[];
  improved_bullets: { original: string; improved: string }[];
  source: string;
  created_at: string;
}


// --- Advanced Speech Analysis (ROADMAP Phase 4) -----------------------------

export interface SpeechMeta {
  durationSeconds: number;
  pauseCount: number;
  longestPauseSeconds: number;
}

export interface SpeechAnalysis {
  id: number;
  session_id: number | null;
  question_id: number | null;
  transcript: string;
  duration_seconds: number | null;
  metrics: {
    word_count: number;
    words_per_minute: number | null;
    pace: string | null;
    filler_total: number;
    filler_words: Record<string, number>;
    filler_rate_percent: number;
    pause_count: number | null;
    longest_pause_seconds: number | null;
    immediate_repeats: string[];
    repeated_phrases: { phrase: string; count: number }[];
    structure_markers: string[];
    clarity_score: number;
  };
  suggestions: string[];
  source: string;
  created_at: string;
}


// --- RAG Question Bank (ROADMAP Phase 6) ------------------------------------

export interface BankQuestion {
  id: number;
  category: string;
  topic: string;
  question_text: string;
  answer_outline: string;
  explanation: string;
  expected_keywords: string[];
  difficulty: string;
  skill_tags: string[];
  source: string;
  similarity: number | null;
}

export interface GroundedGenerateResponse {
  questions: {
    question_text: string;
    topic: string;
    category: string;
    expected_keywords: string[];
    ideal_answer_outline: string;
  }[];
  retrieved: BankQuestion[];
  source: string;
}


// --- Interview Analytics (ROADMAP Phase 9) ----------------------------------

export interface Analytics {
  window_days: number;
  total_sessions: number;
  completed_sessions: number;
  average_score: number | null;
  best_score: number | null;
  improvement_first_to_latest: number | null;
  latest_vs_previous: {
    latest: { session_id: number; role: string; overall_score: number; created_at: string };
    previous: { session_id: number; role: string; overall_score: number; created_at: string } | null;
    score_delta: number | null;
  } | null;
  score_series: { session_id: number; role: string; overall_score: number; date: string }[];
  skill_performance: { topic: string; average_score: number; answers: number }[];
  repeated_weak_topics: { topic: string; count: number }[];
  dimension_averages: Record<string, number | null>;
  coding: {
    sessions: number;
    completed_sessions: number;
    submissions: number;
    average_pass_rate_percent: number | null;
    by_topic: { topic: string; average_score: number; submissions: number }[];
    hints_used: number;
  };
  communication: {
    analyses: number;
    average_clarity: number | null;
    average_wpm: number | null;
    average_filler_rate_percent: number | null;
  };
}


// --- Additional Features (ROADMAP Phase 10) ---------------------------------

export interface Company {
  slug: string;
  name: string;
  focus: string[];
  coding_difficulty: string;
  tips: string[];
  questions?: BankQuestion[];
}

export interface DailyChallenge {
  date: string;
  key: string;
  kind: string;
  title: string;
  description: string;
  completed: boolean;
  total_completed: number;
}

export interface Bookmark {
  id: number;
  bank_question_id: number | null;
  question_text: string;
  topic: string;
  category: string;
  note: string;
  created_at: string;
}

export interface Reminder {
  id: number;
  title: string;
  message: string;
  remind_at: string;
  channel: string;
  status: string;
  due: boolean;
  created_at: string;
}

export interface SessionReplay {
  session_id: number;
  role: string;
  topics: string[];
  difficulty: string;
  language: string;
  status: string;
  overall_score: number | null;
  transcript: {
    order_index: number;
    topic: string;
    question_text: string;
    is_follow_up: boolean;
    answer_text: string | null;
    average_score: number | null;
    strengths: string[];
    gaps: string[];
    speech: { metrics: Record<string, unknown>; suggestions: string[] } | null;
  }[];
}

export interface AdminStats {
  users: number;
  interview_sessions: number;
  coding_sessions: number;
  coding_attempts: number;
  bank_questions: number;
  speech_analyses: number;
  ats_analyses: number;
  bookmarks: number;
  reminders: number;
  recent_users: { id: number; name: string; email: string; is_admin: boolean }[];
}
