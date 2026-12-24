import unittest
from datetime import date

from support import temp_backend

from avi_core import ApiError
from avi_users import ActivityLog, DEFAULT_OWNER_PASSKEY, UserStore


class UserStoreTests(unittest.TestCase):
    def setUp(self):
        self._ctx = temp_backend()
        self.be, self.tmp = self._ctx.__enter__()
        self.store = UserStore(self.be)

    def tearDown(self):
        self._ctx.__exit__(None, None, None)

    def test_legacy_editor_login_is_upgraded(self):
        user = self.store.authenticate("ZENTREK", "Zentrek")
        self.assertEqual(user["username"], "ZENTREK")
        saved = (self.be.path.parent / "Users.json").read_text(encoding="utf-8")
        self.assertNotIn("legacy_sha256", saved)
        self.assertIn('"salt"', saved)
        with self.assertRaises(ApiError) as cm:
            self.store.authenticate("ZENTREK", "wrong-password")
        self.assertEqual(cm.exception.status, 401)

    def test_lockout_after_repeated_failures(self):
        self.store.LOCK_AFTER = 2
        for _ in range(2):
            with self.assertRaises(ApiError) as cm:
                self.store.authenticate("ZENTREK", "nope")
            self.assertEqual(cm.exception.status, 401)
        with self.assertRaises(ApiError) as cm:
            self.store.authenticate("ZENTREK", "Zentrek")
        self.assertEqual(cm.exception.status, 429)

    def test_owner_manages_users(self):
        with self.assertRaises(ApiError) as cm:
            self.store.add_user("wrong-passkey", "operator1", "Line 1", "Operator123")
        self.assertEqual(cm.exception.status, 403)

        self.store.add_user(DEFAULT_OWNER_PASSKEY, "operator1", "Line 1", "Operator123")
        self.assertEqual(self.store.authenticate("operator1", "Operator123")["name"], "Line 1")

        with self.assertRaises(ApiError):
            self.store.add_user(DEFAULT_OWNER_PASSKEY, "operator1", "Again", "Operator123")
        with self.assertRaises(ApiError):
            self.store.add_user(DEFAULT_OWNER_PASSKEY, "bad name!", "X", "Operator123")
        with self.assertRaises(ApiError):
            self.store.add_user(DEFAULT_OWNER_PASSKEY, "shorty", "X", "123")

        self.store.set_password(DEFAULT_OWNER_PASSKEY, "operator1", "NewPass123")
        with self.assertRaises(ApiError):
            self.store.authenticate("operator1", "Operator123")
        self.store.authenticate("operator1", "NewPass123")

        self.store.set_active(DEFAULT_OWNER_PASSKEY, "operator1", False)
        with self.assertRaises(ApiError):
            self.store.authenticate("operator1", "NewPass123")
        self.store.set_active(DEFAULT_OWNER_PASSKEY, "operator1", True)
        self.store.authenticate("operator1", "NewPass123")

        self.store.remove_user(DEFAULT_OWNER_PASSKEY, "operator1")
        with self.assertRaises(ApiError):
            self.store.authenticate("operator1", "NewPass123")

    def test_own_password_and_owner_passkey_changes(self):
        with self.assertRaises(ApiError) as cm:
            self.store.change_own_password("ZENTREK", "wrong-old", "Whatever123")
        self.assertEqual(cm.exception.status, 403)
        self.store.change_own_password("ZENTREK", "Zentrek", "Whatever123")
        self.store.authenticate("ZENTREK", "Whatever123")

        with self.assertRaises(ApiError) as cm:
            self.store.change_owner_passkey("WRONG-OLD", "NewPasskey9")
        self.assertEqual(cm.exception.status, 403)
        self.store.change_owner_passkey(DEFAULT_OWNER_PASSKEY, "NewPasskey9")
        self.store.add_user("NewPasskey9", "operator2", "Line 2", "Operator123")
        with self.assertRaises(ApiError):
            self.store.add_user(DEFAULT_OWNER_PASSKEY, "operator3", "Line 3", "Operator123")

    def test_cannot_remove_or_disable_last_active_user(self):
        with self.assertRaises(ApiError):
            self.store.set_active(DEFAULT_OWNER_PASSKEY, "ZENTREK", False)
        with self.assertRaises(ApiError):
            self.store.remove_user(DEFAULT_OWNER_PASSKEY, "ZENTREK")

    def test_users_file_survives_corrupt_json(self):
        (self.be.path.parent / "Users.json").write_text("{not json", encoding="utf-8")
        user = self.store.authenticate("ZENTREK", "Zentrek")
        self.assertEqual(user["username"], "ZENTREK")


class ActivityLogTests(unittest.TestCase):
    def test_log_read_order_and_csv_export(self):
        with temp_backend() as (be, tmp):
            log = ActivityLog(be)
            self.assertTrue(log.log("ZENTREK", "First action", "detail\x00text"))
            self.assertTrue(log.log("ZENTREK", "Second action", ""))
            records = log.read(date.today())
            self.assertEqual([r["action"] for r in records], ["Second action", "First action"])
            self.assertEqual(records[1]["detail"], "detail text")
            log.export_csv(date.today(), tmp / "activity.csv")
            text = (tmp / "activity.csv").read_text(encoding="utf-8-sig")
            self.assertTrue(text.startswith("Time,User,Action,Detail"))
            self.assertIn("Second action", text)


if __name__ == "__main__":
    unittest.main()
