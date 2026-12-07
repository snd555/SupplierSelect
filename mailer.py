"""Электронная почта: проверка адреса, настройки SMTP и отправка писем с вложениями.

Если SMTP не настроен, письмо сохраняется в папку outbox/ (файл .eml открывается почтовым клиентом).
Для Gmail: сервер smtp.gmail.com, порт 465, SSL, вместо пароля — «пароль приложения».
"""
import mimetypes
import os
import re
import smtplib
import ssl
from datetime import datetime
from email.message import EmailMessage
from email.utils import formatdate, make_msgid

import core

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
PHONE_RE = re.compile(r"^\+?[\d\s\-()]{7,20}$")
OUTBOX = os.path.join(core.BASE_DIR, "outbox")
KEYS = ["host", "port", "user", "password", "sender", "ssl"]


class MailError(Exception):
    """Ошибка отправки с сообщением для пользователя."""


def valid_email(email):
    return bool(EMAIL_RE.match((email or "").strip()))


def valid_phone(phone):
    return bool(PHONE_RE.match((phone or "").strip())) and sum(ch.isdigit() for ch in phone) >= 7


def get_settings():
    with core.db() as con:
        s = {r["key"]: r["value"] for r in con.execute("SELECT * FROM settings WHERE key LIKE 'smtp_%'")}
    out = {k: s.get("smtp_" + k, "") for k in KEYS}
    for k in KEYS:  # переменные окружения SMTP_HOST, SMTP_PASSWORD… имеют приоритет
        if os.environ.get("SMTP_" + k.upper()):
            out[k] = os.environ["SMTP_" + k.upper()]
    out["port"] = out["port"] or "465"
    out["ssl"] = out["ssl"] if out["ssl"] != "" else "1"
    return out


def save_settings(values):
    host = values.get("host", "").strip()
    if host:
        try:
            port = int(str(values.get("port", "")).strip())
            if not 1 <= port <= 65535:
                raise ValueError
        except ValueError:
            raise MailError("Порт SMTP должен быть числом от 1 до 65535.") from None
        if values.get("sender") and not valid_email(values["sender"]):
            raise MailError("Некорректный адрес отправителя.")
    with core.db() as con:
        for k in KEYS:
            con.execute("INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)", ("smtp_" + k, str(values.get(k, "")).strip()))


def configured():
    return bool(get_settings()["host"])


def _build(to, subject, body, attachments, sender):
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = sender, to, subject
    msg["Date"], msg["Message-ID"] = formatdate(localtime=True), make_msgid()
    msg.set_content(body)
    for path in attachments:
        ctype, _ = mimetypes.guess_type(path)
        maintype, subtype = (ctype or "application/octet-stream").split("/", 1)
        with open(path, "rb") as f:
            msg.add_attachment(f.read(), maintype=maintype, subtype=subtype, filename=os.path.basename(path))
    return msg


def send(to, subject, body, attachments=()):
    """Отправляет письмо. Возвращает {"mode": "smtp"|"file", "info": текст}. Ошибки → MailError."""
    to = (to or "").strip()
    if not valid_email(to):
        raise MailError("Некорректный адрес получателя.")
    for p in attachments:
        if not os.path.isfile(p):
            raise MailError(f"Файл вложения не найден: {p}")
    st = get_settings()
    sender = st["sender"] or st["user"] or "supplier-select@localhost"
    msg = _build(to, subject, body, attachments, sender)
    if not st["host"]:
        os.makedirs(OUTBOX, exist_ok=True)
        path = os.path.join(OUTBOX, f"{datetime.now():%Y%m%d_%H%M%S}_{re.sub(r'[^A-Za-z0-9._-]', '_', to)}.eml")
        with open(path, "wb") as f:
            f.write(bytes(msg))
        return {"mode": "file", "info": path}
    try:
        port = int(st["port"])
        if st["ssl"] == "1":
            server = smtplib.SMTP_SSL(st["host"], port, timeout=20, context=ssl.create_default_context())
        else:
            server = smtplib.SMTP(st["host"], port, timeout=20)
            server.starttls(context=ssl.create_default_context())
        with server:
            if st["user"]:
                server.login(st["user"], st["password"])
            server.send_message(msg)
    except smtplib.SMTPAuthenticationError:
        raise MailError("SMTP-сервер отклонил логин или пароль. Для Gmail нужен «пароль приложения».") from None
    except smtplib.SMTPRecipientsRefused:
        raise MailError("Сервер отклонил адрес получателя.") from None
    except (smtplib.SMTPException, OSError, ValueError) as e:
        raise MailError(f"Не удалось отправить письмо: {e}") from None
    return {"mode": "smtp", "info": f"Письмо отправлено на {to}"}
