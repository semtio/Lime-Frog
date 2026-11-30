# SEO Checker

Проверка доменов по SEO-критериям. Результаты в CSV, XLSX или JSON через CLI.

## Быстрый доступ к JSON без браузера

Из папки проекта в PowerShell:

```powershell
.\.venv\Scripts\python.exe .\lime_cli.py https://example.com
.\.venv\Scripts\python.exe .\lime_cli.py --input .\urls.txt
.\.venv\Scripts\python.exe .\lime_cli.py --input .\urls.txt --json --output .\result.json
```

По умолчанию CLI выводит JSONL: по одному JSON-объекту на сайт сразу после его проверки. `--json` собирает один JSON-массив, `--full` включает все проверки, `--concurrency 2` задаёт число параллельных сайтов. Быстрый режим пропускает медленные проверки sitemap, robots, 404 и CMS. Веб-сервер запускать не нужно.

---

## Установка и запуск (Windows — Local Dev)

### Шаг 1. Установите Python
Скачайте и установите [Python 3.10.12+](https://www.python.org/downloads/)

### Шаг 2. Создайте виртуальное окружение
```cmd
python -m venv .venv
.venv\Scripts\activate
```

### Шаг 3. Установите зависимости
```cmd
pip install -r requirements.txt
```

### Шаг 4. Запустите приложение из корня проекта
Установите Node.js (для команды npm), затем выполните:
```cmd
npm start
```
Команда использует Python из `.venv`, если окружение создано, иначе системный Python. Недостающие Python-зависимости устанавливаются автоматически. Сайт запускается на `http://127.0.0.1:5000/`. Логин и пароль не требуются — инструменты доступны сразу.

Также можно запустить напрямую: `python start.py`.

### Шаг 5. Откройте в браузере
```
http://127.0.0.1:5000
```

### Остановка приложения (локальная разработка)
```powershell
# Остановить все процессы Python
Get-Process python | Stop-Process -Force

# Или нажмите Ctrl+C в терминале, где запущено приложение
```

---

## Установка на сервер (Linux — Production)

### Быстрая установка (один скрипт)

```bash
# Клонируйте репозиторий на сервер
git clone <repository-url>
cd Lime-Frog

# Сделайте скрипт исполняемым
chmod +x install.sh

# Запустите установку (требуется sudo)
sudo ./install.sh
```

**Скрипт автоматически:**
- Установит Python, Nginx, UFW
- Создаст виртуальное окружение в текущей папке и установит зависимости
- Настроит Gunicorn (bind на 127.0.0.1:8000)
- Настроит Nginx как reverse proxy (автоопределение свободного порта)
- Откроет необходимые порты в UFW
- Создаст systemd сервис для автозапуска
- Запустит приложение

**Примечание для HestiaCP/VestaCP:** на таких серверах firewall обычно управляется панелью, а не UFW. Скрипт попытается открыть порт через панель автоматически.

**ВАЖНО:** Приложение устанавливается в ту же папку, где вы запустили `install.sh`. После установки можно делать `git pull` для обновления и повторно запускать `sudo ./install.sh` для применения изменений.

После установки приложение будет доступно по адресу, который покажет скрипт:
```
http://your-server-ip:PORT
```

### Управление сервисом

**На production сервере НЕ используйте `python start.py` напрямую!**
Приложение работает как systemd сервис:

```bash
# Статус
sudo systemctl status seo-checker

# Перезапуск
sudo systemctl restart seo-checker

# Остановка
sudo systemctl stop seo-checker

# Запуск
sudo systemctl start seo-checker

# Просмотр логов в реальном времени
sudo journalctl -u seo-checker -f

# Последние 50 строк логов
sudo journalctl -u seo-checker -n 50 --no-pager
```

### Логи Nginx

```bash
tail -f /var/log/nginx/access.log
tail -f /var/log/nginx/error.log
```

### Обновление приложения на сервере

```bash
# Перейдите в папку проекта
cd /path/to/Lime-Frog

# Получите обновления из git
git pull

# Запустите install.sh для применения изменений
sudo ./install.sh
```

---

## Локальная разработка (Dev mode)

### Linux

#### Остановка приложения (локальная разработка)

```bash
# Остановить процесс Python по имени
pkill -f "python.*app.py"

# Или остановить все процессы Python
pkill python3

# Или нажмите Ctrl+C в терминале, где запущено приложение
```

### macOS

#### Шаг 1. Установите Python через Homebrew (или скачайте с python.org)
```bash
brew install python3
```

#### Шаг 2. Создайте виртуальное окружение
```bash
python3 -m venv .venv
source .venv/bin/activate
```

#### Шаг 3. Установите зависимости
```bash
pip install -r requirements.txt
```

#### Шаг 4. Запустите приложение
```bash
python3 app.py
```

#### Шаг 5. Откройте в браузере
```
http://127.0.0.1:5000
```

#### Остановка приложения (локальная разработка)
```bash
# Остановить процесс Python по имени
pkill -f "python.*app.py"

# Или остановить все процессы Python
pkill python3

# Или нажмите Ctrl+C в терминале, где запущено приложение
```

---

## Что проверяет
- Коды ответов (40x/50x)
- Редиректы
- Noindex/Nofollow, Canonical
- Title, Description
- Sitemap.xml, Robots.txt
- Страница 404 (URL, код ответа, корректность — в отдельных столбцах)
- H1 (количество и наличие пустых)
- Alt для изображений (кол-во img в body, кол-во заполненных alt)
- Доменные дубли (http/https, www)
- HTML структура (настраиваемая: H1–H6, P, семантические теги HTML5)
- Дубли заголовков (H1/H2/H3)

## Настройки HTML структуры
Вы можете выбрать, какие теги отслеживать:
- **Заголовки (H1-H6)** — все заголовки от первого до шестого уровня
- **Параграфы (P)** — текстовые параграфы
- **Семантика** — main, section, article, header, footer, nav, aside
- **Медиа** — figure, figcaption
- **Другое** — address, time

## Использование
1. Вставьте домены в поле (по одному в строке)
2. Выберите проверки (по умолчанию все включены)
3. Нажмите **Старт**
4. После завершения нажмите **Скачать CSV** или **Скачать XLS**


## SEO Checker + PageSpeed в одной задаче

На вкладке SEO Checker настройки Google PageSpeed Insights используют общий список URL
и кнопки Старт/Стоп. Выберите Desktop/Mobile, категории, число потоков и API-ключ.
Чтобы выполнить только SEO-проверку, снимите обе стратегии PageSpeed.
Отдельная вкладка Google Speed сохраняет свой независимый запуск.

В CSV/XLSX остаётся одна строка на исходный URL. Добавляются числовые колонки
PSI Mobile/Desktop Performance, Accessibility, Best Practices, SEO для выбранных
режимов, а также Status/Error. Недоступные оценки остаются пустыми, настоящий 0
сохраняется числом. Ошибка PageSpeed не удаляет SEO-результаты.
Общий прогресс учитывает SEO и каждую выбранную стратегию PageSpeed.
Стоп отменяет ещё не начатые запросы; уже выполняющийся запрос завершается
в пределах своего таймаута. После остановки можно скачать частичные результаты.
API-ключ новой формы сохраняется в sessionStorage, настройки — в localStorage.

Проверки без обращений к Google: `.venv\Scripts\python.exe scripts/test_combined_pagespeed.py`.
