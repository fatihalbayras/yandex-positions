#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Пробный прогон перед массовым submit (Poziccii_Search_API.md §10.6, §12.3 п.2).

3 ключа async -> ждём готовности -> проверяем, что выдача СГРУППИРОВАНА ПО ДОМЕНАМ
(ни один домен не занимает 3+ мест ТОП-10) и что ответ полноценный (>= 50 групп).
Код выхода 1 -> workflow не запускает массовый submit (деньги не тратятся).
Стоимость: 3 async-запроса (~0,08 руб). Только в ночном окне.
"""
import base64
import collections
import re
import sys
import time

import positions

KEYS = ["аукционы японии", "авто из японии с аукциона", "японский аукцион автомобилей"]


def body(q):
    return {
        "query": {"searchType": "SEARCH_TYPE_RU", "queryText": q, "page": 0},
        "groupSpec": {"groupMode": "GROUP_MODE_DEEP", "groupsOnPage": positions.GROUPS_ON_PAGE,
                      "docsInGroup": 1},
        "region": positions.REGION, "folderId": positions.FOLDER_ID, "responseFormat": "FORMAT_XML",
    }


def main():
    ops = {}
    for q in KEYS:
        ops[q] = positions.api("/v2/web/searchAsync", body(q), retries=8)["id"]
        time.sleep(1.1)
    print(f"пробный прогон: отправлено {len(ops)} ключей, жду готовности", flush=True)
    done, bad = {}, []
    deadline = time.time() + 15 * 60
    while len(done) < len(ops) and time.time() < deadline:
        time.sleep(30)
        for q, op in ops.items():
            if q in done:
                continue
            st = positions.api_op(op, retries=3)
            if st.get("done"):
                done[q] = st
    if len(done) < len(ops):
        print(f"НЕ ГОТОВО за 15 мин: {len(done)}/{len(ops)} — массовый submit не запускаю")
        sys.exit(1)
    for q, st in done.items():
        if "response" not in st:
            bad.append(f"{q}: операция без ответа {str(st.get('error'))[:150]}")
            continue
        raw = base64.b64decode(st["response"]["rawData"]).decode("utf-8", "replace")
        docs, our = positions.parse_serp(raw)
        top = [re.sub(r"^(www\.|m\.)", "", d["domain"].lower()) for d in docs[:10]]
        dom, rep = collections.Counter(top).most_common(1)[0] if top else ("-", 0)
        print(f"  {q!r}: групп {len(docs)}, наш сайт {our['position'] if our else 'вне ТОП-100'}, "
              f"макс. повтор домена в ТОП-10: {dom} x{rep}; ТОП-5: {top[:5]}", flush=True)
        if len(docs) < 50:
            bad.append(f"{q}: всего {len(docs)} групп (<50)")
        if rep >= 3:
            bad.append(f"{q}: домен {dom} занимает {rep} мест ТОП-10 — выдача не сгруппирована")
    if bad:
        print("ПРОБНЫЙ ПРОГОН НЕ ПРОЙДЕН — массовый submit не запускаю:")
        for b in bad:
            print("  -", b)
        sys.exit(1)
    print("ПРОБНЫЙ ПРОГОН ПРОЙДЕН — выдача сгруппирована по доменам, запускаю массовый submit")


if __name__ == "__main__":
    main()
