"""Выбор поставщика — десктопное приложение (PySide6) по макету Figma."""
import os
import sys
import tempfile
import traceback
from datetime import datetime

from PySide6.QtCore import QRectF, Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QIntValidator, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,
    QFileDialog, QFormLayout, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMainWindow,
    QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy, QSpinBox, QStackedWidget, QStyledItemDelegate, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget)

import auth
import core
import mailer
import reports

NAV = ["Главное меню", "Поставщики", "Критерии и веса", "Оценки", "Результат", "Сравнение",
       "ИИ-советник", "История решений", "Журнал действий", "Профиль"]
# индексы страниц в QStackedWidget
(P_HOME, P_SUP, P_CRI, P_SCORE, P_RES, P_CMP, P_AI, P_HIST, P_LOG, P_PROFILE, P_FORM) = range(11)
NAV_OF_PAGE = {P_FORM: P_SUP}
PALETTE = ["#2563eb", "#16a34a", "#f59e0b", "#dc2626", "#7c3aed", "#0891b2", "#db2777", "#65a30d"]

QSS = """
* { font-family: 'Inter','Segoe UI','Noto Sans','DejaVu Sans',sans-serif; font-size: 13px; color:#0f172a; }
#sidebar { background:#0f172a; }
#sidebar QLabel { color:#ffffff; }
#brand { font-size:16px; font-weight:700; }
#brandSub, #sideMuted { color:#94a3b8; font-size:11px; }
#sideUser { font-weight:600; }
QPushButton#nav { background:transparent; color:#cbd5e1; text-align:left; padding:8px 12px; border:none; border-radius:6px; }
QPushButton#nav:hover { background:#1e293b; }
QPushButton#nav:checked { background:#2563eb; color:#ffffff; font-weight:600; }
QPushButton#logout { background:transparent; color:#fca5a5; border:1px solid #7f1d1d; border-radius:6px; padding:7px 12px; text-align:left; }
QPushButton#logout:hover { background:#450a0a; }
#content, #page, #authBg { background:#f3f5fa; }
QScrollArea { border:none; background:#f3f5fa; }
#h1 { font-size:24px; font-weight:700; }
#h2 { font-size:18px; font-weight:700; }
#sub { color:#64748b; font-size:12px; }
QFrame#card { background:#ffffff; border:1px solid #e2e8f0; border-radius:8px; }
QFrame#card QLabel, QFrame#card QCheckBox { background:transparent; border:none; }
#statVal { font-size:22px; font-weight:700; }
#muted { color:#64748b; font-size:12px; }
#cardTitle { font-weight:700; font-size:13px; }
#err { color:#b91c1c; background:#fee2e2; border:1px solid #fca5a5; border-radius:5px; padding:6px 8px; }
#okmsg { color:#166534; background:#dcfce7; border:1px solid #86efac; border-radius:5px; padding:6px 8px; }
#answer { background:#eff6ff; border:1px solid #bfdbfe; border-radius:6px; padding:8px 10px; }
#avatar { background:#2563eb; color:white; font-size:22px; font-weight:700; border-radius:32px; }
QFrame#card QLabel#err { color:#b91c1c; background:#fee2e2; border:1px solid #fca5a5; border-radius:5px; padding:6px 8px; }
QFrame#card QLabel#okmsg { color:#166534; background:#dcfce7; border:1px solid #86efac; border-radius:5px; padding:6px 8px; }
QFrame#card QLabel#answer { background:#eff6ff; border:1px solid #bfdbfe; border-radius:6px; padding:8px 10px; }
QFrame#card QLabel#avatar { background:#2563eb; color:white; font-size:22px; font-weight:700; border-radius:32px; }
QPushButton#primary { background:#2563eb; color:white; border:none; border-radius:5px; padding:7px 14px; font-weight:600; }
QPushButton#primary:hover { background:#1d4ed8; }
QPushButton#primary:disabled { background:#93c5fd; }
QPushButton#ghost { background:white; color:#0f172a; border:1px solid #e2e8f0; border-radius:5px; padding:7px 14px; }
QPushButton#ghost:hover { background:#f1f5f9; }
QPushButton#danger { background:white; color:#dc2626; border:1px solid #fca5a5; border-radius:5px; padding:7px 14px; }
QPushButton#danger:hover { background:#fef2f2; }
QPushButton#link { background:transparent; color:#2563eb; border:none; padding:2px; }
QPushButton#link:hover { text-decoration:underline; }
QPushButton#chip { background:#f1f5f9; color:#334155; border:1px solid #e2e8f0; border-radius:12px; padding:4px 10px; font-size:12px; }
QPushButton#chip:hover { background:#e2e8f0; }
QTableWidget { background:white; border:1px solid #e2e8f0; border-radius:8px; gridline-color:transparent;
               alternate-background-color:white; selection-background-color:#eff6ff; selection-color:#0f172a; }
QTableWidget::item { padding:6px; border-bottom:1px solid #f1f5f9; }
QHeaderView::section { background:white; color:#64748b; border:none; border-bottom:1px solid #e2e8f0; padding:8px 6px;
                       font-size:11px; font-weight:600; }
QLineEdit, QComboBox, QDoubleSpinBox, QSpinBox, QPlainTextEdit { background:white; border:1px solid #cbd5e1; border-radius:5px; padding:6px 8px; }
QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus, QPlainTextEdit:focus { border:1px solid #2563eb; }
QLineEdit:read-only { background:#f8fafc; color:#334155; }
QDialog { background:#ffffff; }
"""


# ---------------- общие элементы ----------------
def label(text, name=None, wrap=False):
    w = QLabel(text)
    if name:
        w.setObjectName(name)
    w.setWordWrap(wrap)
    return w


def button(text, kind="ghost", slot=None):
    b = QPushButton(text)
    b.setObjectName(kind)
    b.setCursor(Qt.PointingHandCursor)
    if slot:
        b.clicked.connect(slot)
    return b


def card():
    f = QFrame()
    f.setObjectName("card")
    return f


def card_box(margins=14, spacing=8):
    c = card()
    v = QVBoxLayout(c)
    v.setContentsMargins(margins, margins, margins, margins)
    v.setSpacing(spacing)
    return c, v


class CellDelegate(QStyledItemDelegate):
    """Рисует фон ячейки (зелёный/красный), который таблица со стилем ::item иначе игнорирует."""
    def paint(self, painter, option, index):
        bg = index.data(Qt.BackgroundRole)
        if bg is not None:
            painter.fillRect(option.rect, bg)
        super().paint(painter, option, index)


def make_table(headers):
    t = QTableWidget(0, len(headers))
    t.setItemDelegate(CellDelegate(t))
    t.setHorizontalHeaderLabels(headers)
    t.verticalHeader().setVisible(False)
    t.setShowGrid(False)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setSelectionMode(QAbstractItemView.SingleSelection)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.verticalHeader().setDefaultSectionSize(38)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
    t.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    return t


def cell(text, bold=False, color=None, bg=None):
    it = QTableWidgetItem(str(text))
    if bold:
        f = it.font(); f.setBold(True); it.setFont(f)
    if color:
        it.setForeground(QColor(color))
    if bg:
        it.setBackground(QColor(bg))
    return it


def fit_height(table, extra=4):
    h = table.horizontalHeader().height() + sum(table.rowHeight(i) for i in range(table.rowCount())) + extra
    table.setFixedHeight(h)


def field(placeholder="", password=False):
    e = QLineEdit()
    e.setPlaceholderText(placeholder)
    if password:
        e.setEchoMode(QLineEdit.Password)
    return e


def info(parent, title, text):
    QMessageBox.information(parent, title, text)


def warn(parent, title, text):
    QMessageBox.warning(parent, title, text)


def ask(parent, title, text):
    return QMessageBox.question(parent, title, text) == QMessageBox.Yes


def open_file(path):
    QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.abspath(path)))


def fill_combo(combo, items, first=None):
    """Заполняет выпадающий список, сохраняя текущий выбор."""
    cur = combo.currentData()
    combo.blockSignals(True)
    combo.clear()
    if first:
        combo.addItem(first, None)
    for text, data in items:
        combo.addItem(text, data)
    i = combo.findData(cur)
    combo.setCurrentIndex(i if i >= 0 else 0)
    combo.blockSignals(False)


# ---------------- графики ----------------
class BarChart(QWidget):
    """Столбчатая диаграмма коэффициентов близости (0…1)."""
    def __init__(self):
        super().__init__()
        self.items = []
        self.setMinimumHeight(230)

    def set_data(self, items):
        self.items = items
        self.update()

    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        left, right, top, bottom = 34, 8, 14, 40
        cw, ch = w - left - right, h - top - bottom
        p.setPen(QColor("#94a3b8"))
        for k in range(5):  # сетка 0, 0.25 … 1
            y = top + ch - ch * k / 4
            p.setPen(QPen(QColor("#e2e8f0"), 1))
            p.drawLine(left, int(y), w - right, int(y))
            p.setPen(QColor("#64748b"))
            p.drawText(QRectF(0, y - 8, left - 6, 16), Qt.AlignRight | Qt.AlignVCenter, f"{k / 4:.2f}")
        n = len(self.items)
        if not n:
            return
        slot = cw / n
        bw = min(64, slot * 0.55)
        for i, (name, val) in enumerate(self.items):
            x = left + slot * i + (slot - bw) / 2
            bh = ch * max(0.0, min(1.0, val))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#16a34a" if i == 0 else "#2563eb"))
            p.drawRoundedRect(QRectF(x, top + ch - bh, bw, bh), 4, 4)
            p.setPen(QColor("#0f172a"))
            p.drawText(QRectF(x - 20, top + ch - bh - 16, bw + 40, 14), Qt.AlignCenter, f"{val:.2f}")
            p.setPen(QColor("#334155"))
            p.drawText(QRectF(left + slot * i, top + ch + 6, slot, 32), Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap, name)


class PieChart(QWidget):
    """Кольцевая диаграмма весов критериев."""
    def __init__(self):
        super().__init__()
        self.items = []
        self.setMinimumHeight(200)

    def set_data(self, items):
        self.items = items
        self.update()

    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        total = sum(v for _, v in self.items) or 1.0
        d = min(self.height() - 16, self.width() * 0.45)
        rect = QRectF(8, (self.height() - d) / 2, d, d)
        start = 90 * 16
        for i, (_, v) in enumerate(self.items):
            span = -int(round(360 * 16 * v / total))
            p.setPen(QPen(QColor("white"), 2))
            p.setBrush(QColor(PALETTE[i % len(PALETTE)]))
            p.drawPie(rect, start, span)
            start += span
        p.setPen(Qt.NoPen); p.setBrush(QColor("white"))
        p.drawEllipse(rect.center(), d * 0.3, d * 0.3)
        lx, ly = rect.right() + 18, rect.top() + 6
        for i, (name, v) in enumerate(self.items):
            p.setBrush(QColor(PALETTE[i % len(PALETTE)])); p.setPen(Qt.NoPen)
            p.drawRoundedRect(QRectF(lx, ly + i * 24 + 3, 12, 12), 3, 3)
            p.setPen(QColor("#0f172a"))
            p.drawText(QRectF(lx + 20, ly + i * 24, self.width() - lx - 20, 18), Qt.AlignVCenter,
                       f"{name} — {v / total * 100:.0f}%")


# ---------------- окно входа / регистрации ----------------
class AuthWindow(QWidget):
    LOGIN, REGISTER, FORGOT, CODE = range(4)

    def __init__(self, on_login):
        super().__init__()
        self.on_login = on_login
        self.setObjectName("authBg"); self.setAttribute(Qt.WA_StyledBackground, True)
        self.setWindowTitle("Supplier Select — вход в систему")
        self.resize(1100, 740)
        outer = QVBoxLayout(self); outer.addStretch(1)
        row = QHBoxLayout(); row.addStretch(1)
        box, v = card_box(28, 10); box.setFixedWidth(430)
        v.addWidget(label("Supplier Select", "h2"))
        v.addWidget(label("Система поддержки принятия решений для выбора поставщика", "muted", True))
        v.addSpacing(6)
        self.st = QStackedWidget()
        self.st.addWidget(self._login_page()); self.st.addWidget(self._register_page())
        self.st.addWidget(self._forgot_page()); self.st.addWidget(self._code_page())
        v.addWidget(self.st)
        row.addWidget(box); row.addStretch(1)
        outer.addLayout(row); outer.addStretch(1)
        foot = label("САиТПР · итоговый проект", "muted"); outer.addWidget(foot, alignment=Qt.AlignHCenter)

    def _page(self, title):
        w = QWidget(); v = QVBoxLayout(w); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(6)
        v.addWidget(label(title, "cardTitle"))
        err = label("", "err", True); err.hide()
        return w, v, err

    def _field(self, v, cap, w):
        v.addWidget(label(cap, "muted")); v.addWidget(w)
        return w

    def _login_page(self):
        w, v, self.l_err = self._page("Вход в систему")
        self.l_email = self._field(v, "Электронная почта", field("name@mail.kz"))
        self.l_pass = self._field(v, "Пароль", field("Пароль", True))
        self.l_pass.returnPressed.connect(self.do_login)
        self.l_show = QCheckBox("Показать пароль")
        self.l_show.toggled.connect(lambda on: self.l_pass.setEchoMode(QLineEdit.Normal if on else QLineEdit.Password))
        v.addWidget(self.l_show); v.addWidget(self.l_err)
        v.addWidget(button("Войти", "primary", self.do_login))
        links = QHBoxLayout()
        links.addWidget(button("Забыли пароль?", "link", lambda: self.show_page(self.FORGOT, self.l_email.text())))
        links.addStretch(1)
        links.addWidget(button("Регистрация", "link", lambda: self.show_page(self.REGISTER)))
        v.addLayout(links)
        v.addWidget(label(f"Демо-вход: {auth.DEMO_EMAIL} / {auth.DEMO_PASSWORD}", "muted"))
        v.addStretch(1)
        return w

    def _register_page(self):
        w, v, self.r_err = self._page("Регистрация пользователя")
        self.r_name = self._field(v, "Имя и фамилия *", field("Например: Сәндібек Саят"))
        self.r_email = self._field(v, "Электронная почта *", field("name@mail.kz"))
        self.r_pass = self._field(v, "Пароль *", field("Минимум 6 символов, буквы и цифры", True))
        self.r_pass2 = self._field(v, "Повторите пароль *", field("Повтор пароля", True))
        self.r_pass2.returnPressed.connect(self.do_register)
        v.addWidget(self.r_err)
        v.addWidget(button("Зарегистрироваться", "primary", self.do_register))
        v.addWidget(button("Уже есть аккаунт? Войти", "link", lambda: self.show_page(self.LOGIN)), alignment=Qt.AlignLeft)
        v.addStretch(1)
        return w

    def _forgot_page(self):
        w, v, self.f_err = self._page("Восстановление пароля")
        v.addWidget(label("Укажите почту, указанную при регистрации. Мы отправим на неё 6-значный код.", "muted", True))
        self.f_email = self._field(v, "Электронная почта", field("name@mail.kz"))
        self.f_email.returnPressed.connect(self.do_send_code)
        v.addWidget(self.f_err)
        v.addWidget(button("Отправить код", "primary", self.do_send_code))
        v.addWidget(button("Назад ко входу", "link", lambda: self.show_page(self.LOGIN)), alignment=Qt.AlignLeft)
        v.addStretch(1)
        return w

    def _code_page(self):
        w, v, self.c_err = self._page("Подтверждение кода")
        self.c_info = label("", "muted", True); v.addWidget(self.c_info)
        self.c_code = self._field(v, "Код из письма", field("000000"))
        self.c_code.setMaxLength(6); self.c_code.setValidator(QIntValidator(0, 999999))
        self.c_pass = self._field(v, "Новый пароль", field("Минимум 6 символов, буквы и цифры", True))
        self.c_pass2 = self._field(v, "Повторите новый пароль", field("Повтор пароля", True))
        v.addWidget(self.c_err)
        v.addWidget(button("Сохранить новый пароль", "primary", self.do_reset))
        links = QHBoxLayout()
        links.addWidget(button("Отправить код повторно", "link", self.do_send_code)); links.addStretch(1)
        links.addWidget(button("Назад ко входу", "link", lambda: self.show_page(self.LOGIN)))
        v.addLayout(links)
        v.addStretch(1)
        return w

    def show_page(self, idx, email=None):
        for e in (self.l_err, self.r_err, self.f_err, self.c_err):
            e.hide()
        if email is not None:
            {self.LOGIN: self.l_email, self.REGISTER: self.r_email, self.FORGOT: self.f_email}.get(idx, self.f_email).setText(email)
        self.st.setCurrentIndex(idx)
        for i in range(self.st.count()):  # высота карточки — по текущей странице
            pol = QSizePolicy.Preferred if i == idx else QSizePolicy.Ignored
            self.st.widget(i).setSizePolicy(pol, pol)
        self.st.adjustSize()

    def reset(self):
        for e in (self.l_email, self.l_pass, self.r_name, self.r_email, self.r_pass, self.r_pass2,
                  self.f_email, self.c_code, self.c_pass, self.c_pass2):
            e.clear()
        self.l_show.setChecked(False)
        self.show_page(self.LOGIN)

    @staticmethod
    def _error(lbl, e):
        lbl.setText(str(e)); lbl.show()

    def do_login(self):
        try:
            user = auth.login(self.l_email.text(), self.l_pass.text())
        except (auth.AuthError, core.DbError) as e:
            self._error(self.l_err, e); self.l_pass.selectAll(); self.l_pass.setFocus()
            return
        self.l_pass.clear()
        self.on_login(user)

    def do_register(self):
        try:
            user = auth.register(self.r_name.text(), self.r_email.text(), self.r_pass.text(), self.r_pass2.text())
        except (auth.AuthError, core.DbError) as e:
            self._error(self.r_err, e)
            return
        info(self, "Регистрация", f"Пользователь «{user['full_name']}» успешно зарегистрирован.\nВойдите в систему.")
        for e in (self.r_name, self.r_email, self.r_pass, self.r_pass2):
            e.clear()
        self.show_page(self.LOGIN, user["email"]); self.l_pass.setFocus()

    def do_send_code(self):
        email = self.f_email.text().strip()
        err = self.c_err if self.st.currentIndex() == self.CODE else self.f_err
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            res = auth.request_reset(email)
        except (auth.AuthError, mailer.MailError, core.DbError) as e:
            QApplication.restoreOverrideCursor()
            self._error(err, e)
            return
        QApplication.restoreOverrideCursor()
        if res["mode"] == "smtp":
            self.c_info.setText(f"Код отправлен на {email}. Он действует {auth.CODE_TTL_MIN} минут.")
        else:
            self.c_info.setText(f"Демо-режим: SMTP не настроен, письмо сохранено в папку outbox.\n"
                                f"Код для {email}: {res['code']} (действует {auth.CODE_TTL_MIN} мин.)")
        self.show_page(self.CODE); self.c_code.setFocus()

    def do_reset(self):
        email = self.f_email.text().strip()
        try:
            auth.reset_password(email, self.c_code.text(), self.c_pass.text(), self.c_pass2.text())
        except (auth.AuthError, core.DbError) as e:
            self._error(self.c_err, e)
            return
        info(self, "Пароль", "Пароль успешно изменён. Войдите с новым паролем.")
        for e in (self.c_code, self.c_pass, self.c_pass2):
            e.clear()
        self.show_page(self.LOGIN, email)


# ---------------- базовая страница ----------------
class Page(QWidget):
    """Страница: заголовок + подзаголовок + произвольное содержимое."""
    def __init__(self, title, subtitle):
        super().__init__()
        self.setObjectName("page"); self.setAttribute(Qt.WA_StyledBackground, True)
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(28, 24, 28, 24)
        self.lay.setSpacing(12)
        self.title = label(title, "h1")
        self.subtitle = label(subtitle, "sub", True)
        self.lay.addWidget(self.title)
        self.lay.addWidget(self.subtitle)
        self.lay.addSpacing(6)

    def finish(self):
        self.lay.addStretch(1)

    def refresh(self):
        pass


class DatasetCombo(QComboBox):
    """Выбор набора данных; при смене пересчитывает результат в главном окне."""
    def __init__(self, win, on_change):
        super().__init__()
        self.win, self.on_change = win, on_change
        self.setMinimumWidth(240)
        self.currentIndexChanged.connect(self._changed)

    def load(self):
        with core.db() as con:
            items = [(d["name"], d["id"]) for d in con.execute("SELECT * FROM datasets ORDER BY id")]
        self.blockSignals(True); self.clear()
        for t, d in items:
            self.addItem(t, d)
        res = self.win.result
        i = self.findText(res["dataset"]) if res else 0
        self.setCurrentIndex(max(i, 0)); self.blockSignals(False)

    def _changed(self):
        did = self.currentData()
        if did is None:
            return
        self.win.set_result(core.run_calculation(did))
        self.on_change()


# ---------------- 1. Главное меню ----------------
class HomePage(Page):
    def __init__(self, win):
        super().__init__("Выбор поставщика", "")
        self.win = win
        grid = QGridLayout(); grid.setSpacing(14)
        self.stat_vals = []
        for i, name in enumerate(["Поставщиков", "Критериев", "Расчётов", "Последний расчёт"]):
            c, v = card_box(14, 2)
            val = label("0", "statVal")
            v.addWidget(label(name, "muted")); v.addWidget(val)
            self.stat_vals.append(val); grid.addWidget(c, 0, i)
        self.lay.addLayout(grid)
        actions = [
            ("Новый расчёт", "Введите оценки поставщиков и получите рейтинг TOPSIS.", "Начать", "primary", P_SCORE),
            ("База поставщиков", "Добавляйте, ищите, фильтруйте, изменяйте и удаляйте записи.", "Открыть", "ghost", P_SUP),
            ("Сравнение вариантов", "Сравните поставщиков по каждому критерию и найдите лучший.", "Сравнить", "ghost", P_CMP),
            ("ИИ-советник", "Объяснение результата, оценка рисков и умный поиск по данным.", "Открыть", "ghost", P_AI),
            ("История решений", "Сохранённые расчёты, рекомендации ИИ и экспорт отчётов.", "Посмотреть", "ghost", P_HIST),
            ("Журнал действий", "Кто, когда и что делал в системе — с поиском и фильтрами.", "Открыть", "ghost", P_LOG),
        ]
        g2 = QGridLayout(); g2.setSpacing(14)
        for i, (t, d, b, kind, page) in enumerate(actions):
            c, v = card_box(14, 6)
            v.addWidget(label(t, "cardTitle")); v.addWidget(label(d, "muted", True))
            btn = button(b, kind, lambda _=False, p=page: win.goto(p)); btn.setFixedWidth(110)
            v.addWidget(btn, alignment=Qt.AlignLeft); v.addStretch(1)
            g2.addWidget(c, i // 3, i % 3)
        for col in range(3):
            g2.setColumnStretch(col, 1)
        self.lay.addLayout(g2)
        self.finish()

    def refresh(self):
        u = auth.session.user
        self.subtitle.setText(f"Здравствуйте, {u['full_name']}! Система поддержки принятия решений "
                              "для малого бизнеса (TOPSIS + ИИ)")
        with core.db() as con:
            n_s = con.execute("SELECT COUNT(*) FROM suppliers").fetchone()[0]
            n_c = con.execute("SELECT COUNT(*) FROM criteria").fetchone()[0]
            n_h = con.execute("SELECT COUNT(*) FROM history").fetchone()[0]
            last = con.execute("SELECT created FROM history ORDER BY created DESC LIMIT 1").fetchone()
        d = datetime.strptime(last[0][:10], "%Y-%m-%d").strftime("%d.%m.%Y") if last else "—"
        for w, v in zip(self.stat_vals, [n_s, n_c, n_h, d]):
            w.setText(str(v))


# ---------------- 2. Поставщики ----------------
class SuppliersPage(Page):
    def __init__(self, win):
        super().__init__("Поставщики", "Добавление, поиск, фильтрация, сортировка, изменение и удаление записей")
        self.win = win
        bar = QHBoxLayout()
        self.search = field("Поиск по названию, категории, контактам…")
        self.search.setMinimumWidth(240); self.search.textChanged.connect(self.refresh)
        self.f_status = QComboBox(); self.f_status.addItem("Все статусы", None)
        for s in core.STATUSES:
            self.f_status.addItem(s, s)
        self.f_cat = QComboBox(); self.f_cat.setMinimumWidth(170)
        self.sort = QComboBox(); self.sort.addItems(list(core.SUPPLIER_SORTS))
        for w in (self.f_status, self.f_cat, self.sort):
            w.currentIndexChanged.connect(self.refresh)
        bar.addWidget(self.search, 1); bar.addWidget(label("Статус:", "muted")); bar.addWidget(self.f_status)
        bar.addWidget(label("Категория:", "muted")); bar.addWidget(self.f_cat)
        bar.addWidget(label("Сортировка:", "muted")); bar.addWidget(self.sort)
        bar.addWidget(button("Сбросить", "ghost", self.reset_filters))
        self.lay.addLayout(bar)
        bar2 = QHBoxLayout()
        bar2.addWidget(button("+ Добавить", "primary", lambda: win.open_form(None)))
        bar2.addWidget(button("Изменить", "ghost", self.edit))
        bar2.addWidget(button("Удалить", "danger", self.delete)); bar2.addStretch(1)
        self.lay.addLayout(bar2)
        self.table = make_table(["ID", "Название", "Категория", "Контакты", "Статус"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.doubleClicked.connect(self.edit)
        self.table.setMinimumHeight(300)
        self.lay.addWidget(self.table, 1)
        self.footer = label("", "muted")
        self.lay.addWidget(self.footer)

    def reset_filters(self):
        for w in (self.search, self.f_status, self.f_cat, self.sort):
            w.blockSignals(True)
        self.search.clear(); self.f_status.setCurrentIndex(0); self.f_cat.setCurrentIndex(0); self.sort.setCurrentIndex(0)
        for w in (self.search, self.f_status, self.f_cat, self.sort):
            w.blockSignals(False)
        self.refresh()

    def refresh(self):
        fill_combo(self.f_cat, [(c, c) for c in core.categories()], "Все категории")
        rows = core.search_suppliers(self.search.text(), self.f_status.currentData(), self.f_cat.currentData(),
                                     self.sort.currentText())
        with core.db() as con:
            total = con.execute("SELECT COUNT(*) FROM suppliers").fetchone()[0]
        self.table.setRowCount(len(rows))
        colors = {"Активен": "#16a34a", "На проверке": "#d97706"}
        for r, s in enumerate(rows):
            self.table.setItem(r, 0, cell(s["id"]))
            self.table.setItem(r, 1, cell(s["name"], bold=True))
            self.table.setItem(r, 2, cell(s["category"] or ""))
            self.table.setItem(r, 3, cell(s["contact"] or ""))
            self.table.setItem(r, 4, cell(s["status"], color=colors.get(s["status"], "#dc2626")))
        self.footer.setText(f"Найдено: {len(rows)} из {total} · Все изменения сохраняются в базе данных")

    def selected_id(self):
        r = self.table.currentRow()
        return int(self.table.item(r, 0).text()) if r >= 0 and self.table.item(r, 0) else None

    def edit(self):
        sid = self.selected_id()
        if sid is None:
            info(self, "Поставщики", "Выберите поставщика в таблице.")
            return
        self.win.open_form(sid)

    def delete(self):
        sid = self.selected_id()
        if sid is None:
            info(self, "Поставщики", "Выберите поставщика в таблице.")
            return
        name = self.table.item(self.table.currentRow(), 1).text()
        if not ask(self, "Удаление", f"Удалить поставщика «{name}» и все его оценки?"):
            return
        with core.db() as con:
            con.execute("DELETE FROM scores WHERE supplier_id=?", (sid,))
            con.execute("DELETE FROM suppliers WHERE id=?", (sid,))
        core.log_action(auth.session.email, "Поставщики", f"Удалён: {name} (ID {sid})")
        self.win.result = None
        self.refresh()
        info(self, "Поставщики", f"Поставщик «{name}» удалён.")


# ---------------- Добавить / изменить поставщика ----------------
class FormPage(Page):
    def __init__(self, win):
        super().__init__("Добавить поставщика", "Заполните данные и нажмите «Сохранить». Поля со * обязательны")
        self.win = win
        self.sid = None
        c, f = card_box(18, 6); c.setFixedWidth(520)
        self.name = field("Название компании"); self.category = field("Например: Упаковка")
        self.contact = field("+7 7xx xxx xx xx или e-mail")
        self.status = QComboBox(); self.status.addItems(core.STATUSES)
        for cap, w in [("Название *", self.name), ("Категория", self.category), ("Контакты", self.contact), ("Статус", self.status)]:
            f.addWidget(label(cap, "muted")); f.addWidget(w)
        self.err = label("", "err", True); self.err.hide(); f.addWidget(self.err)
        row = QHBoxLayout()
        row.addWidget(button("Сохранить", "primary", self.save)); row.addWidget(button("Отмена", "ghost", lambda: win.goto(P_SUP)))
        row.addStretch(1); f.addSpacing(8); f.addLayout(row)
        self.lay.addWidget(c, alignment=Qt.AlignLeft)
        self.finish()

    def load(self, sid):
        self.sid = sid
        self.err.hide()
        if sid is None:
            self.title.setText("Добавить поставщика")
            for w in (self.name, self.category, self.contact):
                w.clear()
            self.status.setCurrentIndex(0)
            return
        self.title.setText("Изменить поставщика")
        with core.db() as con:
            s = con.execute("SELECT * FROM suppliers WHERE id=?", (sid,)).fetchone()
        self.name.setText(s["name"]); self.category.setText(s["category"] or ""); self.contact.setText(s["contact"] or "")
        self.status.setCurrentText(s["status"])

    def fail(self, text, widget=None):
        self.err.setText(text); self.err.show()
        if widget:
            widget.setFocus()

    def save(self):
        name, cat, contact = self.name.text().strip(), self.category.text().strip(), self.contact.text().strip()
        if not name:
            return self.fail("Название обязательно для заполнения.", self.name)
        if len(name) > 100:
            return self.fail("Название слишком длинное (максимум 100 символов).", self.name)
        if contact and not (mailer.valid_phone(contact) or mailer.valid_email(contact)):
            return self.fail("Контакты: укажите телефон (+7 7xx xxx xx xx) или e-mail.", self.contact)
        with core.db() as con:
            dup = con.execute("SELECT id FROM suppliers WHERE lower(name)=lower(?) AND id<>?",
                              (name, self.sid or -1)).fetchone()
            if dup:
                return self.fail("Поставщик с таким названием уже есть в базе.", self.name)
            vals = (name, cat, contact, self.status.currentText())
            if self.sid is None:
                con.execute("INSERT INTO suppliers(name,category,contact,status) VALUES(?,?,?,?)", vals)
            else:
                con.execute("UPDATE suppliers SET name=?,category=?,contact=?,status=? WHERE id=?", vals + (self.sid,))
        core.log_action(auth.session.email, "Поставщики", ("Добавлен: " if self.sid is None else "Изменён: ") + name)
        self.win.result = None
        info(self, "Поставщик", "Данные поставщика сохранены." + (
            "\nНе забудьте ввести его оценки на странице «Оценки»." if self.sid is None else ""))
        self.win.goto(P_SUP)


# ---------------- 3. Критерии и веса ----------------
class CriteriaDialog(QDialog):
    def __init__(self, parent, names):
        super().__init__(parent); self.setWindowTitle("Новый критерий")
        self.names = [n.lower() for n in names]
        f = QFormLayout(self)
        self.name = QLineEdit(); self.kind = QComboBox()
        self.kind.addItem("Минимизировать (cost)", "cost"); self.kind.addItem("Максимизировать (benefit)", "benefit")
        self.weight = QDoubleSpinBox(); self.weight.setDecimals(2); self.weight.setRange(0, 1); self.weight.setSingleStep(0.05)
        self.unit = QLineEdit(); self.unit.setPlaceholderText("напр. дн, %, балл")
        self.desc = QLineEdit()
        for cap, w in [("Название *", self.name), ("Тип", self.kind), ("Вес", self.weight), ("Ед. изм.", self.unit), ("Описание", self.desc)]:
            f.addRow(cap, w)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); f.addRow(bb)
        bb.accepted.connect(self.accept); bb.rejected.connect(self.reject)

    def accept(self):
        n = self.name.text().strip()
        if not n:
            warn(self, "Критерий", "Введите название критерия.")
            return
        if n.lower() in self.names:
            warn(self, "Критерий", "Критерий с таким названием уже существует.")
            return
        super().accept()


class AhpDialog(QDialog):
    def __init__(self, parent, names):
        super().__init__(parent); self.setWindowTitle("Расчёт весов (AHP)")
        f = QFormLayout(self)
        f.addRow(label("Оцените важность каждого критерия от 1 (мало) до 9 (очень важно):", "muted", True))
        self.spins = []
        for n in names:
            s = QSpinBox(); s.setRange(1, 9); s.setValue(5); self.spins.append(s); f.addRow(n, s)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); f.addRow(bb)
        bb.accepted.connect(self.accept); bb.rejected.connect(self.reject)

    def values(self):
        return [s.value() for s in self.spins]


class CriteriaPage(Page):
    def __init__(self, win):
        super().__init__("Критерии и веса", "Задайте важность критериев; сумма весов должна равняться 1.00. "
                                            "Вес меняется двойным щелчком по ячейке")
        self.win = win
        self.table = make_table(["Критерий", "Тип", "Вес", "Ед. изм.", "Описание"])
        self.table.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.SelectedClicked)
        self.table.itemChanged.connect(self.update_sum)
        self.lay.addWidget(self.table)
        self.banner = QLabel(); self.banner.setWordWrap(True)
        self.lay.addWidget(self.banner)
        row = QHBoxLayout()
        row.addWidget(button("+ Добавить критерий", "ghost", self.add))
        row.addWidget(button("Удалить критерий", "danger", self.remove))
        row.addWidget(button("Рассчитать веса (AHP)", "ghost", self.ahp))
        row.addWidget(button("Сохранить", "primary", self.save)); row.addStretch(1)
        self.lay.addLayout(row)
        self.lay.addStretch(1)
        self.ids = []

    def refresh(self):
        with core.db() as con:
            rows = con.execute("SELECT * FROM criteria ORDER BY id").fetchall()
        self.table.blockSignals(True)
        self.table.setRowCount(len(rows)); self.ids = [r["id"] for r in rows]
        ro = Qt.ItemIsEnabled | Qt.ItemIsSelectable
        for i, c in enumerate(rows):
            kind = "Минимизировать (cost)" if c["kind"] == "cost" else "Максимизировать (benefit)"
            for j, it in enumerate([cell(c["name"], bold=True), cell(kind), cell(f"{c['weight']:.2f}"),
                                    cell(c["unit"] or ""), cell(c["description"] or "")]):
                if j != 2:
                    it.setFlags(ro)
                self.table.setItem(i, j, it)
        self.table.blockSignals(False)
        fit_height(self.table)
        self.update_sum()

    def weights(self):
        """Веса из таблицы; некорректные значения → None."""
        out = []
        for i in range(self.table.rowCount()):
            try:
                v = core.parse_number(self.table.item(i, 2).text())
                out.append(v if 0 <= v <= 1 else None)
            except ValueError:
                out.append(None)
        return out

    def update_sum(self, *_):
        w = self.weights()
        bad = [self.table.item(i, 0).text() for i, v in enumerate(w) if v is None]
        s = sum(v for v in w if v is not None); ok = not bad and abs(s - 1.0) < 0.005
        if bad:
            text = f"Некорректный вес (нужно число от 0 до 1): {', '.join(bad)}"
        elif ok:
            text = f"Сумма весов: {s:.2f}   Проверка пройдена — можно запускать расчёт"
        else:
            text = f"Сумма весов: {s:.2f}   Сумма должна быть равна 1.00"
        self.banner.setText(text)
        self.banner.setObjectName("okmsg" if ok else "err")
        self.banner.style().unpolish(self.banner); self.banner.style().polish(self.banner)

    def save(self):
        w = self.weights()
        if None in w:
            warn(self, "Веса", "Есть некорректные значения весов. Введите числа от 0 до 1.")
            return
        if abs(sum(w) - 1.0) >= 0.005:
            warn(self, "Веса", "Сумма весов должна быть равна 1.00.")
            return
        with core.db() as con:
            for cid, v in zip(self.ids, w):
                con.execute("UPDATE criteria SET weight=? WHERE id=?", (v, cid))
        core.log_action(auth.session.email, "Критерии", "Веса сохранены: " + ", ".join(f"{v:.2f}" for v in w))
        self.win.result = None
        info(self, "Веса", "Веса сохранены.")

    def ahp(self):
        names = [self.table.item(i, 0).text() for i in range(self.table.rowCount())]
        if not names:
            return
        d = AhpDialog(self, names)
        if d.exec():
            w = core.ahp_weights(d.values())
            self.table.blockSignals(True)
            for i, v in enumerate(w):
                self.table.item(i, 2).setText(f"{v:.2f}")
            # поправка округления, чтобы сумма была ровно 1.00
            diff = round(1.0 - sum(round(v, 2) for v in w), 2)
            if diff:
                it = self.table.item(0, 2); it.setText(f"{float(it.text()) + diff:.2f}")
            self.table.blockSignals(False)
            self.update_sum()
            core.log_action(auth.session.email, "Критерии", "Веса рассчитаны методом AHP")

    def add(self):
        names = [self.table.item(i, 0).text() for i in range(self.table.rowCount())]
        d = CriteriaDialog(self, names)
        if d.exec():
            with core.db() as con:
                cid = con.execute("INSERT INTO criteria(name,kind,weight,description,unit) VALUES(?,?,?,?,?)",
                                  (d.name.text().strip(), d.kind.currentData(), d.weight.value(), d.desc.text().strip(),
                                   d.unit.text().strip())).lastrowid
                for ds in con.execute("SELECT id FROM datasets").fetchall():
                    for s in con.execute("SELECT id FROM suppliers").fetchall():
                        con.execute("INSERT OR IGNORE INTO scores VALUES(?,?,?,NULL)", (ds["id"], s["id"], cid))
            core.log_action(auth.session.email, "Критерии", f"Добавлен критерий: {d.name.text().strip()}")
            self.win.result = None
            self.refresh()
            info(self, "Критерий", "Критерий добавлен. Проверьте сумму весов и введите оценки по новому критерию.")

    def remove(self):
        r = self.table.currentRow()
        if r < 0:
            info(self, "Критерии", "Выберите критерий в таблице.")
            return
        if self.table.rowCount() <= 2:
            warn(self, "Критерии", "Для расчёта нужно минимум два критерия.")
            return
        name, cid = self.table.item(r, 0).text(), self.ids[r]
        if not ask(self, "Удаление", f"Удалить критерий «{name}» и все оценки по нему?"):
            return
        with core.db() as con:
            con.execute("DELETE FROM scores WHERE criterion_id=?", (cid,))
            con.execute("DELETE FROM criteria WHERE id=?", (cid,))
        core.log_action(auth.session.email, "Критерии", f"Удалён критерий: {name}")
        self.win.result = None
        self.refresh()


# ---------------- 4. Оценки ----------------
class ScoresPage(Page):
    def __init__(self, win):
        super().__init__("Оценки поставщиков", "Введите значения каждого поставщика по каждому критерию")
        self.win = win
        row = QHBoxLayout(); row.addWidget(label("Набор данных:", "muted"))
        self.combo = QComboBox(); self.combo.setMinimumWidth(240); self.combo.currentIndexChanged.connect(self.load_scores)
        row.addWidget(self.combo); row.addStretch(1); self.lay.addLayout(row)
        self.table = make_table([])
        self.table.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.SelectedClicked | QAbstractItemView.AnyKeyPressed)
        self.lay.addWidget(self.table)
        self.lay.addWidget(label("Допустимы только числа. Пустые, отрицательные и нелогичные значения (например, "
                                 "процент больше 100) подсвечиваются красным и блокируют расчёт.", "muted", True))
        row2 = QHBoxLayout()
        row2.addWidget(button("Сохранить оценки", "ghost", self.save))
        row2.addWidget(button("Рассчитать (TOPSIS)", "primary", self.calc)); row2.addStretch(1)
        self.lay.addLayout(row2); self.lay.addStretch(1)
        self.sup, self.cri = [], []

    def refresh(self):
        with core.db() as con:
            items = [(d["name"], d["id"]) for d in con.execute("SELECT * FROM datasets ORDER BY id")]
        fill_combo(self.combo, items)
        self.load_scores()

    def load_scores(self):
        did = self.combo.currentData()
        if did is None:
            return
        with core.db() as con:
            self.sup = con.execute("SELECT * FROM suppliers ORDER BY id").fetchall()
            self.cri = con.execute("SELECT * FROM criteria ORDER BY id").fetchall()
            t = self.table; t.clear()
            heads = ["Поставщик"] + [f"{c['name']}, {c['unit']} ({c['kind']})" if c["unit"] else f"{c['name']} ({c['kind']})" for c in self.cri]
            t.setColumnCount(len(heads)); t.setHorizontalHeaderLabels(heads); t.setRowCount(len(self.sup))
            for i, s in enumerate(self.sup):
                it = cell(s["name"], bold=True); it.setFlags(Qt.ItemIsEnabled); t.setItem(i, 0, it)
                for j, c in enumerate(self.cri, 1):
                    r = con.execute("SELECT value FROM scores WHERE dataset_id=? AND supplier_id=? AND criterion_id=?", (did, s["id"], c["id"])).fetchone()
                    t.setItem(i, j, cell("" if not r or r["value"] is None else f"{r['value']:g}"))
        fit_height(t)

    def collect(self):
        """Проверяет все ячейки, подсвечивает ошибки; возвращает матрицу или None."""
        data, errors = [], []
        for i in range(len(self.sup)):
            row = []
            for j in range(len(self.cri)):
                it = self.table.item(i, j + 1)
                it.setBackground(QColor("white"))
                try:
                    v = core.parse_number(it.text())
                    e = core.check_value(v, self.cri[j])
                except ValueError as ex:
                    v, e = 0.0, str(ex)
                if e:
                    it.setBackground(QColor("#fee2e2"))
                    errors.append(f"{self.sup[i]['name']} / {self.cri[j]['name']}: {e}")
                row.append(v)
            data.append(row)
        if errors:
            more = f"\n…и ещё {len(errors) - 6}" if len(errors) > 6 else ""
            warn(self, "Оценки", "Исправьте значения, выделенные красным:\n\n" + "\n".join(errors[:6]) + more)
            return None
        return data

    def save(self, silent=False):
        if not self.sup or not self.cri:
            warn(self, "Оценки", "Нет поставщиков или критериев.")
            return False
        data = self.collect()
        if data is None:
            return False
        did = self.combo.currentData()
        with core.db() as con:
            for i, s in enumerate(self.sup):
                for j, c in enumerate(self.cri):
                    con.execute("INSERT OR REPLACE INTO scores VALUES(?,?,?,?)", (did, s["id"], c["id"], data[i][j]))
        if silent is not True:
            core.log_action(auth.session.email, "Оценки", f"Сохранены оценки: {self.combo.currentText()}")
            info(self, "Оценки", "Оценки сохранены.")
        return True

    def calc(self):
        with core.db() as con:
            w = [r[0] for r in con.execute("SELECT weight FROM criteria ORDER BY id")]
        if abs(sum(w) - 1.0) >= 0.005:
            warn(self, "Расчёт", "Сумма весов критериев не равна 1.00. Исправьте веса на странице «Критерии и веса».")
            return
        if len(self.sup) < 2:
            warn(self, "Расчёт", "Нужно минимум два поставщика.")
            return
        if self.save(silent=True):
            res = core.run_calculation(self.combo.currentData())
            self.win.set_result(res)
            core.log_action(auth.session.email, "Расчёт",
                            f"TOPSIS · {res['dataset']} · лидер {res['ranking'][0]['name']} ({res['ranking'][0]['score']:.2f})")
            self.win.goto(P_RES)


# ---------------- 5. Результат ----------------
class ResultPage(Page):
    def __init__(self, win):
        super().__init__("Результат расчёта", "")
        self.win = win
        self.best = QFrame()
        self.best.setStyleSheet("QFrame{background:#dcfce7;border:1px solid #86efac;border-radius:8px;} QLabel{background:transparent;border:none;}")
        bl = QVBoxLayout(self.best); bl.setContentsMargins(14, 10, 14, 10); bl.setSpacing(2)
        self.best_name = label("", "h1"); self.best_name.setStyleSheet("font-size:18px;color:#166534;")
        self.best_note = label("", "muted", True)
        bl.addWidget(label("Лучший вариант", "muted")); bl.addWidget(self.best_name); bl.addWidget(self.best_note)
        self.lay.addWidget(self.best)
        g = QGridLayout(); g.setSpacing(14)
        c1, v1 = card_box(12); v1.addWidget(label("Рейтинг поставщиков", "cardTitle"))
        self.table = make_table(["Место", "Поставщик", "Оценка"]); v1.addWidget(self.table); v1.addStretch(1)
        c2, v2 = card_box(12); v2.addWidget(label("Диаграмма: коэффициент близости к идеалу", "cardTitle"))
        self.bars = BarChart(); v2.addWidget(self.bars)
        c3, v3 = card_box(12); v3.addWidget(label("Статистика по критериям", "cardTitle"))
        self.stats = make_table(["Критерий", "Мин.", "Макс.", "Среднее", "Ст. откл.", "Лучший"])
        for j in range(5):
            self.stats.horizontalHeader().setSectionResizeMode(j, QHeaderView.ResizeToContents)
        self.stats.setWordWrap(True)
        v3.addWidget(self.stats); self.summary = label("", "muted", True); v3.addWidget(self.summary); v3.addStretch(1)
        c4, v4 = card_box(12); v4.addWidget(label("Веса критериев", "cardTitle"))
        self.pie = PieChart(); v4.addWidget(self.pie)
        g.addWidget(c1, 0, 0); g.addWidget(c2, 0, 1); g.addWidget(c3, 1, 0); g.addWidget(c4, 1, 1)
        g.setColumnStretch(0, 1); g.setColumnStretch(1, 1)
        self.lay.addLayout(g)
        row = QHBoxLayout()
        row.addWidget(button("Сравнить варианты", "primary", lambda: win.goto(P_CMP)))
        row.addWidget(button("Спросить ИИ-советника", "ghost", lambda: win.goto(P_AI)))
        row.addWidget(button("Сохранить в историю", "ghost", self.save))
        row.addWidget(button("Экспорт отчёта", "ghost", win.export_report))
        row.addWidget(button("Отправить на e-mail", "ghost", win.send_report)); row.addStretch(1)
        self.lay.addLayout(row); self.lay.addStretch(1)

    def refresh(self):
        res = self.win.ensure_result()
        rank = res["ranking"]
        self.subtitle.setText(f"Метод: TOPSIS · поставщиков: {len(rank)} · критериев: {len(res['criteria'])} · набор «{res['dataset']}»")
        top = rank[0]
        self.best_name.setText(f"{top['name']} — {top['score']:.2f}")
        self.best_note.setText(core.local_advice(res)["text"])
        self.table.setRowCount(len(rank))
        for i, r in enumerate(rank):
            self.table.setItem(i, 0, cell(i + 1)); self.table.setItem(i, 1, cell(r["name"], bold=(i == 0)))
            self.table.setItem(i, 2, cell(f"{r['score']:.3f}", color="#16a34a" if i == 0 else None))
        fit_height(self.table)
        self.bars.set_data([(r["name"], r["score"]) for r in rank])
        self.pie.set_data([(c["name"], c["weight"]) for c in res["criteria"]])
        st, summ = core.statistics(res)
        self.stats.setRowCount(len(st))
        for i, s in enumerate(st):
            for j, v in enumerate([s["criterion"], f"{s['min']:g}", f"{s['max']:g}", f"{s['mean']:.2f}", f"{s['std']:.2f}", s["best"]]):
                self.stats.setItem(i, j, cell(v, bold=(j == 0)))
        fit_height(self.stats)
        self.summary.setText(f"Средняя оценка TOPSIS: {summ['mean_score']:.3f} · разброс оценок: {summ['spread']:.3f}")

    def save(self):
        res = self.win.ensure_result()
        if res.get("saved"):
            info(self, "История", "Этот результат уже сохранён.")
            return
        adv = self.win.advice["text"] if self.win.advice else ""
        core.save_history(res, adv, auth.session.email)
        res["saved"] = True
        core.log_action(auth.session.email, "История", f"Сохранён расчёт: {res['dataset']}")
        info(self, "История", "Результат сохранён в историю решений.")


# ---------------- 6. Сравнение вариантов ----------------
class ComparePage(Page):
    def __init__(self, win):
        super().__init__("Сравнение вариантов", "Сравнение поставщиков по каждому критерию; зелёным — лучшее значение, красным — худшее")
        self.win = win
        row = QHBoxLayout(); row.addWidget(label("Набор данных:", "muted"))
        self.ds = DatasetCombo(win, self.refresh); row.addWidget(self.ds); row.addStretch(1)
        self.lay.addLayout(row)
        self.banner = label("", "okmsg", True); self.lay.addWidget(self.banner)
        c1, v1 = card_box(12); v1.addWidget(label("Все поставщики по критериям", "cardTitle"))
        self.matrix = make_table([]); v1.addWidget(self.matrix)
        self.matrix.horizontalHeader().setMinimumSectionSize(120)
        self.lay.addWidget(c1)
        c2, v2 = card_box(12); v2.addWidget(label("Сравнить два варианта", "cardTitle"))
        pr = QHBoxLayout()
        self.a, self.b = QComboBox(), QComboBox()
        for c in (self.a, self.b):
            c.setMinimumWidth(200); c.currentIndexChanged.connect(self.compare_pair)
        pr.addWidget(self.a); pr.addWidget(label("и", "muted")); pr.addWidget(self.b); pr.addStretch(1)
        v2.addLayout(pr)
        self.pair = make_table(["Критерий", "Вариант A", "Вариант B", "Лучше"]); v2.addWidget(self.pair)
        self.pair_sum = label("", "answer", True); v2.addWidget(self.pair_sum)
        self.lay.addWidget(c2)
        self.finish()

    def refresh(self):
        res = self.win.ensure_result()
        self.ds.load()
        rank, cri = res["ranking"], res["criteria"]
        top = rank[0]
        self.banner.setText(f"Лучший вариант: «{top['name']}» (коэффициент близости {top['score']:.2f}). "
                            f"Набор «{res['dataset']}».")
        t = self.matrix
        t.clear(); t.setColumnCount(len(rank) + 1); t.setRowCount(len(cri) + 2)
        t.setHorizontalHeaderLabels(["Критерий"] + [r["name"] for r in rank])
        for j, c in enumerate(cri):
            best_v, worst_v = core.best_worst(res, j)
            arrow = "↓ меньше — лучше" if c["kind"] == "cost" else "↑ больше — лучше"
            t.setItem(j, 0, cell(f"{c['name']} ({arrow})", bold=True))
            for i, r in enumerate(rank, 1):
                v = r["values"][j]
                bg = "#dcfce7" if v == best_v else ("#fee2e2" if v == worst_v else None)
                t.setItem(j, i, cell(f"{v:g} {c['unit'] or ''}".strip(), bold=(v == best_v), bg=bg))
        n = len(cri)
        t.setItem(n, 0, cell("Оценка TOPSIS", bold=True)); t.setItem(n + 1, 0, cell("Место", bold=True))
        for i, r in enumerate(rank, 1):
            t.setItem(n, i, cell(f"{r['score']:.3f}", bold=(i == 1), bg="#dcfce7" if i == 1 else None))
            t.setItem(n + 1, i, cell(i, bold=(i == 1)))
        t.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        fit_height(t)
        names = [(r["name"], r["name"]) for r in rank]
        fill_combo(self.a, names); fill_combo(self.b, names)
        if self.a.currentIndex() == self.b.currentIndex() and self.b.count() > 1:
            self.b.blockSignals(True); self.b.setCurrentIndex(1 if self.a.currentIndex() == 0 else 0); self.b.blockSignals(False)
        self.compare_pair()

    def compare_pair(self):
        res = self.win.result
        a, b = self.a.currentData(), self.b.currentData()
        if not res or a is None or b is None:
            return
        self.pair.setHorizontalHeaderLabels(["Критерий", a, b, "Лучше"])
        if a == b:
            self.pair.setRowCount(0); fit_height(self.pair)
            self.pair_sum.setText("Выберите два разных варианта.")
            return
        rows, wins = core.pair_compare(res, a, b)
        self.pair.setRowCount(len(rows))
        for i, (c, va, vb, w) in enumerate(rows):
            u = c["unit"] or ""
            self.pair.setItem(i, 0, cell(c["name"], bold=True))
            self.pair.setItem(i, 1, cell(f"{va:g} {u}".strip(), bg="#dcfce7" if w == a else None))
            self.pair.setItem(i, 2, cell(f"{vb:g} {u}".strip(), bg="#dcfce7" if w == b else None))
            self.pair.setItem(i, 3, cell(w, bold=True))
        fit_height(self.pair)
        sc = {r["name"]: r["score"] for r in res["ranking"]}
        winner = a if sc[a] >= sc[b] else b
        self.pair_sum.setText(f"«{a}» лучше по {wins[a]} из {len(rows)} критериев, «{b}» — по {wins[b]}. "
                              f"С учётом весов (TOPSIS): {a} {sc[a]:.2f} против {b} {sc[b]:.2f} → "
                              f"предпочтительнее «{winner}».")


# ---------------- 7. ИИ-советник ----------------
class AiPage(Page):
    EXAMPLES = ["Кто дешевле всех?", "У кого лучшее качество?", "Кто доставит быстрее?", "Какие риски?"]

    def __init__(self, win):
        super().__init__("ИИ-советник", "Рекомендации и умный поиск на основе данных из базы и результата TOPSIS")
        self.win = win
        top = QHBoxLayout(); top.addWidget(label("Набор данных:", "muted"))
        self.ds = DatasetCombo(win, self.refresh); top.addWidget(self.ds); top.addStretch(1)
        self.lay.addLayout(top)
        row = QHBoxLayout(); row.setSpacing(14)
        left, ll = card_box(14, 6); left.setFixedWidth(260)
        ll.addWidget(label("Данные для анализа", "cardTitle"))
        self.data_lbl = label("", None, True); ll.addWidget(self.data_lbl)
        ll.addSpacing(6); ll.addWidget(button("Получить рекомендацию", "primary", self.ask))
        ll.addWidget(button("Сохранить в историю", "ghost", self.save))
        ll.addWidget(button("Экспорт отчёта", "ghost", win.export_report))
        ll.addWidget(button("Отправить на e-mail", "ghost", win.send_report)); ll.addStretch(1)
        right, self.rl = card_box(16, 8)
        self.rl.addWidget(label("Рекомендация ИИ", "cardTitle"))
        self.text = label("Нажмите «Получить рекомендацию».", None, True)
        self.basis_cap = label("На основании каких данных", "cardTitle"); self.basis = label("", "muted", True)
        self.risk = label("", None, True)
        self.risk.setStyleSheet("background:#fef9c3;border:1px solid #fde047;border-radius:6px;padding:8px 10px;color:#713f12;")
        self.limits = label("", "muted", True)
        self.disc = label("Ограничение: ИИ-советник не заменяет решение человека и может ошибаться. Проверяйте выводы.", "muted", True)
        for w in (self.text, self.basis_cap, self.basis, self.risk, self.limits, self.disc):
            self.rl.addWidget(w)
        self.rl.addStretch(1)
        row.addWidget(left); row.addWidget(right, 1)
        self.lay.addLayout(row)
        qc, qv = card_box(14, 8)
        qv.addWidget(label("Умный поиск: задайте вопрос по данным", "cardTitle"))
        qr = QHBoxLayout()
        self.q = field("Например: кто дешевле всех? у кого лучшее качество?")
        self.q.returnPressed.connect(self.question)
        qr.addWidget(self.q, 1); qr.addWidget(button("Спросить", "primary", self.question)); qv.addLayout(qr)
        chips = QHBoxLayout()
        for ex in self.EXAMPLES:
            chips.addWidget(button(ex, "chip", lambda _=False, t=ex: (self.q.setText(t), self.question())))
        chips.addStretch(1); qv.addLayout(chips)
        self.answer = label("", "answer", True); self.answer.hide(); qv.addWidget(self.answer)
        self.lay.addWidget(qc)
        self.finish()
        self.shown_for = None

    def refresh(self):
        res = self.win.ensure_result()
        self.ds.load()
        top = res["ranking"][0]
        src = "Claude (API)" if os.environ.get("ANTHROPIC_API_KEY") else "локальный анализ"
        self.data_lbl.setText(f"Поставщиков: {len(res['ranking'])}\nКритериев: {len(res['criteria'])}\nМетод: TOPSIS\n"
                              f"Лидер: {top['name']} ({top['score']:.2f})\nНабор: {res['dataset']}\nИсточник ИИ: {src}")
        if self.shown_for is not res:  # новый результат — прячем старую рекомендацию
            self.text.setText("Нажмите «Получить рекомендацию».")
            for w in (self.basis_cap, self.basis, self.risk, self.limits, self.disc, self.answer):
                w.hide()

    def ask(self):
        res = self.win.ensure_result()
        self.text.setText("Анализирую результат…"); QApplication.processEvents()
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            adv = core.ai_advice(res)
        finally:
            QApplication.restoreOverrideCursor()
        self.text.setText(adv["text"])
        self.basis.setText("\n".join("• " + b for b in adv["basis"]))
        self.risk.setText("Риски: " + adv["risk"])
        self.limits.setText("Ограничения анализа: " + adv["limits"])
        for w in (self.basis_cap, self.basis, self.risk, self.limits, self.disc):
            w.show()
        self.win.advice = adv
        self.shown_for = res
        core.log_action(auth.session.email, "ИИ", f"Рекомендация: {res['dataset']} → {res['ranking'][0]['name']}")

    def question(self):
        res = self.win.ensure_result()
        try:
            ans = core.ai_answer(res, self.q.text())
        except ValueError as e:
            warn(self, "ИИ-советник", str(e))
            return
        self.answer.setText(f"Вопрос: {self.q.text().strip()}\n\nОтвет: {ans}"); self.answer.show()
        self.shown_for = res
        core.log_action(auth.session.email, "ИИ", f"Вопрос: {self.q.text().strip()}")

    def save(self):
        if not self.win.advice:
            if not ask(self, "История", "Рекомендация ещё не получена. Получить её и сохранить вместе с расчётом?"):
                return
            self.ask()
        self.win.pages[P_RES].save()


# ---------------- 8. История решений ----------------
class HistoryPage(Page):
    def __init__(self, win):
        super().__init__("История решений", "Сохранённые расчёты и рекомендации ИИ · поиск и фильтр по набору данных")
        self.win = win
        bar = QHBoxLayout()
        self.search = field("Поиск по поставщику, набору, дате…"); self.search.textChanged.connect(self.refresh)
        self.f_ds = QComboBox(); self.f_ds.setMinimumWidth(220); self.f_ds.currentIndexChanged.connect(self.refresh)
        bar.addWidget(self.search, 1); bar.addWidget(label("Набор:", "muted")); bar.addWidget(self.f_ds)
        bar.addWidget(button("Сбросить", "ghost", lambda: (self.search.clear(), self.f_ds.setCurrentIndex(0))))
        self.lay.addLayout(bar)
        self.table = make_table(["Дата", "Метод", "Лучший поставщик", "Оценка", "Набор данных", "Пользователь"])
        self.table.doubleClicked.connect(self.open)
        self.lay.addWidget(self.table)
        row = QHBoxLayout()
        row.addWidget(button("Открыть", "primary", self.open))
        row.addWidget(button("Показать рекомендацию ИИ", "ghost", self.show_ai))
        row.addWidget(button("Экспорт отчёта", "ghost", self.export))
        row.addWidget(button("Удалить", "danger", self.delete)); row.addStretch(1)
        self.lay.addLayout(row)
        self.footer = label("", "muted"); self.lay.addWidget(self.footer)
        self.lay.addStretch(1)
        self.ids = []

    def refresh(self):
        with core.db() as con:
            names = [(r[0], r[0]) for r in con.execute("SELECT DISTINCT dataset FROM history ORDER BY dataset")]
        fill_combo(self.f_ds, names, "Все наборы")
        rows = core.query_history(self.search.text(), self.f_ds.currentData())
        self.ids = [r["id"] for r in rows]; self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            d = datetime.strptime(r["created"], "%Y-%m-%d %H:%M").strftime("%d.%m.%Y %H:%M")
            for j, v in enumerate([d, r["method"], r["best"], f"{r['score']:.2f}", r["dataset"], r.get("user") or "—"]):
                self.table.setItem(i, j, cell(v, bold=(j == 2)))
        fit_height(self.table)
        self.footer.setText(f"Записей: {len(rows)}")

    def current(self):
        r = self.table.currentRow()
        if r < 0:
            info(self, "История", "Выберите запись.")
            return None
        with core.db() as con:
            return con.execute("SELECT * FROM history WHERE id=?", (self.ids[r],)).fetchone()

    def load_result(self, row):
        import json
        rk = json.loads(row["ranking"])
        if rk and isinstance(rk[0], dict) and "values" in rk[0]:
            with core.db() as con:
                cri = [dict(c) for c in con.execute("SELECT * FROM criteria ORDER BY id")]
            if len(cri) == len(rk[0]["values"]):
                return {"dataset": row["dataset"], "ranking": rk, "criteria": cri, "method": row["method"], "saved": True}
        with core.db() as con:
            d = con.execute("SELECT id FROM datasets WHERE name=?", (row["dataset"],)).fetchone()
        info(self, "История", "Для этой записи нет детальных данных — выполняется новый расчёт по текущим оценкам.")
        return core.run_calculation(d["id"] if d else 1)

    def open(self):
        row = self.current()
        if not row:
            return
        self.win.set_result(self.load_result(row))
        if row["ai_text"]:
            self.win.advice = dict(core.local_advice(self.win.result), text=row["ai_text"])
        core.log_action(auth.session.email, "История", f"Открыт расчёт от {row['created']}")
        self.win.goto(P_RES)

    def export(self):
        row = self.current()
        if not row:
            return
        self.win.set_result(self.load_result(row))
        self.win.export_report()

    def show_ai(self):
        row = self.current()
        if not row:
            return
        info(self, "Рекомендация ИИ", row["ai_text"] or "Для этой записи рекомендация ИИ не сохранялась.")

    def delete(self):
        row = self.current()
        if not row or not ask(self, "Удаление", "Удалить запись из истории?"):
            return
        with core.db() as con:
            con.execute("DELETE FROM history WHERE id=?", (row["id"],))
        core.log_action(auth.session.email, "История", f"Удалена запись от {row['created']}")
        self.refresh()


# ---------------- 9. Журнал действий ----------------
class LogPage(Page):
    def __init__(self, win):
        super().__init__("Журнал действий", "История всех действий пользователей в системе: входы, изменения данных, расчёты, отчёты")
        self.win = win
        bar = QHBoxLayout()
        self.search = field("Поиск по пользователю, действию, деталям…"); self.search.textChanged.connect(self.refresh)
        self.f_act = QComboBox(); self.f_act.addItem("Все действия", None)
        for a in core.ACTION_TYPES:
            self.f_act.addItem(a, a)
        self.f_user = QComboBox(); self.f_user.addItems(["Все пользователи", "Только мои"])
        for w in (self.f_act, self.f_user):
            w.currentIndexChanged.connect(self.refresh)
        bar.addWidget(self.search, 1); bar.addWidget(self.f_act); bar.addWidget(self.f_user)
        bar.addWidget(button("Сбросить", "ghost", self.reset_filters))
        self.lay.addLayout(bar)
        self.table = make_table(["Дата и время", "Пользователь", "Действие", "Детали"])
        hh = self.table.horizontalHeader()
        for j in range(3):
            hh.setSectionResizeMode(j, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.verticalHeader().setDefaultSectionSize(32)
        self.table.setMinimumHeight(420)
        self.lay.addWidget(self.table, 1)
        self.footer = label("", "muted"); self.lay.addWidget(self.footer)

    def reset_filters(self):
        self.search.blockSignals(True); self.f_act.blockSignals(True); self.f_user.blockSignals(True)
        self.search.clear(); self.f_act.setCurrentIndex(0); self.f_user.setCurrentIndex(0)
        self.search.blockSignals(False); self.f_act.blockSignals(False); self.f_user.blockSignals(False)
        self.refresh()

    def refresh(self):
        user = auth.session.email if self.f_user.currentIndex() == 1 else None
        rows = core.query_actions(self.search.text(), self.f_act.currentData(), user)
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            d = datetime.strptime(r["created"], "%Y-%m-%d %H:%M:%S").strftime("%d.%m.%Y %H:%M:%S")
            bad = "Неудачно" in (r["details"] or "")
            for j, v in enumerate([d, r["user"], r["action"], r["details"] or ""]):
                self.table.setItem(i, j, cell(v, bold=(j == 2), color="#dc2626" if bad and j == 3 else None))
        self.footer.setText(f"Показано записей: {len(rows)} (последние 500)")


# ---------------- 10. Профиль ----------------
class PasswordDialog(QDialog):
    def __init__(self, parent, uid):
        super().__init__(parent); self.uid = uid
        self.setWindowTitle("Смена пароля"); self.setMinimumWidth(380)
        f = QFormLayout(self)
        self.old, self.new, self.new2 = field("", True), field("Минимум 6 символов, буквы и цифры", True), field("", True)
        f.addRow("Текущий пароль", self.old); f.addRow("Новый пароль", self.new); f.addRow("Повторите пароль", self.new2)
        self.err = label("", "err", True); self.err.hide(); f.addRow(self.err)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); f.addRow(bb)
        bb.accepted.connect(self.accept); bb.rejected.connect(self.reject)

    def accept(self):
        try:
            auth.change_password(self.uid, self.old.text(), self.new.text(), self.new2.text())
        except auth.AuthError as e:
            self.err.setText(str(e)); self.err.show()
            return
        super().accept()


class ProfilePage(Page):
    def __init__(self, win):
        super().__init__("Профиль", "Личные данные пользователя")
        self.win = win
        row = QHBoxLayout(); row.setSpacing(14)
        c, v = card_box(18, 8); c.setFixedWidth(560)
        head = QHBoxLayout()
        self.avatar = label("", "avatar"); self.avatar.setFixedSize(64, 64); self.avatar.setAlignment(Qt.AlignCenter)
        hv = QVBoxLayout(); self.p_name = label("", "h2"); self.p_mail = label("", "muted")
        hv.addWidget(self.p_name); hv.addWidget(self.p_mail)
        head.addWidget(self.avatar); head.addSpacing(10); head.addLayout(hv); head.addStretch(1)
        v.addLayout(head); v.addSpacing(6)
        self.fields = {}
        for key, cap in [("full_name", "Имя и фамилия"), ("email", "Электронная почта"), ("phone", "Телефон"),
                         ("organization", "Организация"), ("created", "Дата регистрации")]:
            v.addWidget(label(cap, "muted")); e = QLineEdit(); e.setReadOnly(True); v.addWidget(e); self.fields[key] = e
        self.err = label("", "err", True); self.err.hide(); v.addWidget(self.err)
        btns = QHBoxLayout()
        self.b_edit = button("Изменить профиль", "primary", self.edit_mode)
        self.b_save = button("Сохранить", "primary", self.save)
        self.b_cancel = button("Отмена", "ghost", self.refresh)
        self.b_pass = button("Сменить пароль", "ghost", self.change_password)
        for b in (self.b_edit, self.b_save, self.b_cancel, self.b_pass):
            btns.addWidget(b)
        btns.addStretch(1); v.addLayout(btns)
        row.addWidget(c, alignment=Qt.AlignTop)
        s, sv = card_box(18, 6); s.setFixedWidth(300)
        sv.addWidget(label("Активность", "cardTitle"))
        self.activity = label("", None, True); sv.addWidget(self.activity)
        sv.addSpacing(8)
        sv.addWidget(button("Мои действия в журнале", "ghost", self.my_log))
        sv.addWidget(button("Выйти из аккаунта", "danger", win.logout)); sv.addStretch(1)
        row.addWidget(s, alignment=Qt.AlignTop); row.addStretch(1)
        self.lay.addLayout(row)
        self.finish()

    def refresh(self):
        u = auth.get_user(auth.session.require()["id"])
        self.err.hide()
        initials = "".join(p[0] for p in u["full_name"].split()[:2]).upper()
        self.avatar.setText(initials); self.p_name.setText(u["full_name"]); self.p_mail.setText(u["email"])
        for k, e in self.fields.items():
            e.setText(u.get(k) or ""); e.setReadOnly(True)
        self.fields["created"].setText(datetime.strptime(u["created"], "%Y-%m-%d %H:%M").strftime("%d.%m.%Y %H:%M") if u["created"] else "—")
        self.b_edit.show(); self.b_pass.show(); self.b_save.hide(); self.b_cancel.hide()
        with core.db() as con:
            n_h = con.execute("SELECT COUNT(*) FROM history WHERE user=?", (u["email"],)).fetchone()[0]
            n_a = con.execute("SELECT COUNT(*) FROM actions WHERE user=?", (u["email"],)).fetchone()[0]
        started = auth.session.started.strftime("%d.%m.%Y %H:%M") if auth.session.started else "—"
        self.activity.setText(f"Сохранённых расчётов: {n_h}\nДействий в журнале: {n_a}\nТекущий сеанс начат: {started}")

    def edit_mode(self):
        for k in ("full_name", "email", "phone", "organization"):
            self.fields[k].setReadOnly(False)
        self.fields["full_name"].setFocus()
        self.b_edit.hide(); self.b_pass.hide(); self.b_save.show(); self.b_cancel.show()

    def save(self):
        f = self.fields
        try:
            auth.update_profile(auth.session.user["id"], f["full_name"].text(), f["email"].text(),
                                f["phone"].text(), f["organization"].text())
        except (auth.AuthError, core.DbError) as e:
            self.err.setText(str(e)); self.err.show()
            return
        self.win.update_user()
        self.refresh()
        info(self, "Профиль", "Данные профиля сохранены.")

    def change_password(self):
        if PasswordDialog(self, auth.session.user["id"]).exec():
            info(self, "Пароль", "Пароль успешно изменён.")

    def my_log(self):
        lp = self.win.pages[P_LOG]
        lp.f_user.setCurrentIndex(1)
        self.win.goto(P_LOG)


# ---------------- отправка отчёта на e-mail ----------------
class SmtpDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent); self.setWindowTitle("Настройки SMTP"); self.setMinimumWidth(440)
        st = mailer.get_settings()
        f = QFormLayout(self)
        f.addRow(label("Для Gmail: smtp.gmail.com, порт 465, SSL; вместо пароля — «пароль приложения» из настроек "
                       "аккаунта Google. Пустой сервер = письма сохраняются в папку outbox.", "muted", True))
        self.host, self.port, self.user = QLineEdit(st["host"]), QLineEdit(st["port"]), QLineEdit(st["user"])
        self.pw = QLineEdit(st["password"]); self.pw.setEchoMode(QLineEdit.Password)
        self.sender = QLineEdit(st["sender"]); self.ssl = QCheckBox("SSL (порт 465). Без галочки — STARTTLS (порт 587)")
        self.ssl.setChecked(st["ssl"] == "1")
        for cap, w in [("Сервер", self.host), ("Порт", self.port), ("Логин", self.user), ("Пароль", self.pw),
                       ("Отправитель", self.sender), ("", self.ssl)]:
            f.addRow(cap, w)
        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel); f.addRow(bb)
        bb.accepted.connect(self.accept); bb.rejected.connect(self.reject)

    def accept(self):
        try:
            mailer.save_settings({"host": self.host.text(), "port": self.port.text(), "user": self.user.text(),
                                  "password": self.pw.text(), "sender": self.sender.text(),
                                  "ssl": "1" if self.ssl.isChecked() else "0"})
        except mailer.MailError as e:
            warn(self, "SMTP", str(e))
            return
        core.log_action(auth.session.email, "E-mail", "Изменены настройки SMTP")
        super().accept()


class EmailDialog(QDialog):
    def __init__(self, win):
        super().__init__(win); self.win = win
        self.setWindowTitle("Отправить отчёт по электронной почте"); self.setMinimumWidth(500)
        res = win.ensure_result()
        v = QVBoxLayout(self); v.setSpacing(6)
        v.addWidget(label("Отправка отчёта", "h2"))
        self.to = field("name@mail.kz"); self.to.setText(auth.session.email or "")
        self.subject = QLineEdit(f"Отчёт о выборе поставщика — {res['dataset']}")
        self.fmt = QComboBox()
        for t, ext in [("PDF", ".pdf"), ("HTML", ".html"), ("CSV для Excel", ".csv")]:
            self.fmt.addItem(t, ext)
        self.body = QPlainTextEdit(
            f"Здравствуйте!\n\nНаправляю отчёт о выборе поставщика (набор «{res['dataset']}»).\n"
            f"Лучший вариант: {res['ranking'][0]['name']} ({res['ranking'][0]['score']:.2f}).\n\n"
            f"С уважением, {auth.session.user['full_name']}")
        self.body.setFixedHeight(120)
        for cap, w in [("Получатель *", self.to), ("Тема", self.subject), ("Формат вложения", self.fmt), ("Сообщение", self.body)]:
            v.addWidget(label(cap, "muted")); v.addWidget(w)
        self.status = label("", "muted", True); v.addWidget(self.status)
        self.err = label("", "err", True); self.err.hide(); v.addWidget(self.err)
        row = QHBoxLayout()
        row.addWidget(button("Настройки SMTP", "ghost", self.smtp)); row.addStretch(1)
        row.addWidget(button("Отмена", "ghost", self.reject))
        self.b_send = button("Отправить отчёт", "primary", self.send); row.addWidget(self.b_send)
        v.addLayout(row)
        self.update_status()

    def update_status(self):
        st = mailer.get_settings()
        self.status.setText(f"SMTP: {st['host']}:{st['port']}" if st["host"] else
                            "SMTP не настроен — письмо будет сохранено в папку outbox (демо-режим).")

    def smtp(self):
        if SmtpDialog(self).exec():
            self.update_status()

    def send(self):
        self.err.hide()
        to = self.to.text().strip()
        if not to:
            self.err.setText("Введите адрес получателя."); self.err.show(); self.to.setFocus()
            return
        if not mailer.valid_email(to):
            self.err.setText("Некорректный адрес электронной почты."); self.err.show(); self.to.setFocus()
            return
        res = self.win.ensure_result()
        tmp = tempfile.mkdtemp(prefix="supplier_")
        path = os.path.join(tmp, f"Отчёт_{res['dataset'].replace(' ', '_')}{self.fmt.currentData()}")
        self.b_send.setEnabled(False); QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            reports.export(res, path, self.win.advice, auth.session.user)
            out = mailer.send(to, self.subject.text().strip() or "Отчёт", self.body.toPlainText(), [path])
        except (mailer.MailError, OSError, RuntimeError) as e:
            QApplication.restoreOverrideCursor(); self.b_send.setEnabled(True)
            core.log_action(auth.session.email, "E-mail", f"Неудачно: {to} — {e}")
            self.err.setText(str(e)); self.err.show()
            return
        QApplication.restoreOverrideCursor(); self.b_send.setEnabled(True)
        core.log_action(auth.session.email, "E-mail", f"Отчёт отправлен: {to} ({self.fmt.currentText()})"
                        + (" — сохранён в outbox" if out["mode"] == "file" else ""))
        if out["mode"] == "smtp":
            info(self, "E-mail", f"Отчёт успешно отправлен на {to}.")
        else:
            if ask(self, "E-mail", "SMTP не настроен, поэтому письмо с отчётом сохранено в файл:\n"
                                   f"{out['info']}\n\nОткрыть папку outbox?"):
                open_file(os.path.dirname(out["info"]))
        self.accept()


# ---------------- главное окно ----------------
class MainWindow(QMainWindow):
    def __init__(self, on_logout):
        super().__init__()
        self.on_logout = on_logout
        self.setWindowTitle("Supplier Select — выбор поставщика")
        self.resize(1320, 840)
        self.result, self.advice, self._closing = None, None, False
        root = QWidget(); self.setCentralWidget(root)
        h = QHBoxLayout(root); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(0)
        side = QFrame(); side.setObjectName("sidebar"); side.setFixedWidth(230)
        sl = QVBoxLayout(side); sl.setContentsMargins(14, 20, 14, 14); sl.setSpacing(3)
        sl.addWidget(label("Supplier Select", "brand")); sl.addWidget(label("САиТПР · итоговый проект", "brandSub")); sl.addSpacing(12)
        self.nav_btns = []
        for i, name in enumerate(NAV):
            b = QPushButton(name); b.setObjectName("nav"); b.setCheckable(True); b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, i=i: self.goto(i)); sl.addWidget(b); self.nav_btns.append(b)
        sl.addStretch(1)
        self.side_user = label("", "sideUser", True); self.side_mail = label("", "sideMuted", True)
        sl.addWidget(self.side_user); sl.addWidget(self.side_mail); sl.addSpacing(6)
        sl.addWidget(button("⎋  Выйти", "logout", self.logout))
        self.stack = QStackedWidget(); self.stack.setObjectName("content")
        self.pages = [HomePage(self), SuppliersPage(self), CriteriaPage(self), ScoresPage(self), ResultPage(self),
                      ComparePage(self), AiPage(self), HistoryPage(self), LogPage(self), ProfilePage(self), FormPage(self)]
        for p in self.pages:
            sa = QScrollArea(); sa.setWidgetResizable(True); sa.setWidget(p); sa.setFrameShape(QFrame.NoFrame)
            self.stack.addWidget(sa)
        h.addWidget(side); h.addWidget(self.stack, 1)
        self.update_user()
        self.goto(P_HOME)

    def update_user(self):
        u = auth.session.user or {}
        self.side_user.setText(u.get("full_name", "")); self.side_mail.setText(u.get("email", ""))

    def goto(self, page):
        if not auth.session.active:  # защищённые страницы только после входа
            self.logout(confirm=False)
            return
        nav = NAV_OF_PAGE.get(page, page)
        for i, b in enumerate(self.nav_btns):
            b.setChecked(i == nav)
        self.pages[page].refresh()
        self.stack.setCurrentIndex(page)
        self.stack.currentWidget().verticalScrollBar().setValue(0)

    def open_form(self, sid):
        self.pages[P_FORM].load(sid)
        self.goto(P_FORM)

    def set_result(self, res):
        self.result, self.advice = res, None

    def ensure_result(self):
        if self.result is None:
            with core.db() as con:
                d = con.execute("SELECT id FROM datasets ORDER BY id LIMIT 1").fetchone()
            if d is None:
                raise core.DbError("В базе нет ни одного набора данных.")
            self.set_result(core.run_calculation(d["id"]))
        return self.result

    def export_report(self):
        res = self.ensure_result()
        default = os.path.join(os.path.expanduser("~"), "Documents",
                               f"Отчёт_{res['dataset'].replace(' ', '_')}_{datetime.now():%Y%m%d_%H%M}.pdf")
        path, flt = QFileDialog.getSaveFileName(self, "Сохранить отчёт", default, reports.FILE_FILTER)
        if not path:
            return
        if os.path.splitext(path)[1].lower() not in reports.FORMATS:
            path += "." + flt.split("*.")[-1].rstrip(")")
        try:
            reports.export(res, path, self.advice, auth.session.user)
        except (OSError, ValueError, RuntimeError) as e:
            QMessageBox.critical(self, "Экспорт", f"Не удалось сохранить отчёт:\n{e}")
            return
        if ask(self, "Экспорт", f"Отчёт сохранён:\n{path}\n\nОткрыть его сейчас?"):
            open_file(path)

    def send_report(self):
        EmailDialog(self).exec()

    def logout(self, confirm=True):
        if confirm and not ask(self, "Выход", "Завершить сеанс и выйти из аккаунта?"):
            return
        auth.session.end()
        self.result = self.advice = None
        self._closing = True
        self.close()
        self.on_logout()

    def closeEvent(self, e):
        if not self._closing and auth.session.active:
            auth.session.end()
        e.accept()


class Controller:
    """Переключает окно входа и главное окно (сессия пользователя)."""
    def __init__(self):
        self.auth_win = AuthWindow(self.on_login)
        self.main = None

    def start(self):
        self.auth_win.reset()
        self.auth_win.show(); self.auth_win.raise_(); self.auth_win.activateWindow()

    def on_login(self, user):
        self.auth_win.hide()
        self.main = MainWindow(self.on_logout)
        self.main.show()

    def on_logout(self):
        if self.main:
            self.main.deleteLater()
        self.main = None
        self.start()


def excepthook(etype, value, tb):
    """Любая необработанная ошибка (в т.ч. ошибка базы данных) — понятное сообщение вместо падения."""
    traceback.print_exception(etype, value, tb)
    title = "Ошибка базы данных" if issubclass(etype, core.DbError) else "Ошибка"
    core.log_action(auth.session.email, "Ошибка", f"{title}: {value}")
    if QApplication.instance():
        QMessageBox.critical(None, title, str(value) or etype.__name__)


def screenshots(app, ctl, out):
    """Режим проверки: сохранить скриншоты всех экранов (python app.py --shot папка)."""
    os.makedirs(out, exist_ok=True)
    a = ctl.auth_win
    for i, idx in enumerate([a.LOGIN, a.REGISTER, a.FORGOT], 1):
        a.show_page(idx); app.processEvents(); a.grab().save(os.path.join(out, f"0{i}_auth.png"))
    a.l_email.setText(auth.DEMO_EMAIL); a.l_pass.setText(auth.DEMO_PASSWORD); a.do_login(); app.processEvents()
    win = ctl.main
    names = ["home", "suppliers", "criteria", "scores", "result", "compare", "ai", "history", "log", "profile", "form"]
    for p, n in enumerate(names):
        if p == P_FORM:
            win.open_form(None)
        else:
            win.goto(p)
        if p == P_AI:
            win.pages[P_AI].ask(); win.pages[P_AI].q.setText("Кто дешевле всех?"); win.pages[P_AI].question()
        app.processEvents()
        win.grab().save(os.path.join(out, f"{p + 10}_{n}.png"))
        page = win.pages[p]
        if page.height() > win.height():  # полная страница целиком
            page.grab().save(os.path.join(out, f"{p + 10}_{n}_full.png"))
    d = EmailDialog(win); d.show(); app.processEvents(); d.grab().save(os.path.join(out, "30_email.png")); d.close()


def main():
    core.init_db()
    auth.ensure_demo_user()
    app = QApplication(sys.argv)
    app.setStyleSheet(QSS)
    sys.excepthook = excepthook
    ctl = Controller()
    ctl.start()
    if "--shot" in sys.argv:
        screenshots(app, ctl, sys.argv[sys.argv.index("--shot") + 1])
        return 0
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
