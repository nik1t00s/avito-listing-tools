# Avito Listing Tools

Три скрипта Python и Selenium для работы с объявлениями в открытом Chrome.

1. Установите зависимости в виртуальном окружении командой `python -m pip install -r requirements.txt`.
2. Запустите Chrome с отдельным профилем. Пример для Windows, если `chrome.exe` доступен в PATH:
   `chrome.exe --remote-debugging-address=127.0.0.1 --remote-debugging-port=9222 --user-data-dir="%TEMP%\avito-tools-chrome"`
3. В этом окне откройте Авито. Запускайте скрипты из каталога проекта.

| Скрипт | Вход и выход |
| --- | --- |
| `scrape_avito_search.py` | Вставьте ссылку на выдачу в `SEARCH_URL`. Ссылки и заголовки пишутся в `search_links.csv`, прогресс — в `last_page.txt` |
| `scrape_avito.py` | Читает `links.txt` с одним URL на строку. Сохраняет результаты в `results.csv` |
| `open_tabs.py` | Читает `remaining_links.txt` и открывает до 20 ссылок за запуск. Прогресс хранится в `open_progress.txt` |

При смене подборки начните с чистой папки, чтобы старый прогресс не применился к новым ссылкам. Сбор зависит от текущей разметки сайта и при ограничении доступа становится на паузу.
