#!/usr/bin/env python3
"""
Minecraft Log Analyzer - с расширенной нормализацией для LLM
"""

import re
import argparse
import sys
from dataclasses import dataclass, field
from typing import List, Dict, Tuple, Optional, Set
from collections import OrderedDict
from pathlib import Path

@dataclass
class LogEntry:
    timestamp: str
    thread_level: str
    thread: str
    level: str
    message: str
    stacktrace: List[str] = field(default_factory=list)
    raw_lines: List[str] = field(default_factory=list)
    count: int = 1
    normalized_message: str = ""  # для дедупликации после нормализации
    
    def normalize_message(self) -> str:
        """Нормализует сообщение для лучшей дедупликации"""
        msg = self.message
        
        # 1. Числа (времена, id, координаты)
        msg = re.sub(r'\d+ms', 'Nms', msg)  # 234ms → Nms
        msg = re.sub(r'id=\d+', 'id=N', msg)  # id=72 → id=N
        msg = re.sub(r'id:\s*\d+', 'id:N', msg)
        msg = re.sub(r':(\d+)\((\d+)\)', r':N(N)', msg)  # 0:477(15) → 0:N(N)
        msg = re.sub(r'line\s+\d+', 'line N', msg)
        msg = re.sub(r'chunk\s+\(?-?\d+,\s*-?\d+\)?', 'chunk (X,Z)', msg)
        
        # 2. Времена выполнения
        msg = re.sub(r'took\s+\d+ms', 'took Nms', msg)
        msg = re.sub(r'in\s+\d+ms', 'in Nms', msg)
        
        # 3. Хеши и указатели
        msg = re.sub(r'@[0-9a-f]+', '@ADDR', msg)
        msg = re.sub(r'0x[0-9a-f]+', '0xADDR', msg)
        
        # 4. Пути к файлам (нормализуем до имени файла)
        msg = re.sub(r'[\\/][\w\-\.]+[\\/][\w\-\.]+[\\/]', '/path/', msg)
        
        # 5. Номера версий
        msg = re.sub(r'\b\d+\.\d+\.\d+(?:-\w+)?\b', 'X.Y.Z', msg)
        
        return msg
    
    def get_signature(self) -> Tuple[str, str, str]:
        """Улучшенная сигнатура с нормализацией"""
        if not self.normalized_message:
            self.normalized_message = self.normalize_message()
        first_stack = self.stacktrace[0][:150] if self.stacktrace else ""
        normalized_stack = re.sub(r'\d+', 'N', first_stack)
        return (self.level, self.normalized_message[:200], normalized_stack[:100])
    
    def merge(self, other: 'LogEntry'):
        self.count += other.count
    
    def format(self, show_count: bool = True, original_message: bool = True) -> str:
        lines = []
        msg = self.message if original_message else self.normalized_message
        if show_count and self.count > 1:
            prefix = f"[{self.timestamp}] [{self.thread_level}] (x{self.count}): {msg}"
        else:
            prefix = f"[{self.timestamp}] [{self.thread_level}]: {msg}"
        lines.append(prefix)
        if self.stacktrace:
            lines.extend(self.stacktrace[:8])  # Обрезаем стек для читаемости
            if len(self.stacktrace) > 8:
                lines.append(f"... ({len(self.stacktrace) - 8} more lines) ...")
        return '\n'.join(lines)

@dataclass
class ModInfo:
    name: str
    version: str
    dependencies: List[str] = field(default_factory=list)

class MinecraftLogParser:
    def __init__(self):
        self.entry_pattern = re.compile(
            r'^\[(\d{2}:\d{2}:\d{2}(?:\.\d+)?)\]\s+\[([\w\s/]+)\]:?\s*(.*)$'
        )
        self.stack_pattern = re.compile(r'^\s+(?:at |\.{3})|^[a-zA-Z_][\w\.]*\.\w+\(')
        
        # Паттерны для специальных блоков
        self.mod_list_pattern = re.compile(r'Loading\s+(\d+)\s+mods?:')
        self.mod_entry_pattern = re.compile(r'^\s*-\s+([\w\-_]+)\s+([\w\.\-+]+)')
        self.dependency_pattern = re.compile(r'^\s*\\--\s+([\w\-_]+)\s+([\w\.\-+]+)')
        
    def parse_log(self, log_lines: List[str]) -> Tuple[List[LogEntry], List[ModInfo]]:
        entries = []
        mods = []
        current_entry = None
        current_stack = []
        in_mod_list = False
        current_mod = None
        
        for line in log_lines:
            line = line.rstrip('\n\r')
            
            # Специальная обработка: список модов
            if self.mod_list_pattern.search(line):
                in_mod_list = True
                continue
            
            if in_mod_list:
                # Парсим мод первого уровня
                mod_match = self.mod_entry_pattern.match(line)
                if mod_match:
                    if current_mod:
                        mods.append(current_mod)
                    name, version = mod_match.groups()
                    current_mod = ModInfo(name=name, version=version)
                    continue
                
                # Парсим зависимости
                dep_match = self.dependency_pattern.match(line)
                if dep_match and current_mod:
                    dep_name, dep_version = dep_match.groups()
                    current_mod.dependencies.append(f"{dep_name} {dep_version}")
                    continue
                
                # Выход из блока модов
                if line and not line.startswith(' ') and not line.startswith('\t') and not line.startswith('\\'):
                    if current_mod:
                        mods.append(current_mod)
                        current_mod = None
                    in_mod_list = False
            
            # Обычный парсинг логов
            match = self.entry_pattern.match(line)
            if match:
                if current_entry:
                    current_entry.stacktrace = current_stack
                    entries.append(current_entry)
                
                timestamp, thread_level, message = match.groups()
                if '/' in thread_level:
                    thread, level = thread_level.rsplit('/', 1)
                else:
                    thread, level = thread_level, "INFO"
                
                current_entry = LogEntry(
                    timestamp=timestamp,
                    thread_level=thread_level,
                    thread=thread,
                    level=level,
                    message=message,
                    stacktrace=[],
                    raw_lines=[line]
                )
                current_stack = []
            elif current_entry and (self.stack_pattern.match(line) or line.startswith('\t') or line.startswith('    ')):
                current_stack.append(line)
                current_entry.raw_lines.append(line)
            elif current_entry:
                current_entry.message += '\n' + line
                current_entry.raw_lines.append(line)
        
        if current_entry:
            current_entry.stacktrace = current_stack
            entries.append(current_entry)
        if current_mod:
            mods.append(current_mod)
        
        return entries, mods
    
    def deduplicate_entries(self, entries: List[LogEntry]) -> List[LogEntry]:
        """Умная дедупликация с нормализацией"""
        unique: Dict[Tuple[str, str, str], LogEntry] = OrderedDict()
        
        for entry in entries:
            # Нормализуем сообщение перед дедупликацией
            entry.normalized_message = entry.normalize_message()
            sig = entry.get_signature()
            
            if sig in unique:
                unique[sig].merge(entry)
            else:
                unique[sig] = entry
        
        return list(unique.values())
    
    def filter_by_level(self, entries: List[LogEntry], 
                        keep_levels: List[str],
                        context_lines: int = 0) -> List[LogEntry]:
        if not entries:
            return []
        
        if context_lines <= 0:
            return [e for e in entries if e.level in keep_levels]
        
        important_indices = set()
        for i, entry in enumerate(entries):
            if entry.level in keep_levels:
                for offset in range(-context_lines, context_lines + 1):
                    if 0 <= i + offset < len(entries):
                        important_indices.add(i + offset)
        
        return [entries[i] for i in sorted(important_indices)]
    
    def compress_log(self, log_path: str, 
                     keep_levels: List[str] = None,
                     context_lines: int = 3,
                     deduplicate: bool = True,
                     show_levels: bool = False,
                     include_mods: bool = True) -> str:
        """Основной метод сжатия"""
        if keep_levels is None:
            keep_levels = ['ERROR', 'WARN', 'FATAL']
        
        with open(log_path, 'r', encoding='utf-8', errors='ignore') as f:
            lines = f.readlines()
        
        entries, mods = self.parse_log(lines)
        
        # Фильтрация
        filtered = self.filter_by_level(entries, keep_levels, context_lines)
        
        # Дедупликация
        if deduplicate:
            filtered = self.deduplicate_entries(filtered)
        
        # Сборка вывода
        output_lines = [
            f"# Minecraft Log Analysis Report",
            f"# Source: {log_path}",
            f"# Original lines: {len(lines)}",
            f"# Original entries: {len(entries)}",
            f"# After filter ({', '.join(keep_levels)} + {context_lines} context): {len(filtered)} entries",
            f"# Deduplication: {'ON (with normalization)' if deduplicate else 'OFF'}",
            ""
        ]
        
        # Список модов (отдельным блоком)
        if include_mods and mods:
            output_lines.append("# === MOD LIST ===")
            output_lines.append(f"# Total mods: {len(mods)}")
            for mod in mods:
                output_lines.append(f"  {mod.name} {mod.version}")
                for dep in mod.dependencies:
                    output_lines.append(f"    └─ {dep}")
            output_lines.append("")
            output_lines.append("# === LOG ENTRIES ===")
        
        if show_levels:
            level_stats = {}
            for e in filtered:
                level_stats[e.level] = level_stats.get(e.level, 0) + 1
            output_lines.append("# Level statistics:")
            for level, count in level_stats.items():
                output_lines.append(f"#   {level}: {count}")
            output_lines.append("")
        
        for entry in filtered:
            output_lines.append(entry.format(show_count=deduplicate))
        
        return '\n'.join(output_lines)

def main():
    parser = argparse.ArgumentParser(description='Сжатие логов Minecraft с умной нормализацией')
    parser.add_argument('logfile', type=str, help='Путь к лог-файлу')
    parser.add_argument('-o', '--output', type=str, help='Файл для сохранения')
    parser.add_argument('-k', '--keep', nargs='+', default=['ERROR', 'WARN', 'FATAL'],
                       help='Уровни для сохранения')
    parser.add_argument('-c', '--context', type=int, default=3, help='Контекст (по умолч. 3)')
    parser.add_argument('--no-deduplicate', action='store_true', help='Отключить дедупликацию')
    parser.add_argument('--no-mods', action='store_true', help='Не выводить список модов')
    parser.add_argument('--stats', action='store_true', help='Показать статистику')
    
    args = parser.parse_args()
    
    log_path = Path(args.logfile)
    if not log_path.exists():
        print(f"Ошибка: {args.logfile} не найден", file=sys.stderr)
        sys.exit(1)
    
    parser_obj = MinecraftLogParser()
    result = parser_obj.compress_log(
        log_path=str(log_path),
        keep_levels=args.keep,
        context_lines=args.context,
        deduplicate=not args.no_deduplicate,
        show_levels=args.stats,
        include_mods=not args.no_mods
    )
    
    if args.output:
        with open(args.output, 'w', encoding='utf-8') as f:
            f.write(result)
        print(f"Сохранено в {args.output}")
    else:
        print(result)

if __name__ == "__main__":
    main()