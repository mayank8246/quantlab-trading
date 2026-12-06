"""QUANTLAB Academy: catalogue, progress, quizzes (graded server-side), certificates and admin content management."""

from __future__ import annotations

import secrets
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.academy_content import ALL_COURSES
from app.config import get_settings
from app.models.academy import (
    Course, CourseModule, LearningCertificate, Lesson, LessonProgress, LessonResource, Quiz, QuizAttempt, QuizQuestion, SavedLesson, UserEnrollment,
)
from app.models.user import User, utcnow
from app.utils.errors import AppError, Conflict, NotFound, Unprocessable

PASS_DEFAULT = 70
DISCLAIMER = "Educational content only. Not investment advice. Simulated and historical examples do not guarantee future results."
IMAGE_MAGIC = {b"\x89PNG\r\n\x1a\n": "image/png", b"\xff\xd8\xff": "image/jpeg", b"GIF8": "image/gif"}
MAX_IMAGE = 1_000_000


def is_admin(user: User) -> bool:
    return user.email.lower() in get_settings().admin_email_set


def require_admin(user: User) -> None:
    if not is_admin(user):
        raise AppError(403, "forbidden", "Administrator access required")


# --------------------------------------------------------------------------------------------- seeding
def seed(db: Session) -> int:
    """Insert bundled courses that are not present yet (matched by slug). Never overwrites admin edits."""
    existing = set(db.scalars(select(Course.slug)))
    added = 0
    for pos, c in enumerate(ALL_COURSES):
        if c.slug in existing:
            continue
        course = Course(slug=c.slug, title=c.title, summary=c.summary, category=c.category, level=c.level, position=pos, is_published=True, references=c.references)
        for mi, (mtitle, lessons) in enumerate(c.modules):
            mod = CourseModule(title=mtitle, position=mi)
            for li, ls in enumerate(lessons):
                lesson = Lesson(slug=ls["slug"], title=ls["title"], position=li, est_minutes=ls["minutes"], visual=ls["visual"], content=ls["content"], is_published=True)
                if ls["quiz"]:
                    lesson.quiz = Quiz(title="Quick check", pass_percent=PASS_DEFAULT, questions=[
                        QuizQuestion(position=qi, text=q["text"], options=q["options"], correct_index=q["correct"], explanation=q["explanation"]) for qi, q in enumerate(ls["quiz"])
                    ])
                mod.lessons.append(lesson)
            course.modules.append(mod)
        db.add(course)
        added += 1
    db.commit()
    return added


# --------------------------------------------------------------------------------------------- helpers
def _published_lessons(course: Course) -> list[Lesson]:
    return [ls for m in course.modules for ls in m.lessons if ls.is_published]


def _done_ids(db: Session, user: User) -> set[int]:
    return set(db.scalars(select(LessonProgress.lesson_id).where(LessonProgress.user_id == user.id, LessonProgress.completed.is_(True))))


def _best_scores(db: Session, user: User) -> dict[int, float]:
    """quiz_id → best score percent."""
    rows = db.execute(select(QuizAttempt.quiz_id, func.max(QuizAttempt.score_percent)).where(QuizAttempt.user_id == user.id).group_by(QuizAttempt.quiz_id)).all()
    return {q: float(s) for q, s in rows}


def _course_progress(course: Course, done: set[int]) -> tuple[int, int, float]:
    ls = _published_lessons(course)
    d = sum(1 for x in ls if x.id in done)
    return d, len(ls), (100.0 * d / len(ls) if ls else 0.0)


def _visible_course(db: Session, slug: str, user: User) -> Course:
    c = db.scalar(select(Course).where(Course.slug == slug).options(selectinload(Course.modules).selectinload(CourseModule.lessons).selectinload(Lesson.quiz)))
    if c is None or (not c.is_published and not is_admin(user)):
        raise NotFound("Course")
    return c


def _visible_lesson(db: Session, slug: str, user: User) -> Lesson:
    ls = db.scalar(select(Lesson).where(Lesson.slug == slug))
    if ls is None:
        raise NotFound("Lesson")
    if not (ls.is_published and ls.module.course.is_published) and not is_admin(user):
        raise NotFound("Lesson")
    return ls


def _course_out(c: Course, done: set[int], enrolled: set[int], certs: set[int]) -> dict:
    d, t, pct = _course_progress(c, done)
    return {"id": c.id, "slug": c.slug, "title": c.title, "summary": c.summary, "category": c.category, "level": c.level, "is_published": c.is_published,
            "n_lessons": t, "n_completed": d, "progress_percent": round(pct, 1), "enrolled": c.id in enrolled, "has_certificate": c.id in certs,
            "est_minutes": sum(x.est_minutes for x in _published_lessons(c))}


# --------------------------------------------------------------------------------------------- catalogue
def catalogue(db: Session, user: User, category: str | None = None, level: str | None = None, q: str = "") -> list[dict]:
    stmt = select(Course).options(selectinload(Course.modules).selectinload(CourseModule.lessons)).order_by(Course.position, Course.id)
    if not is_admin(user):
        stmt = stmt.where(Course.is_published.is_(True))
    if category:
        stmt = stmt.where(Course.category == category)
    if level:
        stmt = stmt.where(Course.level == level)
    done = _done_ids(db, user)
    enrolled = set(db.scalars(select(UserEnrollment.course_id).where(UserEnrollment.user_id == user.id)))
    certs = set(db.scalars(select(LearningCertificate.course_id).where(LearningCertificate.user_id == user.id)))
    out = [_course_out(c, done, enrolled, certs) for c in db.scalars(stmt)]
    if q.strip():
        ql = q.strip().lower()
        out = [c for c in out if ql in c["title"].lower() or ql in c["summary"].lower()]
    return out


def course_detail(db: Session, user: User, slug: str) -> dict:
    c = _visible_course(db, slug, user)
    done = _done_ids(db, user)
    best = _best_scores(db, user)
    saved = set(db.scalars(select(SavedLesson.lesson_id).where(SavedLesson.user_id == user.id)))
    enrolled = set(db.scalars(select(UserEnrollment.course_id).where(UserEnrollment.user_id == user.id)))
    cert = db.scalar(select(LearningCertificate).where(LearningCertificate.user_id == user.id, LearningCertificate.course_id == c.id))
    out = _course_out(c, done, enrolled, {c.id} if cert else set())
    admin = is_admin(user)
    out["references"] = c.references
    out["disclaimer"] = DISCLAIMER
    out["certificate_code"] = cert.code if cert else None
    out["modules"] = [{
        "id": m.id, "title": m.title,
        "lessons": [{"id": ls.id, "slug": ls.slug, "title": ls.title, "est_minutes": ls.est_minutes, "completed": ls.id in done, "saved": ls.id in saved,
                     "is_published": ls.is_published, "has_quiz": ls.quiz is not None, "best_quiz_score": best.get(ls.quiz.id) if ls.quiz else None}
                    for ls in m.lessons if ls.is_published or admin],
    } for m in c.modules]
    out["next_lesson_slug"] = next((ls.slug for ls in _published_lessons(c) if ls.id not in done), None)
    return out


def enroll(db: Session, user: User, slug: str) -> dict:
    c = _visible_course(db, slug, user)
    if not c.is_published:
        raise NotFound("Course")
    _ensure_enrolled(db, user, c.id)
    db.commit()
    return course_detail(db, user, slug)


def _ensure_enrolled(db: Session, user: User, course_id: int) -> None:
    if db.scalar(select(UserEnrollment).where(UserEnrollment.user_id == user.id, UserEnrollment.course_id == course_id)) is None:
        db.add(UserEnrollment(user_id=user.id, course_id=course_id))
        db.flush()


# --------------------------------------------------------------------------------------------- lessons
def _neighbours(course: Course, lesson: Lesson) -> tuple[str | None, str | None]:
    seq = [x.slug for x in _published_lessons(course)]
    if lesson.slug not in seq:
        return None, None
    i = seq.index(lesson.slug)
    return (seq[i - 1] if i > 0 else None), (seq[i + 1] if i + 1 < len(seq) else None)


def lesson_detail(db: Session, user: User, slug: str) -> dict:
    ls = _visible_lesson(db, slug, user)
    course = ls.module.course
    prog = db.scalar(select(LessonProgress).where(LessonProgress.user_id == user.id, LessonProgress.lesson_id == ls.id))
    if prog is None:
        prog = LessonProgress(user_id=user.id, lesson_id=ls.id, completed=False)
        db.add(prog)
    prog.last_viewed_at = utcnow()
    db.commit()
    saved = db.get(SavedLesson, (user.id, ls.id)) is not None
    best = _best_scores(db, user)
    prev_slug, next_slug = _neighbours(course, ls)
    quiz = None
    if ls.quiz:
        quiz = {"id": ls.quiz.id, "title": ls.quiz.title, "pass_percent": ls.quiz.pass_percent, "best_score": best.get(ls.quiz.id),
                "questions": [{"id": q.id, "text": q.text, "options": q.options} for q in ls.quiz.questions]}  # correct answers are NEVER sent before grading
    return {
        "id": ls.id, "slug": ls.slug, "title": ls.title, "est_minutes": ls.est_minutes, "visual": ls.visual, "content": ls.content, "completed": prog.completed,
        "saved": saved, "is_published": ls.is_published, "course": {"slug": course.slug, "title": course.title, "category": course.category, "level": course.level},
        "module_title": ls.module.title, "prev_slug": prev_slug, "next_slug": next_slug, "quiz": quiz,
        "resources": [{"id": r.id, "kind": r.kind, "title": r.title, "url": r.url, "has_image": r.image_data is not None} for r in ls.resources],
        "disclaimer": DISCLAIMER,
    }


def set_complete(db: Session, user: User, slug: str, completed: bool) -> dict:
    ls = _visible_lesson(db, slug, user)
    _ensure_enrolled(db, user, ls.module.course_id)
    prog = db.scalar(select(LessonProgress).where(LessonProgress.user_id == user.id, LessonProgress.lesson_id == ls.id))
    if prog is None:
        prog = LessonProgress(user_id=user.id, lesson_id=ls.id)
        db.add(prog)
    prog.completed = completed
    prog.completed_at = utcnow() if completed else None
    prog.last_viewed_at = utcnow()
    db.flush()
    cert = _maybe_certify(db, user, ls.module.course)
    db.commit()
    return {"completed": completed, "certificate_code": cert.code if cert else None}


def toggle_saved(db: Session, user: User, slug: str, saved: bool) -> dict:
    ls = _visible_lesson(db, slug, user)
    row = db.get(SavedLesson, (user.id, ls.id))
    if saved and row is None:
        db.add(SavedLesson(user_id=user.id, lesson_id=ls.id))
    elif not saved and row is not None:
        db.delete(row)
    db.commit()
    return {"saved": saved}


def saved_lessons(db: Session, user: User) -> list[dict]:
    rows = db.execute(select(SavedLesson, Lesson).join(Lesson, Lesson.id == SavedLesson.lesson_id).where(SavedLesson.user_id == user.id).order_by(SavedLesson.saved_at.desc())).all()
    done = _done_ids(db, user)
    return [{"slug": ls.slug, "title": ls.title, "course_title": ls.module.course.title, "course_slug": ls.module.course.slug, "saved_at": s.saved_at,
             "completed": ls.id in done} for s, ls in rows if ls.is_published and ls.module.course.is_published]


# --------------------------------------------------------------------------------------------- quizzes
def submit_quiz(db: Session, user: User, slug: str, answers: list[int | None]) -> dict:
    ls = _visible_lesson(db, slug, user)
    quiz = ls.quiz
    if quiz is None:
        raise NotFound("Quiz")
    qs = quiz.questions
    if len(answers) != len(qs):
        raise Unprocessable(f"Expected {len(qs)} answers, got {len(answers)}.")
    results, correct = [], 0
    for q, a in zip(qs, answers):
        if a is not None and not (0 <= a < len(q.options)):
            raise Unprocessable("Answer index out of range.")
        ok = a == q.correct_index
        correct += ok
        results.append({"question_id": q.id, "your_answer": a, "correct": ok, "correct_index": q.correct_index, "explanation": q.explanation})
    score = 100.0 * correct / len(qs)
    db.add(QuizAttempt(user_id=user.id, quiz_id=quiz.id, score_percent=score, correct=correct, total=len(qs), answers=list(answers)))
    db.flush()
    cert = _maybe_certify(db, user, ls.module.course)
    db.commit()
    return {"score_percent": round(score, 1), "correct": correct, "total": len(qs), "passed": score >= quiz.pass_percent, "pass_percent": quiz.pass_percent,
            "results": results, "certificate_code": cert.code if cert else None}


# --------------------------------------------------------------------------------------------- certificates
def _maybe_certify(db: Session, user: User, course: Course) -> LearningCertificate | None:
    """Certificate rule: every published lesson completed, every quiz attempted, average best score >= pass mark (70)."""
    existing = db.scalar(select(LearningCertificate).where(LearningCertificate.user_id == user.id, LearningCertificate.course_id == course.id))
    if existing:
        return existing
    lessons = _published_lessons(course)
    if not lessons:
        return None
    done = _done_ids(db, user)
    if any(ls.id not in done for ls in lessons):
        return None
    best = _best_scores(db, user)
    quizzes = [ls.quiz for ls in lessons if ls.quiz]
    if any(q.id not in best for q in quizzes):
        return None
    avg = sum(best[q.id] for q in quizzes) / len(quizzes) if quizzes else 100.0
    if avg < PASS_DEFAULT:
        return None
    cert = LearningCertificate(user_id=user.id, course_id=course.id, code="QL-" + secrets.token_hex(5).upper(), score_percent=round(avg, 1))
    db.add(cert)
    enr = db.scalar(select(UserEnrollment).where(UserEnrollment.user_id == user.id, UserEnrollment.course_id == course.id))
    if enr and enr.completed_at is None:
        enr.completed_at = utcnow()
    db.flush()
    return cert


def certificates(db: Session, user: User) -> list[dict]:
    rows = db.execute(select(LearningCertificate, Course).join(Course, Course.id == LearningCertificate.course_id).where(LearningCertificate.user_id == user.id)
                      .order_by(LearningCertificate.issued_at.desc())).all()
    return [{"code": c.code, "course_title": co.title, "course_slug": co.slug, "score_percent": c.score_percent, "issued_at": c.issued_at, "holder": user.display_name or user.email,
             "statement": "Internal QUANTLAB educational certificate. Not an accredited qualification or professional credential."} for c, co in rows]


def certificate(db: Session, user: User, code: str) -> dict:
    for c in certificates(db, user):
        if c["code"] == code:
            return c
    raise NotFound("Certificate")


# --------------------------------------------------------------------------------------------- dashboard / progress
def goal(user: User) -> int:
    v = (user.settings.data_preferences or {}).get("daily_goal_lessons", 1) if user.settings else 1
    return int(v) if isinstance(v, int) and 1 <= v <= 20 else 1


def set_goal(db: Session, user: User, n: int) -> dict:
    prefs = dict(user.settings.data_preferences or {})
    prefs["daily_goal_lessons"] = n
    user.settings.data_preferences = prefs
    db.commit()
    return {"daily_goal_lessons": n}


def recommended(db: Session, user: User) -> dict | None:
    done = _done_ids(db, user)
    enrolled_ids = set(db.scalars(select(UserEnrollment.course_id).where(UserEnrollment.user_id == user.id)))
    # 1) resume: the most recently viewed, not yet completed lesson of an enrolled and published course
    for ls, _p in db.execute(select(Lesson, LessonProgress).join(LessonProgress, LessonProgress.lesson_id == Lesson.id)
                             .where(LessonProgress.user_id == user.id, LessonProgress.completed.is_(False)).order_by(LessonProgress.last_viewed_at.desc())):
        c = ls.module.course
        if c.id in enrolled_ids and c.is_published and ls.is_published:
            return {"slug": ls.slug, "title": ls.title, "course_title": c.title, "reason": "Resume where you left off"}
    # 2) the next unfinished lesson of an enrolled course
    for e in db.scalars(select(UserEnrollment).where(UserEnrollment.user_id == user.id).order_by(UserEnrollment.enrolled_at.desc())):
        c = db.get(Course, e.course_id)
        if c and c.is_published:
            nxt = next((x for x in _published_lessons(c) if x.id not in done), None)
            if nxt:
                return {"slug": nxt.slug, "title": nxt.title, "course_title": c.title, "reason": "Next lesson in a course you started"}
    # 3) the first lesson of the first beginner course
    for c in db.scalars(select(Course).where(Course.is_published.is_(True), Course.level == "beginner").order_by(Course.position)):
        nxt = next((x for x in _published_lessons(c) if x.id not in done), None)
        if nxt:
            return {"slug": nxt.slug, "title": nxt.title, "course_title": c.title, "reason": "Recommended starting point for beginners"}
    return None


def dashboard(db: Session, user: User) -> dict:
    courses = catalogue(db, user)
    in_progress = [c for c in courses if c["enrolled"] and c["n_completed"] < c["n_lessons"]]
    completed = [c for c in courses if c["n_lessons"] and c["n_completed"] == c["n_lessons"]]
    today = datetime.now(timezone.utc).date()
    done_rows = db.execute(select(LessonProgress.completed_at).where(LessonProgress.user_id == user.id, LessonProgress.completed.is_(True))).all()
    today_n = sum(1 for (t,) in done_rows if t and t.date() == today)
    best = list(_best_scores(db, user).values())
    paths = {lv: [c for c in courses if c["level"] == lv] for lv in ("beginner", "intermediate", "advanced")}
    return {
        "is_admin": is_admin(user), "recommended": recommended(db, user),
        "goal": {"daily_goal_lessons": goal(user), "completed_today": today_n},
        "totals": {"courses": len(courses), "enrolled": sum(1 for c in courses if c["enrolled"]), "completed_courses": len(completed),
                   "lessons_completed": len(done_rows), "avg_quiz_score": round(sum(best) / len(best), 1) if best else None, "quizzes_taken": len(best)},
        "in_progress": in_progress, "completed": completed, "paths": paths, "certificates": certificates(db, user), "disclaimer": DISCLAIMER,
    }


def history(db: Session, user: User, limit: int = 40) -> list[dict]:
    ev: list[dict] = []
    for p, ls in db.execute(select(LessonProgress, Lesson).join(Lesson, Lesson.id == LessonProgress.lesson_id).where(LessonProgress.user_id == user.id, LessonProgress.completed.is_(True))):
        if p.completed_at:
            ev.append({"type": "lesson_completed", "title": ls.title, "slug": ls.slug, "at": p.completed_at})
    for a, q, ls in db.execute(select(QuizAttempt, Quiz, Lesson).join(Quiz, Quiz.id == QuizAttempt.quiz_id).join(Lesson, Lesson.id == Quiz.lesson_id).where(QuizAttempt.user_id == user.id)):
        ev.append({"type": "quiz_attempt", "title": ls.title, "slug": ls.slug, "at": a.created_at, "score_percent": a.score_percent})
    for c, co in db.execute(select(LearningCertificate, Course).join(Course, Course.id == LearningCertificate.course_id).where(LearningCertificate.user_id == user.id)):
        ev.append({"type": "certificate", "title": co.title, "slug": co.slug, "at": c.issued_at, "code": c.code})
    ev.sort(key=lambda e: e["at"], reverse=True)
    return ev[:limit]


# --------------------------------------------------------------------------------------------- admin
def admin_courses(db: Session, user: User) -> list[dict]:
    require_admin(user)
    out = []
    for c in db.scalars(select(Course).order_by(Course.position, Course.id).options(selectinload(Course.modules).selectinload(CourseModule.lessons))):
        out.append({"id": c.id, "slug": c.slug, "title": c.title, "category": c.category, "level": c.level, "is_published": c.is_published, "summary": c.summary, "references": c.references,
                    "modules": [{"id": m.id, "title": m.title, "position": m.position, "lessons": [
                        {"id": ls.id, "slug": ls.slug, "title": ls.title, "is_published": ls.is_published, "has_quiz": ls.quiz is not None} for ls in m.lessons]} for m in c.modules]})
    return out


def admin_lesson(db: Session, user: User, lesson_id: int) -> dict:
    require_admin(user)
    ls = db.get(Lesson, lesson_id)
    if ls is None:
        raise NotFound("Lesson")
    q = ls.quiz
    return {"id": ls.id, "slug": ls.slug, "title": ls.title, "visual": ls.visual, "est_minutes": ls.est_minutes, "position": ls.position, "is_published": ls.is_published, "content": ls.content,
            "quiz": {"title": q.title, "pass_percent": q.pass_percent, "questions": [{"text": x.text, "options": x.options, "correct_index": x.correct_index, "explanation": x.explanation} for x in q.questions]} if q else None,
            "resources": [{"id": r.id, "kind": r.kind, "title": r.title, "url": r.url, "has_image": r.image_data is not None} for r in ls.resources]}


def create_course(db: Session, user: User, body) -> dict:
    require_admin(user)
    if db.scalar(select(Course.id).where(Course.slug == body.slug)):
        raise Conflict("A course with this slug already exists")
    c = Course(slug=body.slug, title=body.title, summary=body.summary, category=body.category, level=body.level, position=body.position,
               is_published=body.is_published, references=[r.model_dump() for r in body.references])
    db.add(c)
    db.commit()
    return {"id": c.id, "slug": c.slug}


def update_course(db: Session, user: User, course_id: int, body) -> dict:
    require_admin(user)
    c = db.get(Course, course_id)
    if c is None:
        raise NotFound("Course")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(c, k, v)
    db.commit()
    return {"id": c.id, "is_published": c.is_published}


def delete_course(db: Session, user: User, course_id: int) -> None:
    require_admin(user)
    c = db.get(Course, course_id)
    if c is None:
        raise NotFound("Course")
    db.delete(c)
    db.commit()


def create_module(db: Session, user: User, course_id: int, body) -> dict:
    require_admin(user)
    if db.get(Course, course_id) is None:
        raise NotFound("Course")
    m = CourseModule(course_id=course_id, title=body.title, position=body.position)
    db.add(m)
    db.commit()
    return {"id": m.id}


def update_module(db: Session, user: User, module_id: int, body) -> dict:
    require_admin(user)
    m = db.get(CourseModule, module_id)
    if m is None:
        raise NotFound("Module")
    m.title, m.position = body.title, body.position
    db.commit()
    return {"id": m.id}


def delete_module(db: Session, user: User, module_id: int) -> None:
    require_admin(user)
    m = db.get(CourseModule, module_id)
    if m is None:
        raise NotFound("Module")
    db.delete(m)
    db.commit()


def create_lesson(db: Session, user: User, module_id: int, body) -> dict:
    require_admin(user)
    if db.get(CourseModule, module_id) is None:
        raise NotFound("Module")
    if db.scalar(select(Lesson.id).where(Lesson.slug == body.slug)):
        raise Conflict("A lesson with this slug already exists")
    ls = Lesson(module_id=module_id, slug=body.slug, title=body.title, visual=body.visual, est_minutes=body.est_minutes, position=body.position,
                is_published=body.is_published, content=body.content.model_dump())
    db.add(ls)
    db.commit()
    return {"id": ls.id, "slug": ls.slug}


def update_lesson(db: Session, user: User, lesson_id: int, body) -> dict:
    require_admin(user)
    ls = db.get(Lesson, lesson_id)
    if ls is None:
        raise NotFound("Lesson")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(ls, k, v)
    db.commit()
    return {"id": ls.id, "is_published": ls.is_published}


def delete_lesson(db: Session, user: User, lesson_id: int) -> None:
    require_admin(user)
    ls = db.get(Lesson, lesson_id)
    if ls is None:
        raise NotFound("Lesson")
    db.delete(ls)
    db.commit()


def put_quiz(db: Session, user: User, lesson_id: int, body) -> dict:
    require_admin(user)
    ls = db.get(Lesson, lesson_id)
    if ls is None:
        raise NotFound("Lesson")
    for q in body.questions:
        if q.correct_index >= len(q.options):
            raise Unprocessable("correct_index must point to one of the options")
    if ls.quiz:
        db.delete(ls.quiz)
        db.flush()
    ls.quiz = Quiz(title=body.title, pass_percent=body.pass_percent, questions=[
        QuizQuestion(position=i, text=q.text, options=q.options, correct_index=q.correct_index, explanation=q.explanation) for i, q in enumerate(body.questions)])
    db.commit()
    return {"questions": len(body.questions)}


def add_resource(db: Session, user: User, lesson_id: int, body) -> dict:
    require_admin(user)
    if db.get(Lesson, lesson_id) is None:
        raise NotFound("Lesson")
    r = LessonResource(lesson_id=lesson_id, kind=body.kind, title=body.title, url=body.url)
    db.add(r)
    db.commit()
    return {"id": r.id}


def add_image(db: Session, user: User, lesson_id: int, title: str, data: bytes) -> dict:
    require_admin(user)
    if db.get(Lesson, lesson_id) is None:
        raise NotFound("Lesson")
    if not data or len(data) > MAX_IMAGE:
        raise Unprocessable("Image must be non-empty and at most 1 MB.")
    ctype = next((t for magic, t in IMAGE_MAGIC.items() if data.startswith(magic)), None)
    if ctype is None and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        ctype = "image/webp"
    if ctype is None:
        raise Unprocessable("Only PNG, JPEG, GIF or WebP images are accepted (checked by file signature; SVG is not allowed).")
    r = LessonResource(lesson_id=lesson_id, kind="image", title=title[:200] or "Image", image_data=data, content_type=ctype)
    db.add(r)
    db.commit()
    return {"id": r.id}


def delete_resource(db: Session, user: User, resource_id: int) -> None:
    require_admin(user)
    r = db.get(LessonResource, resource_id)
    if r is None:
        raise NotFound("Resource")
    db.delete(r)
    db.commit()


def resource_file(db: Session, user: User, resource_id: int) -> tuple[bytes, str]:
    r = db.get(LessonResource, resource_id)
    if r is None or r.image_data is None:
        raise NotFound("Resource")
    ls = r.lesson
    if not (ls.is_published and ls.module.course.is_published) and not is_admin(user):
        raise NotFound("Resource")
    return r.image_data, r.content_type or "application/octet-stream"
