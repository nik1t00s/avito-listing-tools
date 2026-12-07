#!/usr/bin/env python3
"""
Собирает цену/состояние/продавца по списку ссылок на Авито,
используя ТВОЙ уже открытый Chrome (через remote debugging port).

ПЕРЕД ЗАПУСКОМ (Windows) — точные команды в PS5_SETUP_WINDOWS.txt рядом.
Коротко:
1) pip install selenium
2) Полностью закрыть Chrome, запустить его заново с флагом --remote-debugging-port=9222
3) Зайти на avito.ru в этом Chrome как обычно
4) Файл links.txt должен лежать рядом со скриптом (уже прислан)
5) python scrape_avito.py

Результат: results.csv рядом со скриптом (дозаписывается построчно, так что
если прервёшь скрипт на середине — уже собранное не потеряется, просто
удали из links.txt то, что уже есть в results.csv, и запусти заново).

Если Авито покажет капчу "Доступ ограничен" — скрипт сам это заметит,
поставит скрипт на паузу и попросит тебя пройти капчу руками в открытом
окне Chrome, а потом просто нажать Enter в консоли, чтобы продолжить.
"""

import csv
import os
import re
import time

from selenium import webdriver
from selenium.webdriver.chrome.options import Options

INPUT_FILE = "links.txt"
OUTPUT_FILE = "results.csv"
DELAY = 2  # секунды: пауза после открытия вкладки, и ещё одна пауза после сохранения

EXTRACT_JS_RAW = """
(() => {
  const get = (m) => {
    const el = document.querySelector(`[data-marker="${m}"]`);
    return el ? el.innerText.replace(/\\s+/g,' ').trim() : null;
  };
  const title = get('item-view/title-info');
  const price = get('item-view/item-price');
  const params = get('item-view/item-params');
  const seller = get('item-view/seller-info');
  const badges = Array.from(document.querySelectorAll('[data-marker^="badge-title-"]')).map(e => e.innerText.trim());
  const trustPhrases = ['Надёжный продавец','Данные подтверждены','Реквизиты проверены','Документы проверены'];
  const trust = trustPhrases.filter(p => {
    const xr = document.evaluate(`//*[contains(text(), "${p}")]`, document, null, XPathResult.ANY_TYPE, null);
    return !!xr.iterateNext();
  });
  const bodyText = document.body.innerText;
  const removed = !price && (bodyText.includes('снято с публикации') || bodyText.includes('не найдено') || bodyText.includes('больше не актуально'));
  const captcha = document.title.includes('Доступ ограничен') || bodyText.includes('проблема с IP');
  return {title, price, params, seller, badges: badges.join(' | '), trust: trust.join(' | '), removed, captcha};
})()
"""

# ВАЖНО: "return" и выражение должны идти без переноса строки между ними,
# иначе JS автоматически подставит точку с запятой после return (ASI) и
# всегда будет возвращать undefined. Поэтому склеиваем через strip().
EXTRACT_JS = "return " + EXTRACT_JS_RAW.strip()


def load_links(path):
    urls = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            m = re.search(r"https://\S+", line)
            if m:
                urls.append(m.group(0))
    return urls


def already_done(path):
    done = set()
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                done.add(row["url"])
    return done


def ensure_csv_header(path):
    if not os.path.exists(path):
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["url", "title", "price", "params", "seller", "badges", "trust", "removed"])


def append_row(path, row):
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(row)


def connect_to_chrome():
    options = Options()
    options.debugger_address = "127.0.0.1:9222"
    driver = webdriver.Chrome(options=options)
    return driver


def main():
    urls = load_links(INPUT_FILE)
    done = already_done(OUTPUT_FILE)
    ensure_csv_header(OUTPUT_FILE)

    todo = [u for u in urls if u not in done]
    print(f"Всего ссылок: {len(urls)}, уже сделано: {len(done)}, осталось: {len(todo)}")

    driver = connect_to_chrome()

    processed = 0
    for i, url in enumerate(todo, 1):
        print(f"[{i}/{len(todo)}] {url}")
        try:
            driver.get(url)                      # открыли вкладку
            time.sleep(DELAY)                     # подождали 2 сек, пока страница прогрузится
            data = driver.execute_script(EXTRACT_JS)   # скопировали нужное
        except Exception as e:
            print(f"  ! Ошибка: {e}")
            time.sleep(DELAY)
            continue

        if data.get("captcha"):
            print("\n  !!! Авито показало капчу 'Доступ ограничен'.")
            print("  Пройди капчу в открытом окне Chrome вручную, затем нажми Enter здесь, чтобы продолжить...")
            input()
            try:
                driver.get(url)
                time.sleep(DELAY)
                data = driver.execute_script(EXTRACT_JS)
            except Exception as e:
                print(f"  ! Ошибка после капчи: {e}")
                continue

        append_row(OUTPUT_FILE, [                # вставили в файл
            url,
            data.get("title"),
            data.get("price"),
            data.get("params"),
            data.get("seller"),
            data.get("badges"),
            data.get("trust"),
            data.get("removed"),
        ])
        processed += 1
        print(f"  -> {data.get('price')} | {data.get('title')}")
        time.sleep(DELAY)                         # подождали ещё 2 сек перед следующей ссылкой

    print(f"\nГотово. Обработано за этот запуск: {processed}. Результаты в {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
