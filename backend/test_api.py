"""全面 API 端点连通性测试脚本。"""
import httpx
import json

base = "http://localhost:8001"


def login(email, password):
    r = httpx.post(
        f"{base}/api/v1/auth/login",
        json={"email": email, "password": password},
        timeout=15,
    )
    return r.json()["access_token"]


def fmt_data(r):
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

tests = [
    ("Admin", {"Authorization": f"Bearer {admin_token}"}, [
        "/api/v1/courses",
        "/api/v1/courses/deep_learning_001",
        "/api/v1/courses/deep_learning_001/concepts",
        "/api/v1/courses/deep_learning_001/learning-path",
        "/api/v1/courses/deep_learning_001/learning-path/nodes",
        "/api/v1/courses/deep_learning_001/resources",
        "/api/v1/courses/deep_learning_001/resources/pending",
        "/api/v1/courses/deep_learning_001/assessments",
        "/api/v1/courses/deep_learning_001/assessments/report",
        "/api/v1/courses/deep_learning_001/learning-profile",
        "/api/v1/courses/deep_learning_001/learning-behavior",
        "/api/v1/announcements",
        "/api/v1/model-gateway/providers",
        "/api/v1/model-gateway/health",
        "/api/v1/admin/site-settings",
        "/api/v1/admin/operations/dashboard",
        "/api/v1/admin/operations/logs",
    ]),
    ("Student", {"Authorization": f"Bearer {student_token}"}, [
        "/api/v1/courses",
        "/api/v1/courses/deep_learning_001/learning-path",
        "/api/v1/courses/deep_learning_001/learning-path/nodes",
        "/api/v1/courses/deep_learning_001/resources",
        "/api/v1/courses/deep_learning_001/assessments/report",
        "/api/v1/courses/deep_learning_001/learning-profile",
        "/api/v1/courses/deep_learning_001/learning-behavior",
        "/api/v1/announcements",
    ]),
    ("TA", {"Authorization": f"Bearer {ta_token}"}, [
        "/api/v1/ta/classes",
        "/api/v1/ta/grading",
        "/api/v1/ta/grading/pending",
        "/api/v1/ta/grading/statistics",
        "/api/v1/ta/alerts",
        "/api/v1/ta/diagnosis/progress",
        "/api/v1/ta/diagnosis/activity-trend",
        "/api/v1/ta/announcements",
        "/api/v1/ta/lesson-plans",
        "/api/v1/ta/classes/b0000000-0000-4000-8000-000000000001/students",
    ]),
]

for role, headers, endpoints in tests:
    print(f"\n=== {role} Endpoints ===")
    for ep in endpoints:
        try:
            r = httpx.get(f"{base}{ep}", headers=headers, timeout=10)
            print(f"  {ep}: {r.status_code} {fmt_data(r)}")
        except Exception as e:
            print(f"  {ep}: ERROR - {e}")

print("\nAll API tests completed!")
