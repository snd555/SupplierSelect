"""Тесты интерфейса: вход, переходы между окнами, кнопки, отображение результатов, выход.
Окна создаются в невидимом режиме (offscreen). Запуск: python -m unittest discover -s tests -v
"""
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ.pop("ANTHROPIC_API_KEY", None)

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

import app as ui  # noqa: E402
import auth  # noqa: E402
import core  # noqa: E402
import mailer  # noqa: E402


class UiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qapp = QApplication.instance() or QApplication([])
        cls.qapp.setStyleSheet(ui.QSS)

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self._db, self._outbox = core.DB_PATH, mailer.OUTBOX
        core.DB_PATH = os.path.join(self.tmp, "ui.db"); mailer.OUTBOX = os.path.join(self.tmp, "outbox")
        core.init_db(); auth.ensure_demo_user(); auth.session.end()
        # диалоги-сообщения не блокируют тест: «Да» на вопросы, «ОК» на сообщения
        self.patches = [mock.patch.object(QMessageBox, n, return_value=QMessageBox.Yes)
                        for n in ("information", "warning", "critical", "question")]
        for p in self.patches:
            p.start()
        self.ctl = ui.Controller(); self.ctl.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        if self.ctl.main:
            self.ctl.main.logout(confirm=False)
        self.ctl.auth_win.close()
        core.DB_PATH, mailer.OUTBOX = self._db, self._outbox
        shutil.rmtree(self.tmp, ignore_errors=True)

    def login(self):
        a = self.ctl.auth_win
        a.l_email.setText(auth.DEMO_EMAIL); a.l_pass.setText(auth.DEMO_PASSWORD); a.do_login()
        self.assertIsNotNone(self.ctl.main)
        return self.ctl.main

    def test_wrong_password_shows_error(self):
        a = self.ctl.auth_win
        a.l_email.setText(auth.DEMO_EMAIL); a.l_pass.setText("bad123"); a.do_login()
        self.assertIsNone(self.ctl.main)
        self.assertIn("Неверный пароль", a.l_err.text())

    def test_register_then_login(self):
        a = self.ctl.auth_win
        a.show_page(a.REGISTER)
        a.r_name.setText("Тест Тестов"); a.r_email.setText("t@mail.kz"); a.r_pass.setText("abc123"); a.r_pass2.setText("abc123")
        a.do_register()
        self.assertEqual(a.st.currentIndex(), a.LOGIN)
        self.assertEqual(a.l_email.text(), "t@mail.kz")

    def test_forgot_password_flow(self):
        a = self.ctl.auth_win
        a.show_page(a.FORGOT, auth.DEMO_EMAIL); a.do_send_code()
        self.assertEqual(a.st.currentIndex(), a.CODE)
        code = a.c_info.text().split("Код для")[1].split(":")[1].split()[0]
        a.c_code.setText(code); a.c_pass.setText("new123"); a.c_pass2.setText("new123"); a.do_reset()
        self.assertEqual(a.st.currentIndex(), a.LOGIN)
        auth.login(auth.DEMO_EMAIL, "new123")

    def test_navigation_all_pages(self):
        win = self.login()
        for p in range(len(ui.NAV)):
            win.goto(p)
            self.assertEqual(win.stack.currentIndex(), p)
            self.assertTrue(win.nav_btns[p].isChecked())

    def test_calculation_and_result_display(self):
        win = self.login()
        win.goto(ui.P_SCORE); win.pages[ui.P_SCORE].calc()
        self.assertEqual(win.stack.currentIndex(), ui.P_RES)
        rp = win.pages[ui.P_RES]
        self.assertEqual(rp.table.rowCount(), 4)
        self.assertEqual(rp.table.item(0, 1).text(), "Алма Трейд")
        self.assertEqual(len(rp.bars.items), 4)
        rp.save()
        self.assertEqual(len(core.query_history("Алма")), 2)

    def test_invalid_score_blocks_calculation(self):
        win = self.login()
        sp = win.pages[ui.P_SCORE]; win.goto(ui.P_SCORE)
        sp.table.item(0, 4).setText("150")  # надёжность > 100 %
        sp.calc()
        self.assertEqual(win.stack.currentIndex(), ui.P_SCORE)

    def test_compare_and_ai(self):
        win = self.login()
        win.goto(ui.P_CMP)
        cp = win.pages[ui.P_CMP]
        self.assertEqual(cp.matrix.columnCount(), 5)
        self.assertEqual(cp.pair.rowCount(), 4)
        win.goto(ui.P_AI)
        ap = win.pages[ui.P_AI]; ap.ask()
        self.assertIn("Алма Трейд", ap.text.text())
        ap.q.setText("Кто дешевле всех?"); ap.question()
        self.assertIn("Нур Снаб", ap.answer.text())
        ap.ds.setCurrentIndex(2)  # другой набор данных
        self.assertEqual(win.result["dataset"], "Оборудование")

    def test_supplier_filters(self):
        win = self.login()
        win.goto(ui.P_SUP); sp = win.pages[ui.P_SUP]
        sp.search.setText("арка")
        self.assertEqual(sp.table.rowCount(), 1)
        sp.reset_filters()
        self.assertEqual(sp.table.rowCount(), 4)

    def test_email_dialog_validation(self):
        win = self.login()
        d = ui.EmailDialog(win)
        d.to.setText("bad"); d.send()
        self.assertTrue(d.err.isVisibleTo(d))
        d.to.setText("boss@mail.kz"); d.send()
        self.assertTrue(os.listdir(mailer.OUTBOX))

    def test_logout_returns_to_login(self):
        win = self.login()
        win.logout(confirm=False)
        self.assertIsNone(self.ctl.main)
        self.assertFalse(auth.session.active)
        self.assertEqual(self.ctl.auth_win.st.currentIndex(), self.ctl.auth_win.LOGIN)


if __name__ == "__main__":
    unittest.main(verbosity=2)
