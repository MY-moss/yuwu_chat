"""Flask integration with real cookies, temporary SQLite and a fake model boundary.

Runs in a fresh subprocess so importing the application cannot load a developer's
.env, production database or live sessions. No HTTP server or external AI required.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "src" / "backend"


class OfflineIntegration(unittest.TestCase):
    def test_isolated_app(self):
        with tempfile.TemporaryDirectory() as temp:
            env = os.environ.copy()
            env.update(TAVERN_DATA_DIR=temp, SECRET_KEY="offline-test-session-value",
                       ADMIN_PASSWORD="FixtureOnly-A9!", AI_API_KEY="", AI_API_URL="",
                       PYTHON_DOTENV_DISABLED="1", PYTHONDONTWRITEBYTECODE="1")
            subprocess.run([sys.executable, str(Path(__file__).resolve()), "--isolated", "-v"],
                           cwd=temp, env=env, check=True, timeout=75)


def integration_case():
    sys.path.insert(0, str(BACKEND))
    from app import create_app, init_db
    from models import ApiConfig, Feedback, User, db
    from state import histories, rpg_sessions
    from utils.json_io import load_sessions
    from config import DATA_PATH, SESSIONS_FILE

    class Routes(unittest.TestCase):
        @classmethod
        def setUpClass(cls):
            if Path(DATA_PATH).resolve() != Path.cwd().resolve() or Path(DATA_PATH).resolve() == BACKEND:
                raise RuntimeError("Refusing to use non-isolated profile")
            cls.app = create_app()
            cls.app.config["TESTING"] = True
            with cls.app.app_context():
                init_db()
                assert Path(db.engine.url.database).resolve().is_relative_to(Path(DATA_PATH).resolve())

        def setUp(self):
            self.client = self.app.test_client()
            # Each scenario gets its own synthetic client identity for rate-limit accounting.
            self.client.environ_base["REMOTE_ADDR"] = self._testMethodName
            # Fail on accidental provider traffic, including inside the app's fallback handling.
            self.network = patch("requests.sessions.Session.request", side_effect=AssertionError("unexpected network"))
            self.no_http = self.network.start()
            self.addCleanup(self.network.stop)
            self.addCleanup(self.no_http.assert_not_called)

        def register(self, name):
            res = self.client.post("/api/auth/register", json={"username": name, "password": "Tester-Strong9!"})
            self.assertEqual(res.status_code, 201, res.get_json())
            return {"X-CSRF-Token": res.json["csrf_token"]}, res.json["user"]["id"]

        def admin(self):
            res = self.client.post("/api/auth/login", json={"username": "admin", "password": os.environ["ADMIN_PASSWORD"]})
            self.assertEqual(res.status_code, 200)
            return {"X-CSRF-Token": res.json["csrf_token"]}

        def start_game(self, name):
            headers, _ = self.register(name)
            worlds = self.client.get("/api/rpg/worlds").get_json()
            self.assertTrue(worlds)
            # The route must use the provider stub rather than silently taking its fallback path.
            with patch("blueprints.rpg.call_ai", return_value=("开门", {"状态": "晴", "关系": "旅人:2"}, 25)) as ai:
                result = self.client.post("/api/rpg/start", headers=headers,
                    json={"world_id": worlds[0]["id"], "player_name": name})
                ai.assert_called_once()
            self.assertEqual(result.status_code, 200, result.get_json())
            self.assertEqual((result.json["story"], result.json["tokens_used"]), ("开门", 25))
            return headers, result.json

        def test_chat_local_reply_history_and_charge_rollback(self):
            headers, uid = self.register("OfflineChat")
            agent = self.client.get("/api/agents").json[0]["id"]
            body = {"agent_id": agent, "message": "你好"}
            key = f"{uid}_{agent}"
            histories[key] = [{"role": "user", "content": str(i)} for i in range(100)]
            response = self.client.post("/api/chat", headers=headers, json=body)
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.json["reply"])
            self.assertEqual(response.json["cost"], 0)
            self.assertEqual(len(histories[key]), 100)
            self.assertEqual(histories[key][-1]["content"], response.json["reply"])
            balance = response.json["credits_left"]
            with patch("blueprints.chat.get_effective_api", return_value=("fixture", "")):
                self.assertEqual(self.client.post("/api/chat", headers=headers, json=body).status_code, 400)
            self.assertEqual(self.client.get("/api/auth/me").json["credits"], balance)
            with patch("blueprints.chat.get_effective_api", side_effect=RuntimeError("fixture error")):
                self.assertEqual(self.client.post("/api/chat", headers=headers, json=body).status_code, 500)
            self.assertEqual(self.client.get("/api/auth/me").json["credits"], balance)

        def test_fresh_install_and_anonymous_routes(self):
            self.assertEqual(self.client.get("/").status_code, 200)
            self.assertTrue(self.client.get("/version").json["version"].startswith("v"))
            self.assertEqual(self.client.get("/api/rpg/worlds").status_code, 401)
            with self.app.app_context():
                self.assertEqual(ApiConfig.query.filter_by(key_name="API_KEY").one().value, "")

        def test_admin_rename_and_feedback(self):
            headers, uid = self.register("UserAlpha")
            path = f"/api/admin/users/{uid}"
            self.assertEqual(self.client.put(path, headers=headers, json={"username": "NewUser"}).status_code, 403)
            self.assertEqual(self.client.post("/api/feedback", headers=headers,
                json={"title": "One", "content": "Feedback"}).status_code, 200)
            admin = self.admin()
            self.assertEqual(self.client.put(path, json={"username": "NewUser"}).status_code, 403)
            for invalid in ([], {"username": None}, {"username": "a"}):
                self.assertEqual(self.client.put(path, headers=admin, json=invalid).status_code, 400)
            res = self.client.put(path, headers=admin, json={"username": "  NewUser  "})
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.json["username"], "NewUser")
            with self.app.app_context():
                self.assertEqual(Feedback.query.filter_by(user_id=uid).one().username, "NewUser")
                self.assertEqual(db.session.get(User, uid).username, "NewUser")

        def test_rpg_action_and_restore(self):
            headers, start = self.start_game("UserBeta")
            sid = start["session_id"]
            with patch("blueprints.rpg.call_ai", return_value=("见面", {"状态": "雨"}, 10)) as ai:
                res = self.client.post("/api/rpg/act", headers=headers, json={"session_id": sid, "choice": "敲门"})
                ai.assert_called_once()
            self.assertEqual(res.status_code, 200, res.get_json())
            self.assertEqual((res.json["story"], res.json["storyline"][-1]["choice"]), ("见面", "敲门"))
            self.assertEqual(res.json["relationships"], {"旅人": "2"})
            rpg_sessions.clear()
            load_sessions()
            self.assertEqual(rpg_sessions[sid]["last_story"], "见面")
            self.assertEqual(len(rpg_sessions[sid]["history"]), 4)

        def test_personal_model_bills_zero_and_outage_does_not_debit(self):
            headers, start = self.start_game("UserGamma")
            sid = start["session_id"]
            with patch("blueprints.rpg.call_ai", return_value=("个人回复", {}, 12)), patch("blueprints.rpg.using_personal_api", return_value=True):
                personal = self.client.post("/api/rpg/act", headers=headers, json={"session_id": sid, "choice": "问好"})
            self.assertEqual(personal.status_code, 200)
            self.assertEqual((personal.json["story"], personal.json["cost"]), ("个人回复", 0))
            with patch("blueprints.rpg.call_ai", return_value=(None, None, 0)):
                fallback = self.client.post("/api/rpg/act", headers=headers, json={"session_id": sid, "choice": "再试"})
            self.assertEqual(fallback.status_code, 200)
            self.assertEqual(fallback.json["cost"], 0)
            self.assertEqual(fallback.json["credits_left"], start["credits_left"])

        def test_legacy_list_session_import(self):
            Path(SESSIONS_FILE).write_text(json.dumps([{"session_id": "legacy", "last_story": "restored"}]), encoding="utf-8")
            load_sessions()
            self.assertEqual(rpg_sessions["legacy"]["last_story"], "restored")

    return Routes


if __name__ == "__main__" and "--isolated" in sys.argv:
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(integration_case()))
    sys.exit(not result.wasSuccessful())
