#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Просто открывает ссылки из списка КАЖДУЮ В ОТДЕЛЬНОЙ ВКЛАДКЕ твоего уже
открытого Chrome, с паузой между открытиями — ничего не собирает и не
анализирует, только открывает вкладки, чтобы ты потом сам(а) их пролистал(а)
и посмотрел(а) фото/описание.

Работает через тот же debug-порт 9222, что и предыдущие два скрипта —
ничего нового ставить не надо.

КАК ПОЛЬЗОВАТЬСЯ
-----------------
1) Chrome уже запущен с --remote-debugging-port=9222 (как раньше).
2) Файл remaining_links.txt (список ссылок, по одной на строку) должен
   лежать рядом со скриптом — он уже прислан вместе с этим файлом.
3) python open_tabs.py

Между открытием вкладок пауза 5 секунд (DELAY ниже) — специально не
мгновенно, чтобы не выглядеть подозрительно для Авито.

ВАЖНО: если ссылок много (как сейчас, 95) — учти, что в конце у тебя
будет открыто под сотню вкладок разом, это может ощутимо нагрузить
компьютер/Chrome. Если не хочешь открывать всё сразу — ограничь
BATCH_SIZE ниже (например, 20), скрипт остановится после этого числа
и запомнит, на чём остановился (progress-файл), чтобы продолжить
позже с того же места повторным запуском.

Прервать в любой момент — Ctrl+C, уже открытые вкладки никуда не денутся.
"""

import os
import time

from selenium import webdriver
from selenium.webdriver.chrome.options import Options

INPUT_FILE = "remaining_links.txt"
PROGRESS_FILE = "open_progress.txt"

DELAY = 5          # секунды между открытием вкладок
BATCH_SIZE = 20  # None = открыть все сразу; либо число, например 20


def load_links(path):
    urls = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line.startswith("http"):
                urls.append(line)
    return urls


def load_progress(path):
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            content = f.read().strip()
            if content.isdigit():
                return int(content)
    return 0


def save_progress(path, n):
    with open(path, "w", encoding="utf-8") as f:
        f.write(str(n))


def connect_to_chrome():
    options = Options()
    options.debugger_address = "127.0.0.1:9222"
    return webdriver.Chrome(options=options)


def main():
    urls = load_links(INPUT_FILE)
    start = load_progress(PROGRESS_FILE)
    print(f"Всего ссылок: {len(urls)}. Начинаем с #{start + 1}.")

    todo = urls[start:]
    if BATCH_SIZE:
        todo = todo[:BATCH_SIZE]

    driver = connect_to_chrome()

    opened = 0
    for i, url in enumerate(todo, start=start + 1):
        print(f"[{i}/{len(urls)}] Открываю: {url}")
        try:
            driver.switch_to.new_window("tab")
            driver.get(url)
        except Exception as e:
            print(f"  ! Не получилось открыть: {e}")
            continue

        opened += 1
        save_progress(PROGRESS_FILE, i)

        # лёгкая проверка на капчу — просто предупредим, не останавливаем жёстко
        try:
            if "Доступ ограничен" in driver.title:
                print("  !!! Похоже, Авито показало капчу. Пройди её руками в этой вкладке,")
                print("  затем нажми Enter здесь, чтобы продолжить открывать остальные...")
                input()
        except Exception:
            pass

        time.sleep(DELAY)

    print(f"\nГотово. Открыто вкладок за этот запуск: {opened}.")
    if BATCH_SIZE and start + opened < len(urls):
        print(f"Осталось ещё {len(urls) - start - opened} — запусти скрипт ещё раз, продолжит с этого места.")


if __name__ == "__main__":
    main()
