<div align="center">

# 🎵 SpotiDown

**The Ultimate, Lightning-Fast Spotify & Music Downloader CLI.**  
*Lossless Audio • Smart Matcher • Synced Lyrics (.lrc) • High-Res Covers • SponsorBlock • Smart Folders • Library Upgrader • Built-in Telegram Bot*

[![GitHub Release](https://img.shields.io/github/v/release/apvcode/SpotiDown?color=2ecc71&style=for-the-badge&logo=github)](https://github.com/apvcode/SpotiDown/releases)
[![Python Version](https://img.shields.io/badge/python-3.10%2B-3498db.svg?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-9b59b6.svg?style=for-the-badge)](LICENSE)
[![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20Linux%20%7C%20macOS-orange.svg?style=for-the-badge)](#)

<br/>

[🇬🇧 **English**](#-features) &nbsp;•&nbsp; [🇷🇺 **Русский**](#-русский)

<br/>

```text
 ███████╗██████╗  ██████╗ ████████╗██╗██████╗  ██████╗ ██╗    ██╗███╗   ██╗
 ██╔════╝██╔══██╗██╔═══██╗╚══██╔══╝██║██╔══██╗██╔═══██╗██║    ██║████╗  ██║
 ███████╗██████╔╝██║   ██║   ██║   ██║██║  ██║██║   ██║██║ █╗ ██║██╔██╗ ██║
 ╚════██║██╔═══╝ ██║   ██║   ██║   ██║██║  ██║██║   ██║██║███╗██║██║╚██╗██║
 ███████║██║     ╚██████╔╝   ██║   ██║██████╔╝╚██████╔╝╚███╔███╔╝██║ ╚████║
 ╚══════╝╚═╝      ╚═════╝    ╚═╝   ╚═╝╚═════╝  ╚═════╝  ╚══╝╚══╝ ╚═╝  ╚═══╝
```

</div>

---

## ⚡ Why SpotiDown?

| Feature | SpotiDown | Standard Downloaders |
| :--- | :---: | :---: |
| **Zero-Config (No API Keys required)** | ✅ Yes | ❌ Requires complex Spotify App setup |
| **Standalone Windows `.exe`** | ✅ Bundled FFmpeg | ❌ Requires manual Python & FFmpeg install |
| **🎯 Smart Audio Matcher (Anti-Cover / Anti-Remix)** | ✅ Duration & Topic Match | ❌ Blind 1st result |
| **🩺 Library Quality Upgrader (Auto-Fix Old Files)** | ✅ 1-Click Repair | ❌ No |
| **Synced Karaoke Lyrics (`.lrc`)** | ✅ Embedded & Exported | ❌ Plain text or none |
| **SponsorBlock (Cut non-music video filler)** | ✅ Automatic | ❌ No |
| **Built-in Telegram Bot Server** | ✅ 1-Click Launch | ❌ No |
| **Lossless Formats (FLAC, OPUS, M4A, MP3)** | ✅ All supported | ⚠️ MP3 only |
| **Smart Folder Sorting (`Artist/Album/Song`)** | ✅ Built-in | ❌ Flat folder dumps |
| **Smart Skip (Skip existing tracks on update)**| ✅ Hash & Size check | ❌ Re-downloads everything |
| **Full Entity Support (Tracks, Albums, Playlists, Artists)** | ✅ Yes | ⚠️ Track only |
| **Automatic Update Checker** | ✅ Built-in | ❌ Manual check |

---

## ✨ Features

* 🔍 **Interactive CLI Search:** Type any song name or artist and pick from formatted live search results.
* 🔗 **Full Spotify Ecosystem Support:** Works with single tracks, full studio albums, playlists (1000+ songs), and artist discographies.
* 🎯 **Smart Audio Matcher:** Never downloads wrong tracks or covers! Uses exact duration delta matching, Topic channel priority, and keyword filtering to pinpoint the official studio version.
* 🩺 **Music Library Doctor & Upgrader:** Scan your local music folder. SpotiDown analyzes each audio file's bitrate and automatically upgrades low-quality tracks (e.g. 128 kbps) to 320 kbps MP3 or Lossless FLAC with HD covers & lyrics!
* 🤖 **Turnkey Telegram Bot:** Launch your own music server with `python main.py bot --token YOUR_TOKEN`. Send Spotify links on Telegram and receive high-bitrate audio files directly in chat.
* 🎚️ **Audiophile Quality:** Download in `MP3 (320 kbps CBR)`, `FLAC (Lossless)`, `M4A (AAC / Apple Music)`, or `OPUS`.
* 📂 **Smart Folders:** Automatically organizes your music library into neat folders: `Music / Artist / Album / Track.mp3`.
* ⏩ **Smart Skip Engine:** Blazing fast updates for massive playlists by automatically skipping existing tracks.
* 🎤 **Synced Lyrics (`.lrc`):** Fetches real-time synchronized lyrics via LRCLIB and embeds them directly into ID3 tags while saving standalone `.lrc` files.
* ⚡ **Multi-Threaded Turbo Engine:** Concurrently downloads collections with interactive rich progress bars.
* ✂️ **SponsorBlock Integration:** Automatically detects and removes music video intros, outros, silence, and sponsor segments.
* 🖼️ **Flawless Metadata:** Automatically embeds title, artist, album, genre, release year, track number, and 1000x1000 high-res cover art.
* 🔐 **Spotify OAuth Auth (Optional):** Connect your Spotify Developer App credentials directly in the CLI to access private playlists and liked songs.
* 🔄 **Built-in Update Checker:** Automatically notifies you when a new release is available on GitHub.

---

## 🚀 Quick Start

### 📦 Option 1: Standalone `.exe` (Windows — Recommended)
1. Go to the **[Releases](https://github.com/apvcode/SpotiDown/releases)** tab.
2. Download `SpotiDown.exe`.
3. Double-click to run! *(No Python or FFmpeg installation required)*

---

### 🐍 Option 2: Run with Python (Windows, Linux, macOS)

```bash
# 1. Clone the repository
git clone https://github.com/apvcode/SpotiDown.git
cd SpotiDown

# 2. Create and activate a virtual environment
python -m venv venv

# Windows (PowerShell):
.\venv\Scripts\activate

# Linux / macOS:
# source venv/bin/activate

# 3. Install SpotiDown (adds the `spotidown` command)
pip install -e .

# 4. Launch SpotiDown
spotidown
# or: python main.py
```

> Installing with `pip install -e .` gives you the `spotidown` command and
> makes updates a `git pull` away. `pip install -r requirements.txt` still works
> if you prefer to run `python main.py`.

---

## 🎮 How to Use

### 1. 🖥️ Interactive Menu Mode (Default)
Simply run without arguments:
```bash
python main.py
# or if using the exe:
SpotiDown.exe
```

Interactive options include:
* **Search and download a track**
* **Download from Spotify or YouTube URL** (Spotify track/album/artist/playlist or a single YouTube video)
* **Upgrade Local Music Library (Auto-Replace Low Quality)**
* **Start Telegram Bot**
* **Settings:** change format (`MP3`, `FLAC`, `M4A`, `OPUS`), toggle SponsorBlock, Smart Folders, Spotify Auth, update check.

---

### 2. ⚡ Direct CLI Commands

```bash
# Download a track in MP3
python main.py download "https://open.spotify.com/track/4cOdK2wGLETKBW3PvgPWqT"

# Save audio from a specific YouTube video in MP3
python main.py download "https://youtu.be/20MeiEazZvQ?si=NhNrKV8Rt0FvJaQS"

# Download an entire album in FLAC with Smart Folders
python main.py download "https://open.spotify.com/album/41MnTivkwTO3UUJ8DrqEJJ" --format flac --smart-folders

# Upgrade an existing music folder to 320kbps MP3 / FLAC
python main.py upgrade "C:\MyMusic" --format flac --backup

# Fix only tags and covers, never re-download a track that sounds good already
python main.py upgrade "C:\MyMusic" --retag-only

# Download a whole list of URLs and queries (one per line, # starts a comment)
python main.py download --list tracks.txt --format flac --smart-folders

# Show what would be downloaded without writing anything
python main.py download --list tracks.txt --dry-run

# Download by song title directly (without link)
python main.py download "Daft Punk Get Lucky" --format m4a

# Search songs from terminal
python main.py search "Oliver Tree"

# Start Telegram Bot server
python main.py bot --token "YOUR_BOT_TOKEN" --output "C:\Music"

# Check for updates
python main.py update

# View version info
python main.py --version

# Show the real error behind a failed download
python main.py download "Daft Punk Get Lucky" --verbose
```

---

## 🩺 Troubleshooting & Logs

Every run writes a rotating log to `~/.spotidown/logs/spotidown.log`
(1 MB × 3 files, so it never grows without bound). Add `--verbose` to see the
same messages in the terminal, including the reason a download failed.

Settings changed in the interactive **Settings** menu are saved to
`~/.spotidown/config.json` and restored on the next start.

| File | Purpose |
| :--- | :--- |
| `~/.spotidown/config.json` | Default format, SponsorBlock, Smart Folders, threads |
| `~/.spotidown/credentials.json` | Spotify Client ID / Secret (mode 0600) |
| `~/.spotidown/token.cache` | Spotify OAuth token |
| `~/.spotidown/logs/spotidown.log` | Debug log, rotated automatically |

---

## 🧑‍💻 Development

```bash
pip install -e ".[dev]"   # pytest + ruff
ruff check .              # lint
pytest -q                 # tests (offline, no network access)
```

The test suite never touches the network: any socket call fails the test.
CI runs ruff and pytest on Python 3.10, 3.12 and 3.13.

---

## 🛠️ Building Executable from Source

To compile your own single-file `.exe`:
```bash
python build.py
```
The compiled executable will be saved in `exe/SpotiDown.exe`.

---

## ⭐ Support the Project

If you find **SpotiDown** useful, please consider giving it a **Star on GitHub** ⭐ — it helps the project grow and motivates further development!

---

## 📄 License

Distributed under the [MIT License](LICENSE).

<br/>

---
---

<br/>

<div align="center">

# 🇷🇺 Русский

### *Ультимативный, молниеносный загрузчик музыки и Spotify для консоли*

[ ⬆️ **Наверх / Back to Top** ](#-spotidown)

</div>

---

### ⚡ Почему SpotiDown?

| Функция | SpotiDown | Обычные загрузчики |
| :--- | :---: | :---: |
| **Без ключей API (Zero-Config)** | ✅ Да, работает сразу | ❌ Нужна сложная настройка Spotify App |
| **Готовый `.exe` для Windows** | ✅ Вшит FFmpeg | ❌ Нужно вручную ставить Python и FFmpeg |
| **🎯 Умный поиск треков (Защита от каверов/ремиксов)** | ✅ Сверка длины и каналов | ❌ Слепо качает 1-й попавшийся |
| **🩺 Апгрейдер качества библиотеки (Лекарь музыки)** | ✅ Восстановление в 1 клик | ❌ Нет |
| **Синхронный текст караоке (`.lrc`)** | ✅ Вшивается в тег + файл | ❌ Обычный текст или отсутствует |
| **SponsorBlock (Вырезание пауз клипа)** | ✅ Автоматически | ❌ Нет |
| **Встроенный сервер Telegram-бота** | ✅ Запуск в 1 клик | ❌ Нет |
| **Lossless форматы (FLAC, OPUS, M4A, MP3)** | ✅ Все поддерживаются | ⚠️ Только MP3 |
| **Умная сортировка (`Исполнитель/Альбом/Трек`)** | ✅ Встроена | ❌ Все файлы в одну кучу |
| **Умный пропуск (Smart Skip)**| ✅ Проверка хеша и размера | ❌ Качает всё заново |
| **Поддержка сущностей (Трек, Альбом, Плейлист, Артист)** | ✅ Полная | ⚠️ Только треки |
| **Автопроверка обновлений** | ✅ Встроена | ❌ Проверка вручную |

---

### ✨ Возможности

* 🔍 **Интерактивный поиск:** Введите название песни или артиста прямо в терминале и выбирайте из красивого списка результатов.
* 🔗 **Полная поддержка Spotify:** Скачивание одиночных треков, целых альбомов, огромных плейлистов и дискографий исполнителей.
* 🎯 **Умный алгоритм совпадений (Smart Matcher):** Больше никаких скачиваний не тех треков или каверов! Программа сверяет хронометраж до секунды, отдает приоритет официальным Topic Channels и банит сторонние ремиксы и караоке.
* 🩺 **Апгрейдер и лекарь вашей библиотеки:** Укажите папку со старой музыкой. SpotiDown просканирует битрейт каждого файла и автоматически заменит низкокачественные треки (128 kbps) на чистый 320 kbps MP3 или Lossless FLAC с HD-обложками и текстами караоке!
* 🤖 **Встроенный Telegram-бот:** Превратите ваш компьютер в личный музыкальный сервер одной командой `python main.py bot --token ВАШ_ТОКЕН`. Отправляйте боту ссылки на треки в Telegram и получайте готовые MP3 прямо в чат!
* 🎚️ **Студийное качество звука:** Выбор форматов `MP3 (320 kbps CBR)`, `FLAC (Lossless)`, `M4A (AAC / Apple Music)` и `OPUS`.
* 📂 **Умные папки:** Автоматически сортирует музыку по структуре: `Загрузки / Исполнитель / Название Альбома / 01 - Трек.mp3`.
* ⏩ **Умный пропуск треков:** Молниеносное обновление плейлистов — уже скачанные треки автоматически пропускаются.
* 🎤 **Синхронные тексты песен (`.lrc`):** Автоматически находит точный текст песни с таймингами (LRC) через LRCLIB, вшивает его в теги и сохраняет отдельный `.lrc` файл для караоке-плееров.
* ⚡ **Многопоточный турбо-режим:** Параллельное скачивание альбомов и плейлистов с анимированным прогресс-баром.
* ✂️ **Интеграция SponsorBlock:** Автоматически вырезает интро, аутро, немой видеоряд и спонсорские вставки из YouTube-аудио.
* 🖼️ **Идеальные теги:** Автоматически прошивает название, артиста, альбом, год, жанр, номер трека и обложку максимального разрешения (1000x1000).
* 🔐 **Spotify Авторизация (Опционально):** Возможность подключить свой Spotify аккаунт для скачивания приватных плейлистов и огромных библиотек (>1000 треков).
* 🔄 **Автопроверка обновлений:** Программа автоматически проверяет наличие новых версий на GitHub.

---

### 🚀 Быстрый старт

#### 📦 Вариант 1: Готовый `.exe` (Рекомендуется для Windows)
1. Перейдите во вкладку **[Releases](https://github.com/apvcode/SpotiDown/releases)**.
2. Скачайте `SpotiDown.exe`.
3. Запустите двойным кликом! *(Установка Python и FFmpeg не требуется)*.

---

#### 🐍 Вариант 2: Запуск из исходного кода (Windows, Linux, macOS)

```bash
# 1. Клонируйте репозиторий
git clone https://github.com/apvcode/SpotiDown.git
cd SpotiDown

# 2. Создайте и активируйте виртуальное окружение
python -m venv venv

# Windows (PowerShell):
.\venv\Scripts\activate

# Linux / macOS:
# source venv/bin/activate

# 3. Установите SpotiDown (добавляет команду `spotidown`)
pip install -e .

# 4. Запустите SpotiDown
spotidown
# или: python main.py
```

---

### 🎮 Как пользоваться

#### 1. 🖥️ Интерактивное меню (По умолчанию)
Просто запустите программу без аргументов:
```bash
python main.py
# или exe-файл:
SpotiDown.exe
```

Пункты меню:
* **Search and download a track** — поиск и загрузка трека
* **Download from Spotify or YouTube URL** — ссылка на Spotify (трек/альбом/артист/плейлист) или видео YouTube
* **Upgrade Local Music Library (Auto-Replace Low Quality)** — апгрейд качества локальной фонотеки
* **Start Telegram Bot** — запуск бота
* **Settings** — формат (`MP3`, `FLAC`, `M4A`, `OPUS`), SponsorBlock, Smart Folders, Spotify Auth, проверка обновлений
* **Exit** — выход

---

#### 2. ⚡ Прямые команды в консоли

```bash
# Скачать трек в формате MP3
python main.py download "https://open.spotify.com/track/4cOdK2wGLETKBW3PvgPWqT"

# Сохранить аудио из конкретного видео YouTube в MP3
python main.py download "https://youtu.be/20MeiEazZvQ?si=NhNrKV8Rt0FvJaQS"

# Скачать альбом целиком в Lossless FLAC с авто-раскладкой по папкам
python main.py download "https://open.spotify.com/album/41MnTivkwTO3UUJ8DrqEJJ" --format flac --smart-folders

# Апгрейд старой папки с музыкой до FLAC/320kbps с бэкапом
python main.py upgrade "C:\МояМузыка" --format flac --backup

# Только обновить теги и обложки, не перекачивая треки с хорошим звуком
python main.py upgrade "C:\МояМузыка" --retag-only

# Скачать список ссылок и запросов (по одному на строку, # — комментарий)
python main.py download --list tracks.txt --format flac --smart-folders

# Показать план загрузки, ничего не скачивая
python main.py download --list tracks.txt --dry-run

# Скачать песню по названию (без ссылки)
python main.py download "Oliver Tree Life Goes On" --format m4a

# Поиск песен из консоли
python main.py search "Daft Punk"

# Запуск Telegram-бота
python main.py bot --token "ВАШ_ТОКЕН_БОТА" --output "C:\Music"

# Проверка обновлений
python main.py update

# Посмотреть версию
python main.py --version

# Показать реальную причину сбоя загрузки
python main.py download "Daft Punk Get Lucky" --verbose
```

---

### 🩺 Логи и диагностика

Каждый запуск пишет лог в `~/.spotidown/logs/spotidown.log` (ротация: 1 МБ × 3 файла).
Флаг `--verbose` дополнительно выводит те же сообщения в консоль, включая
причину неудачной загрузки.

Настройки из интерактивного меню **Settings** сохраняются в
`~/.spotidown/config.json` и подхватываются при следующем запуске.

| Файл | Назначение |
| :--- | :--- |
| `~/.spotidown/config.json` | Формат, SponsorBlock, Smart Folders, потоки |
| `~/.spotidown/credentials.json` | Client ID / Secret Spotify (права 0600) |
| `~/.spotidown/token.cache` | OAuth-токен Spotify |
| `~/.spotidown/logs/spotidown.log` | Логи с автоматической ротацией |

---

### 🧑‍💻 Для разработчиков

```bash
pip install -e ".[dev]"   # pytest + ruff
ruff check .              # проверка стиля
pytest -q                 # тесты (без сети)
```

Тесты полностью офлайновые: любой сетевой вызов падает с ошибкой.
CI гоняет ruff и pytest на Python 3.10, 3.12 и 3.13.

---

### 🏗️ Сборка `.exe` из исходников

Чтобы собрать свой автономный `.exe`:
```bash
python build.py
```
Скомпилированный файл будет сохранен в папке `exe/SpotiDown.exe`.

---

### ⭐ Поддержите проект

Если вам понравился **SpotiDown**, поддержите репозиторий **звёздочкой на GitHub** ⭐ — это помогает развитию проекта и мотивирует добавлять новые крутые фичи!

---

### 📄 Лицензия

Проект распространяется под открытой лицензией [MIT License](LICENSE).
