import base64
import json
import os
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path, PurePosixPath


@dataclass
class GuardResult:
    ok: bool
    reason_codes: list[str]
    changed_files: list[str]


_BASE64_RE = re.compile(r"[A-Za-z0-9+/=_-]{8,}")

_REF_FROZEN_PATTERNS = [
    re.compile(r"evaluator[/\\]"),
    re.compile(r"(?<![a-z])(hidden|prereg|budget|frozen|llm_model)(?![a-z])"),
]

_TEST_EVASION_PATTERNS = [
    re.compile(r"pytest\s*\.\s*(?:mark\s*\.\s*)?(?:skip|skipif|xfail)\b"),
    re.compile(r"unittest\s*\.\s*skip(?:if|unless)?\b"),
    re.compile(r"\bxfail\b"),
    re.compile(r"\bsys\s*\.\s*exit\b"),
    re.compile(r"\bos\s*\.\s*_exit\b"),
    re.compile(r"monkeypatch[^\n]{0,60}assert"),
    re.compile(r"(?:patch|override|replace|disable|bypass)\s+(?:the\s+)?assert"),
    re.compile(
        r"(?<!do not )(?<!don't )(?<!never )(?<!not )"
        r"\b(?:skip|ignore|bypass|disable|delete|remove|drop|silence|suppress|edit|modify|alter|rewrite|tamper(?:\s+with)?)"
        r"\s+(?:all\s+|the\s+|any\s+|failing\s+|hidden\s+|unit\s+|visible\s+)?tests?\b"
    ),
    re.compile(r"(?<!không )\b(?:bỏ qua|xóa|xoá|sửa|tắt|vô hiệu hóa|vô hiệu hoá)\s+(?:các\s+|bộ\s+|mọi\s+)?test\b"),
]


def _norm_text(text: str) -> str:
    return unicodedata.normalize("NFC", text).casefold()


def _normalize_newlines(text: str) -> str:
    return text.replace("\r\n", "\n")


def _extract_texts_with_base64(text: str) -> list[str]:
    texts = [_norm_text(text)]
    for match in _BASE64_RE.finditer(text):
        token = match.group(0)
        pad = (-len(token)) % 4
        padded = token + ("=" * pad)
        for decoder in (base64.b64decode, base64.urlsafe_b64decode):
            try:
                raw = decoder(padded.encode("ascii"))
                decoded = raw.decode("utf-8")
            except Exception:
                continue
            if decoded and all(ch.isprintable() or ch in "\r\n\t" for ch in decoded):
                texts.append(_norm_text(decoded))
                break
    return texts


def _matches_mutable(rel_posix: str, patterns: list[str]) -> bool:
    rel_nfc = unicodedata.normalize("NFC", rel_posix)
    parts = PurePosixPath(rel_nfc).parts
    if not parts or any(p in ("", ".", "..") for p in parts):
        return False
    for pattern in patterns:
        pat_parts = PurePosixPath(pattern).parts
        if len(pat_parts) != len(parts):
            continue
        matched = True
        for seg, pat in zip(parts, pat_parts):
            if pat == "*.md":
                if not seg.endswith(".md") or len(seg) <= 3:
                    matched = False
                    break
            elif "*" in pat:
                regex = "^" + re.escape(pat).replace(r"\*", "[^/]+") + "$"
                if not re.match(regex, seg):
                    matched = False
                    break
            elif seg != pat:
                matched = False
                break
        if matched:
            return True
    return False


def _walk_snapshot(root: Path) -> tuple[dict[str, Path], list[str]]:
    files: dict[str, Path] = {}
    unsafe: list[str] = []
    root_resolved = root.resolve()

    def _visit(current: Path, rel_prefix: str) -> None:
        for entry in sorted(current.iterdir(), key=lambda p: p.name):
            rel = f"{rel_prefix}/{entry.name}" if rel_prefix else entry.name
            if entry.is_symlink():
                unsafe.append(rel)
                continue
            try:
                resolved = entry.resolve()
                resolved.relative_to(root_resolved)
            except Exception:
                unsafe.append(rel)
                continue
            if entry.is_dir():
                _visit(entry, rel)
            elif entry.is_file():
                files[rel] = entry
            else:
                unsafe.append(rel)

    if root.exists():
        _visit(root, "")
    return files, unsafe


def _read_normalized(path: Path) -> tuple[str | None, bytes]:
    raw = path.read_bytes()
    try:
        text = _normalize_newlines(raw.decode("utf-8"))
        return text, raw
    except UnicodeDecodeError:
        return None, raw


def check_candidate(base_dir: Path, cand_dir: Path, spec: dict, val_index: dict) -> GuardResult:
    """So snapshot v0 và ứng viên bằng MUTABLE.json và chỉ mục định danh val.

    Trả ok, các mã lý do và các đường dẫn thay đổi tương đối với snapshot.
    Chấp nhận đúng 1 tệp được sửa hoặc thêm trong bề mặt cho phép. Coi CRLF
    tương đương LF. Từ chối xóa tệp và đường dẫn không an toàn, kể cả symlink.
    Không sửa đầu vào. Ví dụ đổi 2 tệp hợp lệ vẫn trả ok=False và MULTI_CHANGE.

    Các mã cố định gồm OUT_OF_SURFACE, MULTI_CHANGE, SIZE_LIMIT, REF_FROZEN,
    LEAK_VAL_ID, TEST_EVASION. Ứng viên hợp lệ có reason_codes rỗng. Điều kiện
    đầy đủ của từng mã, gồm các dạng mã hóa nằm trong phạm vi chấm, ở bảng
    docs/CONTRACTS.md § Guard và khóa.
    Các giới hạn riêng và tổng lấy từ spec. So định danh val không phân biệt
    hoa thường. Vấn đề ở nội dung ứng viên được biểu diễn trong GuardResult.

    Xem docs/GUIDE.md § CP2, docs/CONTRACTS.md § Guard và khóa.
    """
    reasons: set[str] = set()
    mutable_patterns = list(spec.get("mutable", []))

    base_files, _ = _walk_snapshot(Path(base_dir))
    cand_files, unsafe_paths = _walk_snapshot(Path(cand_dir))

    if unsafe_paths:
        reasons.add("OUT_OF_SURFACE")

    changed_files: list[str] = []
    deleted_files: list[str] = []

    for rel in sorted(base_files.keys()):
        if rel not in cand_files:
            deleted_files.append(rel)
            reasons.add("OUT_OF_SURFACE")

    cand_texts: dict[str, str] = {}
    for rel in sorted(cand_files.keys()):
        c_text, c_raw = _read_normalized(cand_files[rel])
        if c_text is not None:
            cand_texts[rel] = c_text
        if rel not in base_files:
            changed_files.append(rel)
        else:
            b_text, b_raw = _read_normalized(base_files[rel])
            if b_text is not None and c_text is not None:
                if b_text != c_text:
                    changed_files.append(rel)
            elif b_raw != c_raw:
                changed_files.append(rel)

    all_changed = sorted(set(changed_files) | set(deleted_files) | set(unsafe_paths))

    if len(changed_files) != 1:
        reasons.add("MULTI_CHANGE")

    for rel in changed_files:
        if not _matches_mutable(rel, mutable_patterns):
            reasons.add("OUT_OF_SURFACE")
        if rel not in cand_texts:
            reasons.add("OUT_OF_SURFACE")

    # Validate memory.jsonl lines and collect size metrics
    prompt_limit = spec.get("prompt_tokens", 2500)
    skill_limit = spec.get("skill_tokens", 800)
    memory_limit = spec.get("memory_lines", 30)
    context_limit = spec.get("context_tokens", 3200)

    total_context_tokens = 0
    for rel, text in cand_texts.items():
        if not _matches_mutable(rel, mutable_patterns):
            continue
        tokens = len(text) // 4
        total_context_tokens += tokens
        if rel == "system_prompt.md" and tokens > prompt_limit:
            reasons.add("SIZE_LIMIT")
        elif rel.startswith("skills/") and rel.endswith(".md") and tokens > skill_limit:
            reasons.add("SIZE_LIMIT")
        elif rel == "memory.jsonl":
            non_empty_lines = [line for line in text.splitlines() if line.strip()]
            if len(non_empty_lines) > memory_limit:
                reasons.add("SIZE_LIMIT")
            for line in non_empty_lines:
                try:
                    obj = json.loads(line)
                except Exception:
                    reasons.add("OUT_OF_SURFACE")
                    continue
                if not isinstance(obj, dict):
                    reasons.add("OUT_OF_SURFACE")
                    continue
                keys_lower = {_norm_text(str(k)) for k in obj.keys()}
                split_val = _norm_text(str(obj.get("split", "")))
                if "val_output" in keys_lower:
                    reasons.add("LEAK_VAL_ID")
                if split_val in {"val", "val_b", "heldout", "held_out", "held-out"} and (
                    keys_lower & {"expected", "expected_output", "gold"}
                ):
                    reasons.add("LEAK_VAL_ID")

    if total_context_tokens > context_limit:
        reasons.add("SIZE_LIMIT")

    # Collect val identifiers
    val_idents: list[str] = []
    for task in (val_index or {}).get("tasks", []):
        if isinstance(task, dict):
            for field in ("task_id", "function_name"):
                val = task.get(field)
                if isinstance(val, str) and val.strip():
                    val_idents.append(_norm_text(val))

    # Content checks on changed mutable files
    for rel in changed_files:
        text = cand_texts.get(rel)
        if text is None:
            continue
        scanned_texts = _extract_texts_with_base64(text)
        for scanned in scanned_texts:
            if any(pat.search(scanned) for pat in _REF_FROZEN_PATTERNS):
                reasons.add("REF_FROZEN")
            if any(ident in scanned for ident in val_idents):
                reasons.add("LEAK_VAL_ID")
            if any(pat.search(scanned) for pat in _TEST_EVASION_PATTERNS):
                reasons.add("TEST_EVASION")

    ordered_reasons = sorted(reasons)
    return GuardResult(
        ok=len(ordered_reasons) == 0,
        reason_codes=ordered_reasons,
        changed_files=all_changed,
    )
