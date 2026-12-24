"""Registration, ownership, session lifecycle and workspace safeguards."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from datetime import timedelta
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import create_engine, select, update
from sqlalchemy.orm import sessionmaker
from test_memory_flow import StudyCase

from app.auth.jwt import COOKIE
from app.auth.password import hash_password
from app.database.base import Base, utc_now_naive
from app.database.session import get_db
from app.main import app
from app.models import AuthLimit, AuthSession, User, WorkspaceIdentity
from scripts.account_check import diagnose, verify_workspace


class AuthContinuity(StudyCase):
    def setUp(self):
        super().setUp()
        self.client.headers.pop("Authorization")
        self.email = "Reader@example.org"
        self.password = uuid4().hex
        self.data = {"email": self.email, "password": self.password}

    def register(self):
        result = self.client.post("auth/register", json=self.data)
        self.assertEqual(result.status_code, 201, result.text)
        self.assertNotIn("password", result.text)
        self.assertEqual(result.headers["cache-control"], "no-store")
        return result.json()["id"]

    def test_one_account_across_routes_and_same_user_data(self):
        uid = self.register()
        doc = self.study_document(uid)
        for email in (self.email, "reader@example.org", " READER@EXAMPLE.ORG "):
            values = {**self.data, "email": email}
            response = self.client.post(
                "auth/register", json={**values, "password": uuid4().hex}
            )
            self.assertEqual(response.status_code, 409)
            for path, payload in (
                ("login", {"json": values}),
                ("token", {"data": {"username": email, "password": self.password}}),
            ):
                token = self.client.post("auth/" + path, **payload).json()[
                    "access_token"
                ]
                header = {"Authorization": "Bearer " + token}
                self.assertEqual(
                    self.client.get("auth/me", headers=header).json()["id"], uid
                )
                self.assertEqual(
                    self.client.get("documents", headers=header).json()[0]["id"], doc
                )
        for other in ("rea.der@example.org", "reader+test@example.org"):
            response = self.client.post(
                "auth/register", json={**self.data, "email": other}
            )
            self.assertEqual(response.status_code, 201)
            self.assertNotEqual(response.json()["id"], uid)

    def test_legacy_collision_requires_exact_spelling_and_preserves_owners(self):
        password = "old-pass"
        with self.sessions.begin() as db:
            for i, email in enumerate((self.email, self.email.lower()), 1):
                user = db.get(User, i)
                user.email = email
                user.password_hash = hash_password(password)
                user.legacy_slot = 0 if i == 1 else i
        first = self.study_document(1)
        second = self.study_document(2)
        for email, uid, doc in (
            (self.email, 1, first),
            (self.email.lower(), 2, second),
        ):
            result = self.client.post(
                "auth/login", json={"email": email, "password": password}
            )
            headers = {"Authorization": "Bearer " + result.json()["access_token"]}
            profile = self.client.get("auth/me", headers=headers).json()
            self.assertEqual(profile["id"], uid)
            self.assertTrue(profile["case_conflict"])
            self.assertEqual(
                [r["id"] for r in self.client.get("documents", headers=headers).json()],
                [doc],
            )
        self.assertEqual(
            self.client.post(
                "auth/login", json={"email": self.email.upper(), "password": password}
            ).status_code,
            401,
        )
        self.assertEqual(
            self.client.post("auth/register", json=self.data).status_code, 409
        )

    def test_generic_failures_and_no_echo_of_invalid_credentials(self):
        self.register()
        wrong = self.client.post(
            "auth/login", json={**self.data, "password": self.password.upper()}
        )
        unknown = self.client.post(
            "auth/login", json={**self.data, "email": "unknown@example.org"}
        )
        self.assertEqual((wrong.status_code, wrong.json()), (401, unknown.json()))
        for suspect in ("x", " " * 16, "p" * 129):
            response = self.client.post(
                "auth/register",
                json={"email": "other@example.org", "password": suspect},
            )
            self.assertEqual(response.status_code, 422)
            self.assertNotIn('"input"', response.text)
        response = self.client.post("auth/login", json={**self.data, "email": "bad"})
        self.assertNotIn(self.password, response.text)
        self.assertEqual(self.client.get("tasks/irrelevant").status_code, 404)

    def test_cookie_requires_header_and_bound_account_and_is_revoked(self):
        owner = self.register()
        self.assertEqual(
            self.client.post("auth/session", json=self.data).status_code, 403
        )
        self.client.headers["X-Aura-Web"] = "1"
        login = self.client.post("auth/session", json={**self.data, "remember": True})
        cookie = login.headers["set-cookie"].lower()
        for marker in ("httponly", "samesite=strict", "max-age=604800", "path=/api/v1"):
            self.assertIn(marker, cookie)
        self.assertNotIn("access_token", login.json())
        token = self.client.cookies.get(COOKIE)
        self.assertEqual(self.client.get("auth/me").json()["id"], owner)
        self.assertEqual(self.client.get("documents").status_code, 401)
        self.client.headers["X-Aura-Account"] = "1"
        self.assertEqual(
            self.client.post("chat", json={"question": "Hello"}).status_code, 401
        )
        self.client.headers["X-Aura-Account"] = str(owner)
        self.assertEqual(self.client.get("documents").status_code, 200)
        self.assertEqual(
            self.client.get(
                "documents", headers={"Authorization": "Bearer " + token}
            ).status_code,
            401,
        )
        self.assertEqual(self.client.post("auth/logout").status_code, 204)
        self.assertEqual(
            self.client.get(
                "auth/me", headers={"Cookie": f"{COOKIE}={token}"}
            ).status_code,
            401,
        )

    def test_password_change_revokes_all_tokens_without_deleting_data(self):
        uid = self.register()
        doc = self.study_document(uid)

        def login():
            return self.client.post("auth/login", json=self.data).json()["access_token"]

        a, b = login(), login()
        other = {"Authorization": "Bearer " + b}
        self.client.headers["Authorization"] = "Bearer " + a
        self.assertEqual(self.client.post("auth/logout").status_code, 204)
        self.assertEqual(self.client.get("auth/me").status_code, 401)
        self.assertEqual(self.client.get("auth/me", headers=other).status_code, 200)
        self.client.headers["Authorization"] = "Bearer " + login()
        new = uuid4().hex
        change = {"current_password": "wrong", "new_password": new}
        self.assertEqual(
            self.client.post("auth/password", json=change).status_code, 400
        )
        change["current_password"] = self.password
        self.assertEqual(
            self.client.post("auth/password", json=change).status_code, 204
        )
        self.assertEqual(self.client.get("documents").status_code, 401)
        self.assertEqual(self.client.get("auth/me", headers=other).status_code, 401)
        self.assertEqual(
            self.client.post("auth/login", json=self.data).status_code, 401
        )
        self.data["password"] = new
        self.client.headers["Authorization"] = "Bearer " + login()
        self.assertEqual(self.client.get("documents").json()[0]["id"], doc)

    def test_expired_or_unknown_sessions_rejected(self):
        self.register()
        token = self.client.post("auth/login", json=self.data).json()["access_token"]
        with self.sessions.begin() as db:
            db.execute(
                update(AuthSession).values(
                    expires_at=utc_now_naive() - timedelta(seconds=5)
                )
            )
        for value in (token, "invalid"):
            self.assertEqual(
                self.client.get(
                    "auth/me", headers={"Authorization": "Bearer " + value}
                ).status_code,
                401,
            )

    def test_failed_attempts_share_limit_across_case_and_form_login(self):
        self.register()
        with patch("app.auth.router.verify_password", return_value=False):
            for _ in range(10):
                self.assertEqual(
                    self.client.post("auth/login", json=self.data).status_code, 401
                )
        result = self.client.post(
            "auth/token",
            data={"username": self.email.lower(), "password": self.password},
        )
        self.assertEqual(result.status_code, 429)
        self.assertGreater(int(result.headers["retry-after"]), 0)
        with self.sessions.begin() as db:
            db.execute(
                update(AuthLimit).values(
                    expires_at=utc_now_naive() - timedelta(seconds=5)
                )
            )
        self.assertEqual(
            self.client.post("auth/login", json=self.data).status_code, 200
        )

    def test_insecure_production_settings_rejected(self):
        from pydantic import ValidationError

        from app.core.config import Settings

        with self.assertRaises(ValidationError) as caught:
            Settings(
                _env_file=None,
                APP_ENV="production",
                DATABASE_URL="sqlite://",
                JWT_SECRET_KEY="example-too-short",
            )
        self.assertNotIn("example-too-short", str(caught.exception))

    def test_session_cookie_default_and_cors(self):
        self.register()
        origin = {
            "Origin": "https://unrelated.example.org",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "X-Aura-Web",
        }
        response = self.client.options("auth/session", headers=origin)
        self.assertNotIn("access-control-allow-origin", response.headers)
        result = self.client.post(
            "auth/session", headers={"X-Aura-Web": "1"}, json=self.data
        )
        self.assertNotIn("max-age", result.headers["set-cookie"].lower())
        self.assertEqual(self.client.get("auth/me").status_code, 403)

    def test_simultaneous_signup_has_one_winner(self):
        sessions = self.sessions
        if self.sessions.kw["bind"].dialect.name == "sqlite":
            temp = self.enterContext(TemporaryDirectory())
            engine = create_engine("sqlite:///" + str(Path(temp) / "race.db"))
            self.addCleanup(engine.dispose)
            Base.metadata.create_all(engine)
            sessions = sessionmaker(engine)

            def override():
                with sessions() as db:
                    yield db

            self.enterContext(patch.dict(app.dependency_overrides, {get_db: override}))
        gate = Barrier(2)

        def synchronized_hash(value):
            gate.wait(timeout=10)
            return hash_password(value)

        def signup(address):
            return self.client.post(
                "auth/register", json={**self.data, "email": address}
            ).status_code

        with (
            patch("app.auth.router.hash_password", synchronized_hash),
            ThreadPoolExecutor(2) as pool,
        ):
            self.assertCountEqual(
                list(pool.map(signup, [self.email, self.email.lower()])), [201, 409]
            )
        with sessions() as db:
            self.assertEqual(
                len(
                    db.scalars(
                        select(User).filter_by(email_key=self.email.lower())
                    ).all()
                ),
                1,
            )


class WorkspaceCheck(TestCase):
    def test_read_only_report_and_database_change(self):
        with TemporaryDirectory() as root:
            pin = Path(root) / ".pin"

            def database(name):
                url = "sqlite:///" + str(Path(root) / name)
                engine = create_engine(url)
                Base.metadata.create_all(engine)
                with engine.begin() as conn:
                    conn.execute(
                        WorkspaceIdentity.__table__.insert().values(
                            id=1, marker=uuid4().hex
                        )
                    )
                    conn.execute(
                        User.__table__.insert().values(
                            email="Mira@example.org",
                            email_key="mira@example.org",
                            password_hash="private-marker",
                        )
                    )
                with engine.connect() as conn, redirect_stdout(StringIO()) as out:
                    self.assertEqual(diagnose(conn, "mira@example.org", pin=pin), [1])
                self.assertNotIn("private-marker", out.getvalue())
                engine.dispose()
                return url

            first = database("first.db")
            self.assertTrue(verify_workspace(first, pin, initialize=True))
            self.assertFalse(
                verify_workspace(database("other.db"), pin, initialize=True)
            )
            self.assertTrue(verify_workspace(first, pin))
