export type Level = "beginner" | "intermediate" | "advanced";
export type CourseCard = {
  id: number; slug: string; title: string; summary: string; category: string; level: Level; is_published: boolean;
  n_lessons: number; n_completed: number; progress_percent: number; enrolled: boolean; has_certificate: boolean; est_minutes: number;
};
export type Certificate = { code: string; course_title: string; course_slug: string; score_percent: number; issued_at: string; holder: string; statement: string };
export type Recommended = { slug: string; title: string; course_title: string; reason: string } | null;
export type Dashboard = {
  is_admin: boolean; recommended: Recommended; goal: { daily_goal_lessons: number; completed_today: number };
  totals: { courses: number; enrolled: number; completed_courses: number; lessons_completed: number; avg_quiz_score: number | null; quizzes_taken: number };
  in_progress: CourseCard[]; completed: CourseCard[]; paths: Record<Level, CourseCard[]>; certificates: Certificate[]; disclaimer: string;
};
export type LessonRow = { id: number; slug: string; title: string; est_minutes: number; completed: boolean; saved: boolean; is_published: boolean; has_quiz: boolean; best_quiz_score: number | null };
export type CourseDetail = CourseCard & {
  references: { title: string; url: string; note?: string }[]; disclaimer: string; certificate_code: string | null; next_lesson_slug: string | null;
  modules: { id: number; title: string; lessons: LessonRow[] }[];
};
export type LessonContent = { what: string; why: string; how: string; simple: string; simple_hi?: string; technical?: string; example: string; mistakes: string[]; risks: string[]; exercise: string; extra?: { title: string; text: string }[]; disclaimer?: string };
export type Resource = { id: number; kind: "reference" | "link" | "video" | "image"; title: string; url: string | null; has_image: boolean };
export type Lesson = {
  id: number; slug: string; title: string; est_minutes: number; visual: string | null; content: LessonContent; completed: boolean; saved: boolean; is_published: boolean;
  course: { slug: string; title: string; category: string; level: Level }; module_title: string; prev_slug: string | null; next_slug: string | null; resources: Resource[]; disclaimer: string;
  quiz: { id: number; title: string; pass_percent: number; best_score: number | null; questions: { id: number; text: string; options: string[] }[] } | null;
};
export type QuizResult = {
  score_percent: number; correct: number; total: number; passed: boolean; pass_percent: number; certificate_code: string | null;
  results: { question_id: number; your_answer: number | null; correct: boolean; correct_index: number; explanation: string }[];
};
export type HistoryEvent = { type: "lesson_completed" | "quiz_attempt" | "certificate"; title: string; slug: string; at: string; score_percent?: number; code?: string };
export type SavedRow = { slug: string; title: string; course_title: string; course_slug: string; saved_at: string; completed: boolean };

export const CATEGORY_LABEL: Record<string, string> = {
  stock_market: "Stock market", trading_styles: "Trading styles", investing: "Investing", technical_analysis: "Technical analysis",
  derivatives: "Futures & options", forex: "Forex", crypto: "Crypto", quant_finance: "Quant finance",
};
export const LEVEL_LABEL: Record<Level, string> = { beginner: "Beginner", intermediate: "Intermediate", advanced: "Advanced" };
export const ACADEMY_DISCLAIMER = "Educational content only. Not investment advice. Simulated and historical examples do not guarantee future results.";
