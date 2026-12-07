"""Логика: база данных SQLite, TOPSIS, AHP, статистика, сравнение, журнал действий и ИИ-советник."""
import json
import math
import os
import sqlite3
import urllib.request
from contextlib import contextmanager
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "suppliers.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS suppliers(
    id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
    category TEXT, contact TEXT, status TEXT DEFAULT 'Активен');
CREATE TABLE IF NOT EXISTS criteria(
    id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
    kind TEXT NOT NULL CHECK(kind IN ('cost','benefit')),
    weight REAL NOT NULL, description TEXT, unit TEXT);
CREATE TABLE IF NOT EXISTS datasets(
    id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS scores(
    dataset_id INTEGER, supplier_id INTEGER, criterion_id INTEGER, value REAL,
    PRIMARY KEY(dataset_id, supplier_id, criterion_id));
CREATE TABLE IF NOT EXISTS history(
    id INTEGER PRIMARY KEY AUTOINCREMENT, created TEXT, method TEXT,
    best TEXT, score REAL, dataset TEXT, ranking TEXT, ai_text TEXT);
CREATE TABLE IF NOT EXISTS users(
    id INTEGER PRIMARY KEY AUTOINCREMENT, full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE, pw_hash TEXT NOT NULL, salt TEXT NOT NULL,
    phone TEXT, organization TEXT, created TEXT);
CREATE TABLE IF NOT EXISTS reset_codes(
    email TEXT PRIMARY KEY COLLATE NOCASE, code_hash TEXT NOT NULL, salt TEXT NOT NULL,
    expires TEXT NOT NULL, attempts INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS actions(
    id INTEGER PRIMARY KEY AUTOINCREMENT, created TEXT, user TEXT, action TEXT, details TEXT);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
"""

SUPPLIERS = [
    ("Алма Трейд", "Продукты питания", "+7 701 111 22 33", "Активен"),
    ("Дала Фуд", "Продукты питания", "+7 702 222 33 44", "Активен"),
    ("Сары Арка", "Упаковка", "+7 705 333 44 55", "Активен"),
    ("Нур Снаб", "Оборудование", "+7 707 444 55 66", "На проверке"),
]
CRITERIA = [
    ("Цена", "cost", 0.35, "Стоимость партии товара", "тыс. тг"),
    ("Срок поставки", "cost", 0.30, "Дней до получения", "дн"),
    ("Качество", "benefit", 0.20, "Оценка от 1 до 10", "балл"),
    ("Надёжность", "benefit", 0.15, "Доля выполненных заказов", "%"),
]
DATASETS = {
    "Продукты для кафетерия": [(130, 3, 9, 96), (120, 4, 8, 92), (150, 6, 7, 85), (100, 8, 5, 78)],
    "Упаковка": [(80, 5, 7, 90), (95, 4, 8, 88), (70, 3, 8, 94), (60, 8, 6, 80)],
    "Оборудование": [(400, 14, 8, 90), (430, 10, 7, 86), (390, 12, 6, 82), (350, 9, 9, 95)],
}
STATUSES = ["Активен", "На проверке", "Неактивен"]

# Типы записей журнала действий
ACTION_TYPES = ["Вход", "Выход", "Регистрация", "Профиль", "Пароль", "Поставщики", "Критерии",
                "Оценки", "Расчёт", "История", "ИИ", "Отчёт", "E-mail", "Ошибка"]


class DbError(Exception):
    """Понятная пользователю ошибка базы данных."""


def connect():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con


@contextmanager
def db():
    """Соединение с автоматическим commit/rollback и переводом ошибок SQLite в DbError."""
    con = connect()
    try:
        yield con
        con.commit()
    except sqlite3.Error as e:
        con.rollback()
        raise DbError(f"Ошибка базы данных: {e}") from e
    finally:
        con.close()


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def init_db():
    with db() as con:
        con.executescript(SCHEMA)
        # миграция: у истории появилось поле «пользователь»
        cols = [r["name"] for r in con.execute("PRAGMA table_info(history)")]
        if "user" not in cols:
            con.execute("ALTER TABLE history ADD COLUMN user TEXT")
        if not con.execute("SELECT 1 FROM suppliers").fetchone():
            con.executemany("INSERT INTO suppliers(name,category,contact,status) VALUES(?,?,?,?)", SUPPLIERS)
            con.executemany("INSERT INTO criteria(name,kind,weight,description,unit) VALUES(?,?,?,?,?)", CRITERIA)
            for dname, rows in DATASETS.items():
                did = con.execute("INSERT INTO datasets(name) VALUES(?)", (dname,)).lastrowid
                for sid, row in enumerate(rows, 1):
                    for cid, v in enumerate(row, 1):
                        con.execute("INSERT INTO scores VALUES(?,?,?,?)", (did, sid, cid, v))
            hist = [
                ("2026-11-09 10:20", "Алма Трейд", 0.78, "Продукты для кафетерия"),
                ("2026-11-05 11:05", "Сары Арка", 0.69, "Упаковка"),
                ("2026-11-02 16:40", "Нур Снаб", 0.64, "Оборудование"),
            ]
            for created, best, sc, ds in hist:
                con.execute("INSERT INTO history(created,method,best,score,dataset,ranking,ai_text) VALUES(?,?,?,?,?,?,?)",
                            (created, "TOPSIS", best, sc, ds, json.dumps([[best, sc]], ensure_ascii=False), ""))


# ---------- журнал действий ----------
def log_action(user, action, details=""):
    """Записывает действие пользователя. Ошибка журнала не должна ломать основную операцию."""
    try:
        with db() as con:
            con.execute("INSERT INTO actions(created,user,action,details) VALUES(?,?,?,?)",
                        (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), user or "—", action, details))
    except DbError:
        pass


def query_actions(text="", action=None, user=None, limit=500):
    sql, args = "SELECT * FROM actions WHERE 1=1", []
    if action:
        sql += " AND action=?"; args.append(action)
    if user:
        sql += " AND user=?"; args.append(user)
    sql += " ORDER BY id DESC LIMIT ?"; args.append(limit)
    with db() as con:
        rows = [dict(r) for r in con.execute(sql, args)]
    t = text.strip().lower()
    if t:  # фильтр в Python: LIKE в SQLite не понимает регистр кириллицы
        rows = [r for r in rows if t in f"{r['user']} {r['action']} {r['details']}".lower()]
    return rows


# ---------- поиск, фильтрация и сортировка ----------
SUPPLIER_SORTS = {
    "По ID": (lambda s: s["id"], False),
    "Название А→Я": (lambda s: s["name"].lower(), False),
    "Название Я→А": (lambda s: s["name"].lower(), True),
    "По категории": (lambda s: (s["category"] or "").lower(), False),
    "По статусу": (lambda s: s["status"] or "", False),
}


def search_suppliers(text="", status=None, category=None, sort="По ID"):
    with db() as con:
        rows = [dict(r) for r in con.execute("SELECT * FROM suppliers")]
    t = text.strip().lower()
    if t:
        rows = [s for s in rows if t in (s["name"] or "").lower() or t in (s["category"] or "").lower()
                or t in (s["contact"] or "").lower()]
    if status:
        rows = [s for s in rows if s["status"] == status]
    if category:
        rows = [s for s in rows if s["category"] == category]
    key, rev = SUPPLIER_SORTS.get(sort, SUPPLIER_SORTS["По ID"])
    return sorted(rows, key=key, reverse=rev)


def categories():
    with db() as con:
        return [r[0] for r in con.execute(
            "SELECT DISTINCT category FROM suppliers WHERE category IS NOT NULL AND category<>'' ORDER BY category")]


def query_history(text="", dataset=None):
    with db() as con:
        rows = [dict(r) for r in con.execute("SELECT * FROM history ORDER BY created DESC")]
    t = text.strip().lower()
    if t:
        rows = [r for r in rows if t in f"{r['best']} {r['dataset']} {r['method']} {r['created']} {r.get('user') or ''}".lower()]
    if dataset:
        rows = [r for r in rows if r["dataset"] == dataset]
    return rows


# ---------- проверка данных ----------
def parse_number(text):
    """Строка → число. Пусто/не число → ValueError с понятным сообщением."""
    t = (text or "").strip().replace(",", ".").replace(" ", "")
    if not t:
        raise ValueError("пустое значение")
    try:
        v = float(t)
    except ValueError:
        raise ValueError(f"«{text}» не является числом") from None
    if math.isnan(v) or math.isinf(v):
        raise ValueError(f"«{text}» — недопустимое число")
    return v


def check_value(value, criterion):
    """Логическая проверка значения по критерию; возвращает текст ошибки или None."""
    unit = (criterion["unit"] or "").strip()
    if value < 0:
        return "значение не может быть отрицательным"
    if unit == "%" and value > 100:
        return "процент не может быть больше 100"
    if unit == "балл" and not 1 <= value <= 10:
        return "оценка должна быть от 1 до 10"
    if criterion["kind"] == "cost" and value == 0:
        return "для критерия-затраты значение 0 недопустимо"
    return None


def check_matrix(matrix, criteria):
    """Список ошибок вида (i, j, текст)."""
    errs = []
    for i, row in enumerate(matrix):
        for j, v in enumerate(row):
            e = check_value(v, criteria[j])
            if e:
                errs.append((i, j, e))
    return errs


# ---------- расчёты ----------
def topsis(matrix, weights, kinds):
    """matrix[i][j]; возвращает коэффициенты близости к идеалу."""
    m, n = len(matrix), len(weights)
    norms = [math.sqrt(sum(matrix[i][j] ** 2 for i in range(m))) or 1.0 for j in range(n)]
    v = [[matrix[i][j] / norms[j] * weights[j] for j in range(n)] for i in range(m)]
    best, worst = [], []
    for j in range(n):
        col = [v[i][j] for i in range(m)]
        if kinds[j] == "benefit":
            best.append(max(col)); worst.append(min(col))
        else:
            best.append(min(col)); worst.append(max(col))
    res = []
    for i in range(m):
        dp = math.sqrt(sum((v[i][j] - best[j]) ** 2 for j in range(n)))
        dm = math.sqrt(sum((v[i][j] - worst[j]) ** 2 for j in range(n)))
        res.append(dm / (dp + dm) if dp + dm else 0.0)
    return res


def ahp_weights(importance):
    """Матрица парных сравнений a_ij = w_i / w_j из оценок важности (1–9),
    веса — нормированное среднее геометрическое строк."""
    n = len(importance)
    gm = []
    for i in range(n):
        prod = 1.0
        for j in range(n):
            prod *= importance[i] / importance[j]
        gm.append(prod ** (1 / n))
    s = sum(gm)
    return [g / s for g in gm]


def run_calculation(dataset_id):
    with db() as con:
        sup = con.execute("SELECT * FROM suppliers ORDER BY id").fetchall()
        cri = con.execute("SELECT * FROM criteria ORDER BY id").fetchall()
        drow = con.execute("SELECT name FROM datasets WHERE id=?", (dataset_id,)).fetchone()
        if drow is None:
            raise DbError("Набор данных не найден.")
        matrix = []
        for s in sup:
            row = []
            for c in cri:
                r = con.execute("SELECT value FROM scores WHERE dataset_id=? AND supplier_id=? AND criterion_id=?",
                                (dataset_id, s["id"], c["id"])).fetchone()
                row.append(r["value"] if r and r["value"] is not None else 0.0)
            matrix.append(row)
    weights = [c["weight"] for c in cri]
    total = sum(weights) or 1.0
    weights = [w / total for w in weights]
    scores = topsis(matrix, weights, [c["kind"] for c in cri])
    ranking = sorted(
        [{"name": sup[i]["name"], "score": scores[i], "values": matrix[i]} for i in range(len(sup))],
        key=lambda r: -r["score"])
    return {"dataset": drow["name"], "dataset_id": dataset_id, "ranking": ranking,
            "criteria": [dict(c) for c in cri], "method": "TOPSIS", "created": now()}


def save_history(result, ai_text="", user=None):
    best = result["ranking"][0]
    with db() as con:
        con.execute("INSERT INTO history(created,method,best,score,dataset,ranking,ai_text,user) VALUES(?,?,?,?,?,?,?,?)",
                    (now(), "TOPSIS", best["name"], round(best["score"], 2),
                     result["dataset"], json.dumps(result["ranking"], ensure_ascii=False), ai_text, user))


# ---------- статистика и сравнение ----------
def statistics(result):
    """По каждому критерию: минимум, максимум, среднее, стандартное отклонение, лучший поставщик."""
    rank, out = result["ranking"], []
    for j, c in enumerate(result["criteria"]):
        vals = [r["values"][j] for r in rank]
        mean = sum(vals) / len(vals)
        std = math.sqrt(sum((v - mean) ** 2 for v in vals) / len(vals))
        best_val = min(vals) if c["kind"] == "cost" else max(vals)
        out.append({"criterion": c["name"], "unit": c["unit"] or "", "kind": c["kind"], "min": min(vals),
                    "max": max(vals), "mean": mean, "std": std,
                    "best": ", ".join(r["name"] for r in rank if r["values"][j] == best_val)})
    scores = [r["score"] for r in rank]
    summary = {"count": len(rank), "mean_score": sum(scores) / len(scores), "spread": max(scores) - min(scores)}
    return out, summary


def best_worst(result, j):
    """Лучшее и худшее значение по критерию j с учётом типа (cost/benefit)."""
    c = result["criteria"][j]
    vals = [r["values"][j] for r in result["ranking"]]
    return (min(vals), max(vals)) if c["kind"] == "cost" else (max(vals), min(vals))


def pair_compare(result, name_a, name_b):
    """Покритериальное сравнение двух поставщиков: [(критерий, a, b, победитель)], счёт."""
    by = {r["name"]: r for r in result["ranking"]}
    a, b = by[name_a], by[name_b]
    rows, wins = [], {name_a: 0, name_b: 0}
    for j, c in enumerate(result["criteria"]):
        va, vb = a["values"][j], b["values"][j]
        if va == vb:
            w = "Равны"
        elif (va < vb) == (c["kind"] == "cost"):
            w = name_a
        else:
            w = name_b
        if w in wins:
            wins[w] += 1
        rows.append((c, va, vb, w))
    return rows, wins


# ---------- ИИ-советник ----------
def local_advice(result):
    """Объяснение без внешнего сервиса: сравниваем лидера с остальными по критериям."""
    rank, cri = result["ranking"], result["criteria"]
    top = rank[0]
    strengths, risks = [], []
    for j, c in enumerate(cri):
        vals = [r["values"][j] for r in rank]
        best_val = min(vals) if c["kind"] == "cost" else max(vals)
        mine = top["values"][j]
        if mine == best_val:
            strengths.append(f"{c['name']}: {mine:g} {c['unit'] or ''} — лучший показатель среди всех (вес {c['weight']:.2f})")
        else:
            leader = next(r for r in rank if r["values"][j] == best_val)
            risks.append((c["name"], leader["name"]))
    if not strengths:
        strengths.append("лидер выигрывает за счёт сбалансированности показателей")
    text = (f"Рекомендуется выбрать «{top['name']}»: поставщик показывает лучший баланс критериев "
            f"(коэффициент близости {top['score']:.2f})")
    if len(rank) > 1:
        text += f", на втором месте «{rank[1]['name']}» ({rank[1]['score']:.2f})."
        if top["score"] - rank[1]["score"] < 0.05:
            text += " Отрыв лидера небольшой — стоит дополнительно сравнить двух первых поставщиков."
    risk = ("Существенных рисков по заданным критериям не выявлено."
            if not risks else "Слабые стороны: " + "; ".join(f"по критерию «{n}» лучше «{who}»" for n, who in risks) + ".")
    limits = ("ИИ опирается только на введённые оценки и веса критериев; не учитывает репутацию, "
              "условия договора и внешние факторы. Окончательное решение принимает человек.")
    return {"text": text, "basis": strengths, "risk": risk, "limits": limits, "source": "local"}


def _ask_claude(prompt, max_tokens=400):
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return None
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=json.dumps({"model": "claude-sonnet-5-5", "max_tokens": max_tokens,
                         "messages": [{"role": "user", "content": prompt}]}).encode(),
        headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read())["content"][0]["text"].strip()
    except Exception:
        return None  # остаёмся на локальном объяснении


def _payload(result):
    return json.dumps({"dataset": result["dataset"], "criteria": result["criteria"], "ranking": result["ranking"]},
                      ensure_ascii=False)


def ai_advice(result):
    """Если задан ANTHROPIC_API_KEY — спрашиваем Claude, иначе локальное объяснение."""
    base = local_advice(result)
    txt = _ask_claude("Ты аналитик закупок малого бизнеса. По результатам TOPSIS кратко (3–4 предложения, по-русски) "
                      "объясни выбор лучшего поставщика и назови один риск. Данные: " + _payload(result))
    if txt:
        base["text"], base["source"] = txt, "claude"
    return base


# Ключевые слова для «умного поиска»: вопрос → критерий
_KEYWORDS = {
    "цен": ["цен", "дешев", "дёшев", "дорог", "стоим", "эконом", "бюджет"],
    "срок": ["срок", "быстр", "скорост", "доставк", "долго", "дней"],
    "качеств": ["качеств", "лучш товар", "хорош"],
    "надёжн": ["надёжн", "надежн", "стабил", "довер", "выполн"],
}


def ai_answer(result, question):
    """Умный поиск: ответ на вопрос пользователя по данным расчёта.
    С ключом API отвечает Claude, без ключа — локальный разбор вопроса по ключевым словам."""
    q = (question or "").strip()
    if not q:
        raise ValueError("Введите вопрос.")
    txt = _ask_claude("Ты аналитик закупок. Ответь кратко (2–3 предложения, по-русски) на вопрос пользователя, "
                      f"опираясь только на данные. Вопрос: {q}\nДанные: " + _payload(result), 300)
    if txt:
        return txt
    ql = q.lower().replace("ё", "е")
    rank, cri = result["ranking"], result["criteria"]
    for j, c in enumerate(cri):
        cname = c["name"].lower().replace("ё", "е")
        words = [w.replace("ё", "е") for stem, ws in _KEYWORDS.items() if stem.replace("ё", "е") in cname for w in ws]
        if cname in ql or any(w in ql for w in words):
            best_val, worst_val = best_worst(result, j)
            best = [r["name"] for r in rank if r["values"][j] == best_val]
            worst = [r["name"] for r in rank if r["values"][j] == worst_val]
            unit = c["unit"] or ""
            return (f"По критерию «{c['name']}» лучший показатель у «{', '.join(best)}» ({best_val:g} {unit}), "
                    f"худший — у «{', '.join(worst)}» ({worst_val:g} {unit}). "
                    f"В общем рейтинге TOPSIS лидирует «{rank[0]['name']}» ({rank[0]['score']:.2f}).")
    if any(w in ql for w in ["риск", "слаб", "минус", "недостат"]):
        return local_advice(result)["risk"]
    if any(w in ql for w in ["худш", "последн", "аутсайдер"]):
        return f"Наименее подходящий вариант — «{rank[-1]['name']}» (коэффициент {rank[-1]['score']:.2f})."
    for r in rank:
        if r["name"].lower() in ql:
            pos = rank.index(r) + 1
            parts = [f"{c['name']}: {r['values'][j]:g} {c['unit'] or ''}".strip() for j, c in enumerate(cri)]
            return f"«{r['name']}» — {pos}-е место из {len(rank)} (коэффициент {r['score']:.2f}). " + "; ".join(parts) + "."
    return local_advice(result)["text"]
