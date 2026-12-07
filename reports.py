"""Формирование отчёта и экспорт результатов: PDF, HTML, CSV, JSON."""
import csv
import html
import json
import os
from datetime import datetime

import core

FORMATS = {".pdf": "PDF", ".html": "HTML", ".csv": "CSV (Excel)", ".json": "JSON"}
FILE_FILTER = "PDF (*.pdf);;HTML (*.html);;CSV для Excel (*.csv);;JSON (*.json)"


def prepare(result, advice=None, user=None):
    """Готовит все данные для экспорта в одном словаре."""
    stats, summary = core.statistics(result)
    adv = advice or core.local_advice(result)
    return {
        "title": "Отчёт о выборе поставщика",
        "created": datetime.now().strftime("%d.%m.%Y %H:%M"),
        "user": (user or {}).get("full_name", "") if isinstance(user, dict) else (user or ""),
        "method": result.get("method", "TOPSIS"),
        "dataset": result["dataset"],
        "criteria": result["criteria"],
        "ranking": result["ranking"],
        "stats": stats, "summary": summary,
        "advice": adv,
    }


def _esc(x):
    return html.escape(str(x))


def build_html(data):
    cri, rank = data["criteria"], data["ranking"]
    best = rank[0]
    head = "".join(f"<th>{_esc(c['name'])}{', ' + _esc(c['unit']) if c['unit'] else ''}</th>" for c in cri)
    rows = []
    for i, r in enumerate(rank, 1):
        vals = "".join(f"<td>{v:g}</td>" for v in r["values"])
        style = ' style="background:#dcfce7;font-weight:bold"' if i == 1 else ""
        rows.append(f"<tr{style}><td>{i}</td><td>{_esc(r['name'])}</td>{vals}<td>{r['score']:.3f}</td></tr>")
    bars = []
    for r in rank:
        pct = max(1, round(r["score"] * 100))
        color = "#16a34a" if r is best else "#2563eb"
        bars.append(f"<tr><td width='22%'>{_esc(r['name'])}</td><td width='70%'>"
                    f"<table width='100%' cellspacing='0' cellpadding='0'><tr>"
                    f"<td width='{pct}%' bgcolor='{color}' height='14'></td><td width='{100 - pct}%'></td></tr></table>"
                    f"</td><td>{r['score']:.2f}</td></tr>")
    crit_rows = "".join(
        f"<tr><td>{_esc(c['name'])}</td><td>{'минимизировать' if c['kind'] == 'cost' else 'максимизировать'}</td>"
        f"<td>{c['weight']:.2f}</td><td>{_esc(c['description'] or '')}</td></tr>" for c in cri)
    stat_rows = "".join(
        f"<tr><td>{_esc(s['criterion'])}</td><td>{s['min']:g}</td><td>{s['max']:g}</td><td>{s['mean']:.2f}</td>"
        f"<td>{s['std']:.2f}</td><td>{_esc(s['best'])}</td></tr>" for s in data["stats"])
    adv = data["advice"]
    basis = "".join(f"<li>{_esc(b)}</li>" for b in adv.get("basis", []))
    return f"""<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8"><title>{_esc(data['title'])}</title>
<style>
body{{font-family:'Segoe UI',Arial,sans-serif;color:#0f172a;margin:24px;font-size:10pt}}
h1{{font-size:18pt;margin:0 0 4px}} h2{{font-size:12pt;margin:18px 0 6px;color:#1e3a8a}}
.muted{{color:#64748b}} table.t{{border-collapse:collapse;width:100%}}
table.t th,table.t td{{border:1px solid #cbd5e1;padding:5px 7px;text-align:left}}
table.t th{{background:#f1f5f9}} .best{{background:#dcfce7;border:1px solid #86efac;padding:10px}}
.risk{{background:#fef9c3;border:1px solid #fde047;padding:8px}}
</style></head><body>
<h1>{_esc(data['title'])}</h1>
<p class="muted">Дата: {_esc(data['created'])} · Метод: {_esc(data['method'])} · Набор данных: «{_esc(data['dataset'])}»
{' · Сформировал: ' + _esc(data['user']) if data['user'] else ''}</p>
<div class="best"><b>Лучший вариант: {_esc(best['name'])}</b> — коэффициент близости к идеалу {best['score']:.3f}</div>
<h2>Критерии и веса</h2>
<table class="t"><tr><th>Критерий</th><th>Тип</th><th>Вес</th><th>Описание</th></tr>{crit_rows}</table>
<h2>Рейтинг поставщиков и исходные оценки</h2>
<table class="t"><tr><th>Место</th><th>Поставщик</th>{head}<th>Оценка TOPSIS</th></tr>{''.join(rows)}</table>
<h2>Диаграмма коэффициентов близости</h2>
<table width="100%" cellspacing="2">{''.join(bars)}</table>
<h2>Статистика по критериям</h2>
<table class="t"><tr><th>Критерий</th><th>Мин.</th><th>Макс.</th><th>Среднее</th><th>Ст. откл.</th><th>Лучший</th></tr>{stat_rows}</table>
<p class="muted">Средняя оценка: {data['summary']['mean_score']:.3f} · Разброс оценок: {data['summary']['spread']:.3f}</p>
<h2>Рекомендация ИИ-советника</h2>
<p>{_esc(adv['text'])}</p><ul>{basis}</ul>
<p class="risk">Риски: {_esc(adv['risk'])}</p>
<p class="muted">{_esc(adv.get('limits', ''))}</p>
</body></html>"""


def export(result, path, advice=None, user=None):
    """Сохраняет отчёт; формат определяется расширением файла. Возвращает путь."""
    ext = os.path.splitext(path)[1].lower()
    if ext not in FORMATS:
        raise ValueError("Поддерживаются форматы: " + ", ".join(FORMATS))
    data = prepare(result, advice, user)
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    if ext == ".html":
        with open(path, "w", encoding="utf-8") as f:
            f.write(build_html(data))
    elif ext == ".csv":
        with open(path, "w", encoding="utf-8-sig", newline="") as f:  # utf-8-sig + «;» — корректно для Excel
            w = csv.writer(f, delimiter=";")
            w.writerow([data["title"], data["created"], data["method"], data["dataset"]])
            w.writerow(["Место", "Поставщик"] + [c["name"] for c in data["criteria"]] + ["Оценка TOPSIS"])
            for i, r in enumerate(data["ranking"], 1):
                w.writerow([i, r["name"]] + [f"{v:g}" for v in r["values"]] + [f"{r['score']:.4f}".replace(".", ",")])
            w.writerow([])
            w.writerow(["Рекомендация", data["advice"]["text"]])
    elif ext == ".json":
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    else:  # .pdf через Qt — без дополнительных библиотек
        from PySide6.QtGui import QGuiApplication, QPageSize, QPdfWriter, QTextDocument
        if QGuiApplication.instance() is None:
            raise RuntimeError("Для PDF нужен запущенный интерфейс Qt.")
        writer = QPdfWriter(path)
        writer.setPageSize(QPageSize(QPageSize.A4))
        writer.setResolution(96)
        writer.setTitle(data["title"])
        doc = QTextDocument()
        doc.setHtml(build_html(data))
        doc.print_(writer)
    who = user.get("email") if isinstance(user, dict) else user
    core.log_action(who, "Отчёт", f"Экспорт {FORMATS[ext]}: {os.path.basename(path)}")
    return path
