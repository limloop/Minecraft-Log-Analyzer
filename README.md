# Minecraft Log Analyzer

> Умный анализатор и компрессор логов Minecraft с нормализацией сообщений для LLM и дедупликацией повторяющихся ошибок

[![Python Version](https://img.shields.io/badge/python-3.8%2B-blue.svg)](https://python.org)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

## 📋 Описание

**Minecraft Log Analyzer** — это инструмент для анализа и сжатия логов Minecraft (и любых Java-логов в целом). Он позволяет:

- 🔍 Фильтровать логи по уровням (`ERROR`, `WARN`, `FATAL`)
- 🔄 Умно дедуплицировать повторяющиеся ошибки с нормализацией чисел, хешей и путей
- 📦 Извлекать список модов и их зависимостей
- 📊 Добавлять контекстные строки вокруг важных сообщений
- 🤖 Подготавливать логи для передачи в LLM (оптимизация токенов)

### Пример нормализации

| Исходное сообщение | После нормализации |
|-------------------|-------------------|
| `Loaded chunk 123, -45 in 234ms` | `Loaded chunk (X,Z) in Nms` |
| `Entity id=72 at 100, 64, -200` | `Entity id=N at X, Y, Z` |
| `Error in line 42: NullPointerException@1a2b3c` | `Error in line N: NullPointerException@ADDR` |

## 🚀 Установка

```bash
git clone https://github.com/limloop/Minecraft-Log-Analyzer.git
cd Minecraft-Log-Analyzer
chmod +x mc_log_analyzer.py
```

## 📖 Использование

### Базовое использование

```bash
python mc_log_analyzer.py logs/latest.log
```

### Сохранение результата в файл

```bash
python mc_log_analyzer.py logs/latest.log -o crash_report.txt
```

### Фильтрация с контекстом

```bash
# Показать только ERROR и WARN + 5 строк контекста
python mc_log_analyzer.py logs/latest.log -k ERROR WARN -c 5
```

### Расширенный вывод со статистикой

```bash
python mc_log_analyzer.py logs/latest.log --stats
```

### Отключение дедупликации или списка модов

```bash
python mc_log_analyzer.py logs/latest.log --no-deduplicate --no-mods
```

## ⚙️ Аргументы командной строки

| Аргумент | Описание | По умолчанию |
|----------|----------|--------------|
| `logfile` | Путь к лог-файлу | **обязательный** |
| `-o, --output` | Файл для сохранения результата | вывод в консоль |
| `-k, --keep` | Уровни логирования для сохранения | `ERROR WARN FATAL` |
| `-c, --context` | Количество строк контекста | `3` |
| `--no-deduplicate` | Отключить дедупликацию | `False` |
| `--no-mods` | Не выводить список модов | `False` |
| `--stats` | Показать статистику по уровням | `False` |

## 📊 Пример вывода

```text
# Minecraft Log Analysis Report
# Source: logs/latest.log
# Original lines: 15234
# Original entries: 2847
# After filter (ERROR, WARN + 3 context): 142 entries
# Deduplication: ON (with normalization)

# === MOD LIST ===
# Total mods: 47
  fabric-api 0.92.0+1.20.4
    └─ fabric-api-base 0.4.31+...
    └─ fabric-lifecycle-events 2.2.22+...
  sodium 0.5.8+mc1.20.4
  ...

# === LOG ENTRIES ===
[12:34:56.123] [Server thread/ERROR] (x47): Failed to load chunk (X,Z)
    at net.minecraft.server.world.ServerChunkManager.getChunk(ServerChunkManager.java:142)
    at ...
[12:34:57.890] [Worker-Main-4/WARN] (x12): Took Nms to generate terrain
```

## 🧠 Как это работает

1. **Парсинг** — разбор структурированных Java-логов Minecraft
2. **Нормализация** — замена переменных частей (числа, хеши, пути) на плейсхолдеры
3. **Дедупликация** — группировка одинаковых нормализованных сообщений с подсчётом повторов
4. **Фильтрация** — сохранение только нужных уровней логирования с контекстом
5. **Извлечение модов** — парсинг секции загрузки модов Fabric/Forge

## 🔧 Требования

- Python 3.8+
- Стандартная библиотека (без внешних зависимостей)

## 📜 Лицензия

MIT License — используйте свободно в любых целях.
