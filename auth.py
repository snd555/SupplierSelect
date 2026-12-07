"""Пользователи: регистрация, авторизация, профиль, восстановление пароля и сессия."""
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta

import core
import mailer

PBKDF2_ROUNDS = 200_000
CODE_TTL_MIN = 15
MAX_CODE_ATTEMPTS = 5
DEMO_EMAIL, DEMO_PASSWORD = "admin@supplier.kz", "admin123"


class AuthError(Exception):
    """Ошибка входа/регистрации с сообщением для пользователя."""


# ---------- пароли ----------
def hash_password(password, salt=None):
    """PBKDF2-SHA256 с солью: пароль в открытом виде в базе не хранится."""
    salt = salt or secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), PBKDF2_ROUNDS).hex()
    return h, salt


def verify_password(password, pw_hash, salt):
    return hmac.compare_digest(hash_password(password, salt)[0], pw_hash)


def check_password_rules(password, password2=None):
    if len(password) < 6:
        raise AuthError("Пароль должен содержать не менее 6 символов.")
    if not any(ch.isdigit() for ch in password) or not any(ch.isalpha() for ch in password):
        raise AuthError("Пароль должен содержать буквы и цифры.")
    if password2 is not None and password != password2:
        raise AuthError("Пароли не совпадают.")


def _user(row):
    if row is None:
        return None
    u = dict(row)
    u.pop("pw_hash", None); u.pop("salt", None)
    return u


def ensure_demo_user():
    with core.db() as con:
        if con.execute("SELECT 1 FROM users").fetchone():
            return
        h, s = hash_password(DEMO_PASSWORD)
        con.execute("INSERT INTO users(full_name,email,pw_hash,salt,phone,organization,created) VALUES(?,?,?,?,?,?,?)",
                    ("Администратор", DEMO_EMAIL, h, s, "", "Демо-компания", core.now()))


# ---------- регистрация и вход ----------
def register(full_name, email, password, password2):
    full_name, email = full_name.strip(), email.strip().lower()
    if not full_name or not email or not password:
        raise AuthError("Заполните все обязательные поля.")
    if len(full_name) < 3:
        raise AuthError("Укажите имя и фамилию полностью.")
    if not mailer.valid_email(email):
        raise AuthError("Некорректный адрес электронной почты.")
    check_password_rules(password, password2)
    with core.db() as con:
        if con.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
            raise AuthError("Пользователь с такой почтой уже зарегистрирован.")
        h, s = hash_password(password)
        uid = con.execute("INSERT INTO users(full_name,email,pw_hash,salt,phone,organization,created) "
                          "VALUES(?,?,?,?,?,?,?)", (full_name, email, h, s, "", "", core.now())).lastrowid
    core.log_action(email, "Регистрация", f"Новый пользователь: {full_name}")
    return get_user(uid)


def login(email, password):
    email = email.strip().lower()
    if not email or not password:
        raise AuthError("Введите почту и пароль.")
    with core.db() as con:
        row = con.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    if row is None:
        core.log_action(email, "Вход", "Неудачно: пользователь не зарегистрирован")
        raise AuthError("Пользователь с такой почтой не зарегистрирован.")
    if not verify_password(password, row["pw_hash"], row["salt"]):
        core.log_action(email, "Вход", "Неудачно: неверный пароль")
        raise AuthError("Неверный пароль.")
    session.start(_user(row))
    core.log_action(email, "Вход", "Успешный вход")
    return session.user


# ---------- профиль ----------
def get_user(uid):
    with core.db() as con:
        return _user(con.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone())


def update_profile(uid, full_name, email, phone="", organization=""):
    full_name, email = full_name.strip(), email.strip().lower()
    if not full_name or not email:
        raise AuthError("Имя и почта обязательны.")
    if not mailer.valid_email(email):
        raise AuthError("Некорректный адрес электронной почты.")
    phone = phone.strip()
    if phone and not mailer.valid_phone(phone):
        raise AuthError("Некорректный номер телефона.")
    with core.db() as con:
        if con.execute("SELECT 1 FROM users WHERE email=? AND id<>?", (email, uid)).fetchone():
            raise AuthError("Эта почта уже используется другим пользователем.")
        con.execute("UPDATE users SET full_name=?, email=?, phone=?, organization=? WHERE id=?",
                    (full_name, email, phone, organization.strip(), uid))
    user = get_user(uid)
    if session.user and session.user["id"] == uid:
        session.user = user
    core.log_action(email, "Профиль", "Данные профиля изменены")
    return user


def change_password(uid, old, new, new2):
    with core.db() as con:
        row = con.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        if row is None or not verify_password(old, row["pw_hash"], row["salt"]):
            raise AuthError("Текущий пароль указан неверно.")
        check_password_rules(new, new2)
        h, s = hash_password(new)
        con.execute("UPDATE users SET pw_hash=?, salt=? WHERE id=?", (h, s, uid))
    core.log_action(row["email"], "Пароль", "Пароль изменён в профиле")


# ---------- восстановление пароля ----------
def request_reset(email):
    """Генерирует 6-значный код, хранит его хэш и отправляет код на почту.
    Возвращает результат mailer.send (+ сам код, если SMTP не настроен — демо-режим)."""
    email = email.strip().lower()
    if not mailer.valid_email(email):
        raise AuthError("Некорректный адрес электронной почты.")
    with core.db() as con:
        if not con.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
            raise AuthError("Пользователь с такой почтой не зарегистрирован.")
        code = f"{secrets.randbelow(1_000_000):06d}"
        h, s = hash_password(code)
        expires = (datetime.now() + timedelta(minutes=CODE_TTL_MIN)).strftime("%Y-%m-%d %H:%M:%S")
        con.execute("INSERT OR REPLACE INTO reset_codes(email,code_hash,salt,expires,attempts) VALUES(?,?,?,?,0)",
                    (email, h, s, expires))
    body = (f"Здравствуйте!\n\nКод для восстановления пароля в Supplier Select: {code}\n"
            f"Код действует {CODE_TTL_MIN} минут. Если вы не запрашивали восстановление, просто проигнорируйте письмо.")
    res = mailer.send(email, "Код восстановления пароля — Supplier Select", body)
    if res["mode"] == "file":
        res["code"] = code
    core.log_action(email, "Пароль", "Запрошен код восстановления")
    return res


def verify_code(email, code):
    email = email.strip().lower()
    code = code.strip()
    with core.db() as con:
        row = con.execute("SELECT * FROM reset_codes WHERE email=?", (email,)).fetchone()
        if row is None:
            raise AuthError("Код не запрашивался. Нажмите «Отправить код».")
        if datetime.now() > datetime.strptime(row["expires"], "%Y-%m-%d %H:%M:%S"):
            raise AuthError("Срок действия кода истёк. Запросите новый код.")
        if row["attempts"] >= MAX_CODE_ATTEMPTS:
            raise AuthError("Слишком много попыток. Запросите новый код.")
        if not (code.isdigit() and len(code) == 6 and verify_password(code, row["code_hash"], row["salt"])):
            con.execute("UPDATE reset_codes SET attempts=attempts+1 WHERE email=?", (email,))
            left = MAX_CODE_ATTEMPTS - row["attempts"] - 1
            raise AuthError(f"Неверный код. Осталось попыток: {left}.")
    return True


def reset_password(email, code, new, new2):
    verify_code(email, code)
    check_password_rules(new, new2)
    email = email.strip().lower()
    h, s = hash_password(new)
    with core.db() as con:
        con.execute("UPDATE users SET pw_hash=?, salt=? WHERE email=?", (h, s, email))
        con.execute("DELETE FROM reset_codes WHERE email=?", (email,))
    core.log_action(email, "Пароль", "Пароль восстановлен по коду")


# ---------- сессия ----------
class Session:
    def __init__(self):
        self.user = None
        self.started = None

    def start(self, user):
        self.user, self.started = user, datetime.now()

    @property
    def active(self):
        return self.user is not None

    @property
    def email(self):
        return self.user["email"] if self.user else None

    def require(self):
        """Закрывает доступ к защищённым данным без входа."""
        if not self.active:
            raise AuthError("Требуется вход в систему.")
        return self.user

    def end(self):
        if self.user:
            core.log_action(self.user["email"], "Выход", "Сеанс завершён")
        self.user, self.started = None, None


session = Session()
