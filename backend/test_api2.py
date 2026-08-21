"""使用正确的 API 路径进行端点测试。"""
import httpx

base = "http://localhost:8001"


def login(email, password):
    r = httpx.post(f"{base}/api/v1/auth/login", json={"email": email, "password": password}, timeout=15)
    return r.json()["access_token"]


def fmt(r):
    if r.status_code != 200:
        return ""
    try:
        data = r.json()
        if isinstance(data, list):
            return f"({len(data)} items)"
        elif isinstance(data, dict):
            if "items" in data:
                return f"({len(data['items'])} items)"
            else:
                return f"({len(data)} keys)"
    except Exception:
        return "(non-JSON)"
    return ""


admin_token = login("admin@example.edu.cn", "admin123")
student_token = login("student1@example.edu.cn", "student123456")
ta_token = login("ta@example.edu.cn", "ta123456")

CID = "deep_learning_001"
tests = [
    ("Admin", {"Authorization": f"Bearer {admin_token}"}, [
        f"/api/v1/courses",
        f"/api/v1/courses/{CID}",
        f"/api/v1/courses/{CID}/concepts",
        f"/api/v1/courses/{CID}/path",
        f"/api/v1/courses/{CID}/documents",
        f"/api/v1/courses/{CID}/mastery",
        f"/api/v1/courses/{CID}/profile",
        f"/api/v1/courses/{CID}/ai-context",
        f"/api/v1/announcements",
        f"/api/v1/admin/announcements",
        f"/api/v1/admin/announcements/stats",
        f"/api/v1/admin/resources/review",
        f"/api/v1/admin/resources/review/stats",
        f"/api/v1/admin/operations/dashboard",
        f"/api/v1/admin/operations/trends",
        f"/api/v1/admin/operations/rag-report",
        f"/api/v1/admin/settings/login-background",
        f"/api/v1/admin/courses/with-knowledge",
        f"/api/v1/admin/courses/{CID}/builder",
        f"/api/v1/admin/courses/{CID}/readiness",
        f"/api/v1/learning-schedules",
        f"/api/v1/continuous-learning/evolution-log",
        f"/api/v1/continuous-learning/forgetting-risks",
        f"/api/v1/continuous-learning/profile-trend",
        f"/api/v1/conversations",
        f"/api/v1/resources/hall",
        f"/api/v1/resources/tasks",
        f"/api/v1/assessment/report",
        f"/api/v1/learning-profile",
    ]),
    ("Student", {"Authorization": f"Bearer {student_token}"}, [
        f"/api/v1/courses",
        f"/api/v1/courses/{CID}/path",
        f"/api/v1/courses/{CID}/concepts",
        f"/api/v1/courses/{CID}/mastery",
        f"/api/v1/courses/{CID}/profile",
        f"/api/v1/courses/{CID}/documents",
        f"/api/v1/announcements",
        f"/api/v1/learning-schedules",
        f"/api/v1/resources/hall",
        f"/api/v1/assessment/report",
        f"/api/v1/learning-profile",
        f"/api/v1/me/current-course",
        f"/api/v1/me/courses",
        f"/api/v1/conversations",
        f"/api/v1/continuous-learning/evolution-log",
    ]),
    ("TA", {"Authorization": f"Bearer {ta_token}"}, [
        "/api/v1/ta/dashboard",
        "/api/v1/ta/classes",
        "/api/v1/ta/grading/list",
        "/api/v1/ta/grading/stats",
        "/api/v1/ta/alerts",
        "/api/v1/ta/announcements",
        "/api/v1/ta/lesson-plans",
        "/api/v1/ta/resources/pending",
        "/api/v1/ta/assignments",
        "/api/v1/ta/quizzes",
        "/api/v1/ta-student/classes",
        "/api/v1/ta-student/assignments",
        "/api/v1/ta-student/quizzes",
        "/api/v1/ta-student/notifications",
        "/api/v1/ta/diagnosis/class/b0000000-0000-4000-8000-000000000001",
        "/api/v1/ta/diagnosis/class/b0000000-0000-4000-8000-000000000001/progress",
        "/api/v1/ta/diagnosis/class/b0000000-0000-4000-8000-000000000001/activity-trend",
        "/api/v1/ta/diagnosis/class/b0000000-0000-4000-8000-000000000001/heatmap",
        "/api/v1/ta/diagnosis/class/b0000000-0000-4000-8000-000000000001/weak-points",
    ]),
]

for role, headers, endpoints in tests:
    print(f"\n=== {role} Endpoints ===")
    ok = 0
    fail = 0
    for ep in endpoints:
        try:
            r = httpx.get(f"{base}{ep}", headers=headers, timeout=10)
            d = fmt(r)
            print(f"  {ep}: {r.status_code} {d}")
            if r.status_code == 200:
                ok += 1
            else:
                fail += 1
        except Exception as e:
            print(f"  {ep}: ERROR - {e}")
            fail += 1
    print(f"  Summary: {ok} OK, {fail} failed")

print("\nAll API tests completed!")
