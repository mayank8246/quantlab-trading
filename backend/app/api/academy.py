from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import current_user
from app.models.user import User
from app.schemas.academy import AttemptIn, CompleteIn, CourseIn, CoursePatch, GoalIn, LessonIn, LessonPatch, ModuleIn, QuizIn, ResourceIn
from app.services import academy_service as svc

router = APIRouter(prefix="/academy", tags=["academy"])


@router.get("/dashboard")
def dashboard(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.dashboard(db, user)


@router.put("/goal")
def set_goal(body: GoalIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.set_goal(db, user, body.daily_goal_lessons)


@router.get("/history")
def history(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.history(db, user)


@router.get("/courses")
def courses(category: str | None = None, level: str | None = None, q: str = "", user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.catalogue(db, user, category, level, q)


@router.get("/courses/{slug}")
def course(slug: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.course_detail(db, user, slug)


@router.post("/courses/{slug}/enroll")
def enroll(slug: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.enroll(db, user, slug)


@router.get("/lessons/{slug}")
def lesson(slug: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.lesson_detail(db, user, slug)


@router.put("/lessons/{slug}/complete")
def complete(slug: str, body: CompleteIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.set_complete(db, user, slug, body.completed)


@router.put("/lessons/{slug}/save")
def save(slug: str, body: CompleteIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.toggle_saved(db, user, slug, body.completed)


@router.post("/lessons/{slug}/quiz")
def quiz(slug: str, body: AttemptIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.submit_quiz(db, user, slug, body.answers)


@router.get("/saved")
def saved(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.saved_lessons(db, user)


@router.get("/certificates")
def certificates(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.certificates(db, user)


@router.get("/certificates/{code}")
def certificate(code: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.certificate(db, user, code)


@router.get("/resources/{resource_id}/file")
def resource_file(resource_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    data, ctype = svc.resource_file(db, user, resource_id)
    return Response(data, media_type=ctype, headers={"X-Content-Type-Options": "nosniff", "Content-Security-Policy": "default-src 'none'"})


# ------------------------------------------------------------------ admin (email in QL_ADMIN_EMAILS)
@router.get("/admin/courses")
def admin_courses(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.admin_courses(db, user)


@router.post("/admin/courses", status_code=201)
def admin_create_course(body: CourseIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.create_course(db, user, body)


@router.patch("/admin/courses/{course_id}")
def admin_update_course(course_id: int, body: CoursePatch, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.update_course(db, user, course_id, body)


@router.delete("/admin/courses/{course_id}", status_code=204)
def admin_delete_course(course_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    svc.delete_course(db, user, course_id)


@router.post("/admin/courses/{course_id}/modules", status_code=201)
def admin_create_module(course_id: int, body: ModuleIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.create_module(db, user, course_id, body)


@router.put("/admin/modules/{module_id}")
def admin_update_module(module_id: int, body: ModuleIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.update_module(db, user, module_id, body)


@router.delete("/admin/modules/{module_id}", status_code=204)
def admin_delete_module(module_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    svc.delete_module(db, user, module_id)


@router.post("/admin/modules/{module_id}/lessons", status_code=201)
def admin_create_lesson(module_id: int, body: LessonIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.create_lesson(db, user, module_id, body)


@router.get("/admin/lessons/{lesson_id}")
def admin_get_lesson(lesson_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.admin_lesson(db, user, lesson_id)


@router.patch("/admin/lessons/{lesson_id}")
def admin_update_lesson(lesson_id: int, body: LessonPatch, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.update_lesson(db, user, lesson_id, body)


@router.delete("/admin/lessons/{lesson_id}", status_code=204)
def admin_delete_lesson(lesson_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    svc.delete_lesson(db, user, lesson_id)


@router.put("/admin/lessons/{lesson_id}/quiz")
def admin_put_quiz(lesson_id: int, body: QuizIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.put_quiz(db, user, lesson_id, body)


@router.post("/admin/lessons/{lesson_id}/resources", status_code=201)
def admin_add_resource(lesson_id: int, body: ResourceIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.add_resource(db, user, lesson_id, body)


@router.post("/admin/lessons/{lesson_id}/images", status_code=201)
async def admin_add_image(lesson_id: int, title: str = Form(default="Image", max_length=200), file: UploadFile = File(...),
                          user: User = Depends(current_user), db: Session = Depends(get_db)):
    svc.require_admin(user)
    data = await file.read(svc.MAX_IMAGE + 1)
    return svc.add_image(db, user, lesson_id, title, data)


@router.delete("/admin/resources/{resource_id}", status_code=204)
def admin_delete_resource(resource_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    svc.delete_resource(db, user, resource_id)
