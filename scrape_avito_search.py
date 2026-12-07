#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Второй скрипт: не открывает ОТДЕЛЬНЫЕ объявления, а проходит по страницам
ПОИСКОВОЙ ВЫДАЧИ (той, что со списком карточек и фильтрами слева) и
собирает оттуда ссылки на все объявления + их заголовки.

Работает через ТВОЙ уже открытый Chrome (тот же debug-порт 9222, что и в
первом скрипте) — ничего нового ставить не надо, selenium уже установлен.

КАК ПОЛЬЗОВАТЬСЯ
-----------------
1) Chrome должен быть уже запущен с --remote-debugging-port=9222
   (как в первом скрипте, см. PS5_SETUP_WINDOWS.txt).
2) Открой на Авито страницу поиска с нужными фильтрами (модель, цена,
   состояние и т.д.) — ту самую, где отображается список карточек.
3) Скопируй ссылку из адресной строки и вставь её сюда, в SEARCH_URL
   (просто замени значение между кавычками).
4) python scrape_avito_search.py

РЕЗУЛЬТАТ: search_links.csv рядом со скриптом — колонки url, title, page.
Дозаписывается по ходу, так что прервать (Ctrl+C) и запустить заново
безопасно — скрипт продолжит со следующей непройденной страницы
(смотрит на файл last_page.txt).

ВАЖНО: между переходами со страницы на страницу пауза 10 секунд
(PAGE_DELAY ниже) — специально с запасом, чтобы не провоцировать Авито
на капчу так же, как это было при переборе отдельных объявлений.

Если Авито покажет капчу "Доступ ограничен" — скрипт остановится,
попросит пройти капчу руками в открытом окне Chrome и нажать Enter
здесь, чтобы продолжить с той же страницы.
"""

import csv
import os
import re
import time
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

from selenium import webdriver
from selenium.webdriver.chrome.options import Options

# ==== НАСТРОЙКИ — поправь под себя ====

# Вставь сюда ссылку на страницу поиска (со всеми фильтрами, которые
# уже выставил — модель, цена, состояние и т.п.)
SEARCH_URL = "https://www.avito.ru/"

OUTPUT_FILE = "search_links.csv"
PROGRESS_FILE = "last_page.txt"

PAGE_DELAY = 10        # секунды между переходами со страницы на страницу (как просил)
LOAD_WAIT = 3          # секунды на прогрузку страницы перед тем, как собирать ссылки
MAX_PAGES = 60          # предохранитель на всякий случай
EMPTY_PAGES_TO_STOP = 2 # если подряд столько страниц без единой ссылки — считаем, что выдача кончилась


EXTRACT_JS_RAW = """
(() => {
  const results = [];
  const seen = new Set();

  // Способ 1: если у Авито карточки помечены data-marker="item-title"
  document.querySelectorAll('[data-marker="item-title"]').forEach(el => {
    const href = el.href || (el.closest('a') && el.closest('a').href);
    if (href && !seen.has(href)) {
      seen.add(href);
      results.push({url: href, title: el.innerText.trim()});
    }
  });

  // Способ 2 (запасной): просто ищем все ссылки, похожие по виду на
  // ссылку на объявление (заканчиваются на _<много цифр>), даже если
  // способ 1 ничего не нашёл (вдруг Авито поменяли разметку).
  if (results.length === 0) {
    document.querySelectorAll('a[href]').forEach(a => {
      const href = a.href;
      if (/^https:\\/\\/www\\.avito\\.ru\\/[a-z0-9_-]+\\/[^"?]+_\\d{6,}/i.test(href) && !seen.has(href)) {
        seen.add(href);
        results.push({url: href, title: a.innerText.trim() || null});
      }
    });
  }

  const bodyText = document.body.innerText;
  const captcha = document.title.includes('Доступ ограничен') || bodyText.includes('проблема с IP');
  const notFound = bodyText.includes('Ничего не найдено') || bodyText.includes('не найдено объявлений');

  return {items: results, captcha, notFound};
})()
"""
EXTRACT_JS = "return " + EXTRACT_JS_RAW.strip()


def set_page_param(url, page):
    """Возвращает ту же ссылку, но с параметром p=<page> (страница выдачи)."""
    parts = urlsplit(url)
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    if page <= 1:
        query.pop("p", None)
    else:
        query["p"] = str(page)
    new_query = urlencode(query)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, new_query, parts.fragment))


def load_seen_urls(path):
    seen = set()
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                seen.add(row["url"])
    return seen


def ensure_csv_header(path):
    if not os.path.exists(path):
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["url", "title", "page"])


def append_rows(path, rows):
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerows(rows)


def load_last_page(path):
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            content = f.read().strip()
            if content.isdigit():
                return int(content)
    return 0


def save_last_page(path, page):
    with open(path, "w", encoding="utf-8") as f:
        f.write(str(page))


def connect_to_chrome():
    options = Options()
    options.debugger_address = "127.0.0.1:9222"
    return webdriver.Chrome(options=options)


def main():
    seen_urls = load_seen_urls(OUTPUT_FILE)
    ensure_csv_header(OUTPUT_FILE)
    start_page = load_last_page(PROGRESS_FILE) + 1

    print(f"Начинаем со страницы {start_page}. Уже собрано ссылок: {len(seen_urls)}")

    driver = connect_to_chrome()

    empty_streak = 0
    page = start_page
    while page <= MAX_PAGES:
        page_url = set_page_param(SEARCH_URL, page)
        print(f"\n[Страница {page}] {page_url}")

        try:
            driver.get(page_url)
            time.sleep(LOAD_WAIT)
            data = driver.execute_script(EXTRACT_JS)
        except Exception as e:
            print(f"  ! Ошибка загрузки: {e}")
            time.sleep(PAGE_DELAY)
            continue

        if data.get("captcha"):
            print("\n  !!! Авито показало капчу 'Доступ ограничен'.")
            print("  Пройди капчу в открытом окне Chrome вручную, затем нажми Enter здесь...")
            input()
            try:
                driver.get(page_url)
                time.sleep(LOAD_WAIT)
                data = driver.execute_script(EXTRACT_JS)
            except Exception as e:
                print(f"  ! Ошибка после капчи: {e}")
                continue

        if data.get("notFound"):
            print("  Страница пустая ('ничего не найдено') — похоже, дошли до конца выдачи.")
            save_last_page(PROGRESS_FILE, page)
            break

        items = data.get("items", [])
        new_rows = []
        for item in items:
            url = item.get("url")
            if url and url not in seen_urls:
                seen_urls.add(url)
                new_rows.append([url, item.get("title"), page])

        if new_rows:
            append_rows(OUTPUT_FILE, new_rows)
            empty_streak = 0
            print(f"  Найдено на странице: {len(items)}, новых: {len(new_rows)}. Всего в файле: {len(seen_urls)}")
        else:
            empty_streak += 1
            print(f"  Новых ссылок нет (найдено на странице: {len(items)}). Пустых страниц подряд: {empty_streak}")
            if empty_streak >= EMPTY_PAGES_TO_STOP:
                print("  Похоже, выдача закончилась (несколько пустых страниц подряд). Останавливаюсь.")
                save_last_page(PROGRESS_FILE, page)
                break

        save_last_page(PROGRESS_FILE, page)
        page += 1
        time.sleep(PAGE_DELAY)

    print(f"\nГотово. Всего уникальных ссылок в {OUTPUT_FILE}: {len(seen_urls)}")


if __name__ == "__main__":
    main()
