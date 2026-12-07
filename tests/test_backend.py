"""Тесты серверной части: база данных, расчёты, ИИ, авторизация, почта, отчёты.
Запуск из папки проекта:  python -m unittest discover -s tests -v
"""
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.pop("ANTHROPIC_API_KEY", None)  # тесты не ходят в интернет
for k in ("HOST", "PORT", "USER", "PASSWORD", "SENDER", "SSL"):
    os.environ.pop("SMTP_" + k, None)

import auth  # noqa: E402
import core  # noqa: E402
import mailer  # noqa: E402
import reports  # noqa: E402


class Base(unittest.TestCase):
    """Каждый тест работает с новой временной базой, рабочая suppliers.db не трогается."""
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self._db, self._outbox = core.DB_PATH, mailer.OUTBOX
        core.DB_PATH = os.path.join(self.tmp, "test.db")
        mailer.OUTBOX = os.path.join(self.tmp, "outbox")
        core.init_db()
        auth.ensure_demo_user()
        auth.session.end()

    def tearDown(self):
        core.DB_PATH, mailer.OUTBOX = self._db, self._outbox
        shutil.rmtree(self.tmp, ignore_errors=True)


class DatabaseTests(Base):
    def test_seed_data(self):
        with core.db() as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM suppliers").fetchone()[0], 4)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM criteria").fetchone()[0], 4)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM datasets").fetchone()[0], 3)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM scores").fetchone()[0], 48)

    def test_init_is_idempotent(self):
        core.init_db(); core.init_db()
        with core.db() as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM suppliers").fetchone()[0], 4)

    def test_crud_supplier(self):
        with core.db() as con:
            sid = con.execute("INSERT INTO suppliers(name,category,contact,status) VALUES('Тест','Упаковка','','Активен')").lastrowid
            con.execute("UPDATE suppliers SET name='Тест 2' WHERE id=?", (sid,))
        self.assertEqual(core.search_suppliers("тест 2")[0]["id"], sid)
        with core.db() as con:
            con.execute("DELETE FROM suppliers WHERE id=?", (sid,))
        self.assertEqual(core.search_suppliers("тест 2"), [])

    def test_db_error_is_wrapped(self):
        with self.assertRaises(core.DbError):
            with core.db() as con:
                con.execute("SELECT * FROM no_such_table")

    def test_search_filter_sort(self):
        self.assertEqual([s["name"] for s in core.search_suppliers("арка")], ["Сары Арка"])
        self.assertEqual(len(core.search_suppliers(category="Продукты питания")), 2)
        self.assertEqual([s["name"] for s in core.search_suppliers(status="На проверке")], ["Нур Снаб"])
        names = [s["name"] for s in core.search_suppliers(sort="Название А→Я")]
        self.assertEqual(names, sorted(names, key=str.lower))

    def test_action_log(self):
        core.log_action("a@b.kz", "Расчёт", "проверка")
        rows = core.query_actions("провер")
        self.assertEqual(rows[0]["action"], "Расчёт")
        self.assertEqual(core.query_actions(action="Вход"), [])


class CalculationTests(Base):
    def test_topsis_dominant_alternative(self):
        # первый вариант лучше по всем критериям → коэффициент 1, второй → 0
        s = core.topsis([[1, 10], [2, 5]], [0.5, 0.5], ["cost", "benefit"])
        self.assertAlmostEqual(s[0], 1.0)
        self.assertAlmostEqual(s[1], 0.0)

    def test_topsis_range(self):
        for d in (1, 2, 3):
            res = core.run_calculation(d)
            for r in res["ranking"]:
                self.assertTrue(0 <= r["score"] <= 1)
            scores = [r["score"] for r in res["ranking"]]
            self.assertEqual(scores, sorted(scores, reverse=True))

    def test_known_leaders(self):
        self.assertEqual(core.run_calculation(1)["ranking"][0]["name"], "Алма Трейд")
        self.assertEqual(core.run_calculation(2)["ranking"][0]["name"], "Сары Арка")
        self.assertEqual(core.run_calculation(3)["ranking"][0]["name"], "Нур Снаб")

    def test_ahp_weights(self):
        w = core.ahp_weights([9, 3, 3, 1])
        self.assertAlmostEqual(sum(w), 1.0)
        self.assertGreater(w[0], w[1])
        self.assertAlmostEqual(w[1], w[2])

    def test_statistics_and_compare(self):
        res = core.run_calculation(3)
        stats, summ = core.statistics(res)
        self.assertEqual(stats[0]["min"], 350); self.assertEqual(stats[0]["max"], 430)
        self.assertEqual(summ["count"], 4)
        rows, wins = core.pair_compare(res, "Нур Снаб", "Алма Трейд")
        self.assertEqual(wins["Нур Снаб"], 4)

    def test_validation(self):
        self.assertEqual(core.parse_number(" 12,5 "), 12.5)
        for bad in ("", "abc", "nan"):
            with self.assertRaises(ValueError):
                core.parse_number(bad)
        pct = {"unit": "%", "kind": "benefit"}
        self.assertIsNotNone(core.check_value(120, pct))
        self.assertIsNotNone(core.check_value(-1, pct))
        self.assertIsNone(core.check_value(95, pct))
        self.assertIsNotNone(core.check_value(11, {"unit": "балл", "kind": "benefit"}))


class AiTests(Base):
    def test_ai_on_three_datasets(self):
        """ИИ-советник проверяется минимум на трёх разных наборах данных."""
        for d in (1, 2, 3):
            res = core.run_calculation(d)
            adv = core.ai_advice(res)
            self.assertIn(res["ranking"][0]["name"], adv["text"])
            self.assertTrue(adv["basis"]); self.assertTrue(adv["risk"]); self.assertTrue(adv["limits"])

    def test_smart_search(self):
        res = core.run_calculation(1)
        self.assertIn("Нур Снаб", core.ai_answer(res, "Кто дешевле всех?"))
        self.assertIn("Алма Трейд", core.ai_answer(res, "у кого лучшее качество"))
        self.assertIn("Сары Арка", core.ai_answer(res, "расскажи про Сары Арка"))
        with self.assertRaises(ValueError):
            core.ai_answer(res, "  ")


class AuthTests(Base):
    def test_register_and_login(self):
        u = auth.register("Тест Тестов", "test@mail.kz", "abc123", "abc123")
        self.assertEqual(u["email"], "test@mail.kz")
        self.assertNotIn("pw_hash", u)
        auth.login("TEST@mail.kz", "abc123")
        self.assertTrue(auth.session.active)
        auth.session.end()
        self.assertFalse(auth.session.active)
        with self.assertRaises(auth.AuthError):
            auth.session.require()

    def test_password_is_hashed(self):
        auth.register("Тест Тестов", "test@mail.kz", "abc123", "abc123")
        with core.db() as con:
            row = con.execute("SELECT pw_hash FROM users WHERE email='test@mail.kz'").fetchone()
        self.assertNotIn("abc123", row["pw_hash"])

    def test_register_errors(self):
        cases = [("", "a@b.kz", "abc123", "abc123"), ("Тест Тестов", "bad-mail", "abc123", "abc123"),
                 ("Тест Тестов", "a@b.kz", "abc", "abc"), ("Тест Тестов", "a@b.kz", "abc123", "abc124"),
                 ("Тест Тестов", "a@b.kz", "abcdef", "abcdef"), ("Тест Тестов", auth.DEMO_EMAIL, "abc123", "abc123")]
        for c in cases:
            with self.assertRaises(auth.AuthError, msg=str(c)):
                auth.register(*c)

    def test_login_errors(self):
        with self.assertRaises(auth.AuthError):
            auth.login(auth.DEMO_EMAIL, "wrong1")
        with self.assertRaises(auth.AuthError):
            auth.login("nobody@mail.kz", "abc123")
        self.assertTrue(core.query_actions("Неудачно"))

    def test_profile_and_password_change(self):
        u = auth.register("Тест Тестов", "test@mail.kz", "abc123", "abc123")
        auth.update_profile(u["id"], "Новое Имя", "new@mail.kz", "+7 701 000 00 00", "ТОО")
        self.assertEqual(auth.get_user(u["id"])["full_name"], "Новое Имя")
        with self.assertRaises(auth.AuthError):
            auth.change_password(u["id"], "wrong1", "new123", "new123")
        auth.change_password(u["id"], "abc123", "new123", "new123")
        auth.login("new@mail.kz", "new123")

    def test_password_reset_by_code(self):
        res = auth.request_reset(auth.DEMO_EMAIL)
        self.assertEqual(res["mode"], "file")  # SMTP не настроен → письмо в outbox
        self.assertTrue(os.path.isfile(res["info"]))
        import email
        with open(res["info"], "rb") as f:
            msg = email.message_from_bytes(f.read())
        self.assertIn(res["code"], msg.get_payload(decode=True).decode("utf-8"))
        with self.assertRaises(auth.AuthError):
            auth.reset_password(auth.DEMO_EMAIL, "000000" if res["code"] != "000000" else "111111", "new123", "new123")
        auth.reset_password(auth.DEMO_EMAIL, res["code"], "new123", "new123")
        auth.login(auth.DEMO_EMAIL, "new123")
        with self.assertRaises(auth.AuthError):  # код одноразовый
            auth.verify_code(auth.DEMO_EMAIL, res["code"])


class MailAndReportTests(Base):
    def test_email_validation(self):
        for good in ("a@b.kz", "first.last+tag@mail.example.com"):
            self.assertTrue(mailer.valid_email(good))
        for bad in ("", "a@b", "a b@c.kz", "@mail.kz", "abc"):
            self.assertFalse(mailer.valid_email(bad))

    def test_send_to_outbox_with_attachment(self):
        path = reports.export(core.run_calculation(1), os.path.join(self.tmp, "r.csv"))
        out = mailer.send("boss@mail.kz", "Отчёт", "Текст", [path])
        self.assertEqual(out["mode"], "file")
        with open(out["info"], "rb") as f:
            self.assertIn(b"r.csv", f.read())
        with self.assertRaises(mailer.MailError):
            mailer.send("not-an-email", "x", "y")

    def test_smtp_error_is_handled(self):
        mailer.save_settings({"host": "127.0.0.1", "port": "1", "user": "", "password": "", "sender": "", "ssl": "0"})
        with self.assertRaises(mailer.MailError):
            mailer.send("boss@mail.kz", "x", "y")
        with self.assertRaises(mailer.MailError):
            mailer.save_settings({"host": "smtp.x.kz", "port": "abc"})

    def test_report_formats(self):
        res = core.run_calculation(2)
        for ext in (".html", ".csv", ".json", ".pdf"):
            if ext == ".pdf":
                from PySide6.QtWidgets import QApplication
                _app = QApplication.instance() or QApplication([])
            p = reports.export(res, os.path.join(self.tmp, "report" + ext))
            self.assertGreater(os.path.getsize(p), 100, ext)
        with open(os.path.join(self.tmp, "report.html"), encoding="utf-8") as f:
            self.assertIn("Сары Арка", f.read())
        with self.assertRaises(ValueError):
            reports.export(res, os.path.join(self.tmp, "report.docx"))

    def test_history_search(self):
        res = core.run_calculation(1)
        core.save_history(res, "текст ИИ", "a@b.kz")
        self.assertEqual(core.query_history("Алма", "Продукты для кафетерия")[0]["user"], "a@b.kz")
        self.assertEqual(core.query_history(dataset="Нет такого"), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
