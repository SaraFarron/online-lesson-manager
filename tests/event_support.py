from httpx import AsyncClient

from tests.auth_support import bearer_headers


async def register_and_login(
    client: AsyncClient, email: str, role: str, full_name: str
) -> tuple[str, str]:
    registration = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "password123",
            "role": role,
            "full_name": full_name,
            "timezone": "UTC",
        },
    )
    assert registration.status_code == 201, registration.text
    login = await client.post(
        "/api/v1/auth/login",
        data={"username": email, "password": "password123"},
    )
    assert login.status_code == 200, login.text
    return registration.json()["id"], login.json()["access_token"]


async def teacher_with_students(
    client: AsyncClient,
) -> tuple[str, str, tuple[str, str], tuple[str, str]]:
    teacher_id, teacher_token = await register_and_login(
        client, "management-teacher@test.com", "TEACHER", "Teacher"
    )
    profile = await client.post(
        f"/api/v1/auth/users/{teacher_id}/teacher-profile",
        headers=bearer_headers(teacher_token),
        json={"code": "t_MGMT01"},
    )
    assert profile.status_code == 201, profile.text

    students: list[tuple[str, str]] = []
    for letter in ("a", "b"):
        student_id, student_token = await register_and_login(
            client,
            f"management-student-{letter}@test.com",
            "STUDENT",
            f"Student {letter.upper()}",
        )
        linked = await client.post(
            "/api/v1/auth/me/teacher",
            headers=bearer_headers(student_token),
            json={"teacher_code": "t_MGMT01"},
        )
        assert linked.status_code == 200, linked.text
        students.append((student_id, student_token))
    return teacher_id, teacher_token, students[0], students[1]
