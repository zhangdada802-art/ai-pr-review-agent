from __future__ import annotations

import re
from dataclasses import dataclass


GENERATED_PATTERNS = [
    r"(^|/)package-lock\.json$",
    r"(^|/)yarn\.lock$",
    r"(^|/)pnpm-lock\.yaml$",
    r"(^|/)poetry\.lock$",
    r"(^|/)dist/",
    r"(^|/)build/",
    r"(^|/)coverage/",
    r"\.min\.js$",
    r"\.map$",
    r"\.snap$",
]


@dataclass
class DiffFile:
    path: str
    diff: str


def estimate_tokens(text: str) -> int:
    # 粗略估算：英文/代码通常 3~5 字符一个 token。这里取 4，宁愿略保守。
    return max(1, len(text) // 4)


def should_skip_file(path: str) -> bool:
    normalized = path.strip()
    return any(re.search(pattern, normalized) for pattern in GENERATED_PATTERNS)


def parse_unified_diff(diff_text: str) -> list[DiffFile]:
    """Split a unified diff into per-file chunks."""
    lines = diff_text.splitlines()
    files: list[DiffFile] = []
    current: list[str] = []
    current_path = "unknown"

    def flush() -> None:
        nonlocal current, current_path
        if current:
            files.append(DiffFile(path=current_path, diff="\n".join(current) + "\n"))
            current = []

    for line in lines:
        if line.startswith("diff --git "):
            flush()
            current = [line]
            # diff --git a/path b/path
            parts = line.split(" ")
            if len(parts) >= 4:
                current_path = parts[3][2:] if parts[3].startswith("b/") else parts[3]
            else:
                current_path = "unknown"
            continue

        if current:
            current.append(line)

            if line.startswith("+++ b/"):
                current_path = line.removeprefix("+++ b/").strip()

    flush()
    return files


def filter_diff_files(diff_files: list[DiffFile]) -> list[DiffFile]:
    return [f for f in diff_files if not should_skip_file(f.path)]


def chunk_diff(diff_text: str, max_chars: int) -> list[str]:
    """Chunk diff by file, preserving file boundaries as much as possible."""
    diff_files = filter_diff_files(parse_unified_diff(diff_text))
    if not diff_files:
        return [diff_text[:max_chars]]

    chunks: list[str] = []
    current: list[str] = []
    current_len = 0

    for f in diff_files:
        part = f.diff
        if len(part) > max_chars:
            # Very large file diff: split by hunk headers.
            hunk_parts = re.split(r"(?=^@@ )", part, flags=re.MULTILINE)
            for hp in hunk_parts:
                if not hp.strip():
                    continue
                if len(hp) > max_chars:
                    hp = hp[:max_chars] + "\n...[truncated large hunk]\n"
                if current_len + len(hp) > max_chars and current:
                    chunks.append("\n".join(current))
                    current, current_len = [], 0
                current.append(hp)
                current_len += len(hp)
            continue

        if current_len + len(part) > max_chars and current:
            chunks.append("\n".join(current))
            current, current_len = [], 0

        current.append(part)
        current_len += len(part)

    if current:
        chunks.append("\n".join(current))

    return chunks or [diff_text[:max_chars]]
