# -*- coding: utf-8 -*-
"""Проверка среза позиций Search API перед любым отчётом (Poziccii_Search_API.md §12, ПРОЧТИ-МЕНЯ §23).

Запуск:  python check_slice.py <results/ДАТА.json> [<positions.py экземпляра>]

Проверяет:
  1. Полноту: done == total, pending пуст, ошибок <= 1 %, перенесённых (carriedFrom) нет.
  2. ГРУППИРОВКУ ПО ДОМЕНАМ: в реальной выдаче домен в ТОП-10 почти всегда 1 раз (редко 2).
     Если у заметной доли запросов один домен занимает 3+ мест ТОП-10 — срез снят в режиме
     GROUP_MODE_FLAT, позиции занижены, отчёт по нему делать НЕЛЬЗЯ.
  3. (если передан positions.py) что в коде стоит GROUP_MODE_DEEP.
Код выхода 0 — срез годен; 1 — НЕ годен (причины напечатаны).
"""
import collections
import json
import re
import sys

MAX_SHARE_DUP3 = 0.02   # допускается не более 2 % запросов, где домен занял 3+ мест ТОП-10


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    data = json.load(open(sys.argv[1], encoding="utf-8"))
    pos = data.get("positions", {})
    problems = []

    total, done = data.get("total", len(pos)), data.get("done", len(pos))
    pending = len(data.get("pending") or [])
    errors = sum(1 for v in pos.values() if "error" in v)
    carried = sum(1 for v in pos.values() if "carriedFrom" in v)
    print(f"срез {data.get('date')} · сайт {data.get('site')} · регион {data.get('region')}")
    print(f"  полнота: done {done} / total {total}, pending {pending}, ошибок {errors}, перенесённых {carried}")
    if done != total or pending:
        problems.append("срез неполный (done != total или есть pending) — дособрать collect'ом")
    if pos and errors / len(pos) > 0.01:
        problems.append(f"ошибок {errors} (> 1 %)")
    if carried:
        problems.append(f"{carried} позиций перенесены со старой даты (carriedFrom) — это не свежий замер")

    with_top = [v["top10"] for v in pos.values() if v.get("top10")]
    dup3 = 0
    worst = collections.Counter()
    for t in with_top:
        c = collections.Counter(re.sub(r"^(www\.|m\.)", "", d.lower()) for d in t)
        d, n = c.most_common(1)[0]
        if n >= 3:
            dup3 += 1
            worst[d] += 1
    share = dup3 / len(with_top) if with_top else 0
    print(f"  группировка: запросов, где один домен занял 3+ мест ТОП-10: {dup3} из {len(with_top)} ({share:.1%})")
    if worst:
        print("    чаще всего:", ", ".join(f"{d} ({n})" for d, n in worst.most_common(5)))
    if share > MAX_SHARE_DUP3:
        problems.append("выдача НЕ сгруппирована по доменам (похоже на GROUP_MODE_FLAT) — "
                        "позиции занижены, отчёт по срезу делать нельзя")

    if len(sys.argv) > 2:
        code = open(sys.argv[2], encoding="utf-8").read()
        modes = set(re.findall(r'GROUP_MODE_[A-Z]+', code))
        print(f"  режим в коде: {', '.join(sorted(modes)) or 'не найден'}")
        if "GROUP_MODE_FLAT" in re.findall(r'"groupMode":\s*"(GROUP_MODE_[A-Z]+)"', code) or \
           "GROUP_MODE_DEEP" not in modes:
            problems.append("в positions.py не GROUP_MODE_DEEP — исправить ДО следующего сбора")

    if problems:
        print("\nСРЕЗ НЕ ГОДЕН:")
        for p in problems:
            print("  -", p)
        sys.exit(1)
    print("\nСРЕЗ ГОДЕН")


if __name__ == "__main__":
    main()
