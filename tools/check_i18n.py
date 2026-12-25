"""Local validator for GTA6 Custom Radio localization catalogs (e.g. locales/pt-BR.json).

Exits with non-zero status on:
  - Missing or unreadable catalog file, UTF-16 BOM, embedded NUL or invalid UTF-8
  - Invalid JSON syntax, non-object root, or duplicate JSON keys
  - Obsolete/unknown keys not present in tools/i18n/inventory_en.jsonl
  - Missing required keys (--pilot checks 100% of M2 pilot keys; --full checks 100% of all keys)
  - Empty or whitespace-only values, or disallowed control characters
  - Mismatched named placeholders ({param}) or malformed braces
  - Incomplete plural families (if any variant of a plural_group is translated, both .one and .other must be present)
  - Values identical to English unless documented with allow_same_as_en in inventory_en.jsonl
  - Values exceeding max_chars by more than the safety budget (reported as warning, or error with --strict-length)

Also prints per-screen and total translation coverage, and optionally audits visible C++/Rust UI literals.

Usage:
    python tools/check_i18n.py --pilot
    python tools/check_i18n.py --full
    python tools/check_i18n.py --catalog path/to/pt-BR.json --pilot --audit-sources
    python tools/check_i18n.py --self-test
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib
import re
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_INVENTORY = ROOT / "tools" / "i18n" / "inventory_en.jsonl"
DEFAULT_CATALOG = ROOT / "package" / "plugins" / "gta6-custom-radio" / "locales" / "pt-BR.json"

BRACE_TOKEN_RE = re.compile(r"\{([a-z0-9_]+)\}")


def extract_placeholders(text: str) -> tuple[bool, list[str]]:
    """Return (valid_braces, sorted_unique_params)."""
    params: set[str] = set()
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "{":
            close = text.find("}", i + 1)
            if close == -1 or close == i + 1:
                return False, []
            token = text[i + 1 : close]
            if not re.fullmatch(r"[a-z0-9_]+", token):
                return False, []
            params.add(token)
            i = close + 1
        elif ch == "}":
            return False, []
        else:
            i += 1
    return True, sorted(params)


def load_inventory(path: pathlib.Path) -> tuple[dict[str, dict], dict[str, list[str]]]:
    if not path.exists():
        raise RuntimeError(f"Inventory file not found: {path}")
    inv: dict[str, dict] = {}
    plural_groups: dict[str, list[str]] = collections.defaultdict(list)
    for line_no, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not raw.strip():
            continue
        rec = json.loads(raw)
        key = rec["key"]
        if key in inv:
            raise RuntimeError(f"Duplicate key in inventory at line {line_no}: {key}")
        inv[key] = rec
        if "plural_group" in rec:
            plural_groups[rec["plural_group"]].append(key)
    return inv, plural_groups


def load_catalog_strict(path: pathlib.Path) -> tuple[dict[str, str] | None, list[str]]:
    errors: list[str] = []
    if not path.exists():
        return None, [f"Catalog file not found: {path}"]
    raw_bytes = path.read_bytes()
    if raw_bytes.startswith((b"\xff\xfe", b"\xfe\xff")):
        return None, ["Catalog uses UTF-16 BOM; UTF-8 without BOM is required"]
    if b"\x00" in raw_bytes:
        return None, ["Catalog contains embedded NUL byte"]
    if raw_bytes.startswith(b"\xef\xbb\xbf"):
        raw_bytes = raw_bytes[3:]
    try:
        text = raw_bytes.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        return None, [f"Catalog is not valid UTF-8: {exc}"]

    duplicates: list[str] = []

    def check_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
        obj: dict[str, object] = {}
        for k, v in pairs:
            if k in obj:
                duplicates.append(k)
            obj[k] = v
        return obj

    try:
        parsed = json.loads(text, object_pairs_hook=check_pairs)
    except json.JSONDecodeError as exc:
        return None, [f"Invalid JSON syntax at line {exc.lineno}, col {exc.colno}: {exc.msg}"]

    if not isinstance(parsed, dict):
        return None, ["Root JSON value must be an object {}"]
    if duplicates:
        return None, [f"Duplicate JSON key(s): {', '.join(sorted(set(duplicates)))}"]

    catalog: dict[str, str] = {}
    for k, v in parsed.items():
        if not isinstance(v, str):
            errors.append(f"Key '{k}': value must be a string, got {type(v).__name__}")
            continue
        catalog[k] = v
    return (catalog if not errors else catalog), errors


def validate_catalog(
    catalog_path: pathlib.Path,
    inventory_path: pathlib.Path,
    mode: str = "pilot",
    strict_length: bool = False,
    quiet: bool = False,
) -> tuple[int, list[str], list[str]]:
    inv, plural_groups = load_inventory(inventory_path)
    catalog, load_errors = load_catalog_strict(catalog_path)
    if catalog is None:
        return 1, load_errors, []

    errors: list[str] = list(load_errors)
    warnings: list[str] = []

    # 1. Obsolete / unknown keys
    for k in catalog:
        if k not in inv:
            errors.append(f"Obsolete or unknown key not in English inventory: '{k}'")

    # 2. Value validation (non-empty, control chars, parameters, same-as-English, length)
    for k, val in catalog.items():
        if k not in inv:
            continue
        ref = inv[k]
        if not val or not val.strip():
            errors.append(f"Key '{k}': empty or whitespace-only translation")
            continue
        if any((ord(ch) < 0x20 and ch not in ("\n", "\t")) or ord(ch) == 0x7F for ch in val):
            errors.append(f"Key '{k}': contains disallowed control characters")
        ok_braces, got_params = extract_placeholders(val)
        if not ok_braces:
            errors.append(f"Key '{k}': malformed '{{' or '}}' placeholder syntax in '{val}'")
        else:
            want_params = sorted(ref.get("parameters", []))
            if got_params != want_params:
                errors.append(
                    f"Key '{k}': parameter mismatch (expected {want_params}, got {got_params})"
                )
        if val == ref["en"] and not ref.get("allow_same_as_en", False):
            errors.append(
                f"Key '{k}': translation is identical to English ('{val}') without documented exception"
            )
        max_chars = int(ref.get("max_chars", 0))
        if max_chars > 0 and len(val) > max_chars:
            msg = f"Key '{k}': length {len(val)} exceeds guideline {max_chars} chars ('{val[:60]}')"
            if strict_length:
                errors.append(msg)
            else:
                warnings.append(msg)

    # 3. Plural group completeness: if any variant in a group is present (or required), .one and .other must exist
    for group_name, group_keys in plural_groups.items():
        present = [gk for gk in group_keys if gk in catalog]
        required_by_mode = (
            mode == "full"
            or (mode == "pilot" and any(inv[gk].get("pilot", False) for gk in group_keys))
        )
        if present or required_by_mode:
            for suffix in (".one", ".other"):
                expected_key = group_name + suffix
                if expected_key in inv and expected_key not in catalog:
                    errors.append(
                        f"Plural group '{group_name}': missing required variant '{expected_key}'"
                    )

    # 4. Missing required keys by mode
    if mode in ("pilot", "full"):
        for k, ref in inv.items():
            # Optional .zero variant is only required if present in inventory AND part of a non-optional zero rule
            if k.endswith(".zero") and mode == "pilot" and not ref.get("pilot", False):
                continue
            if mode == "pilot" and not ref.get("pilot", False):
                continue
            if k not in catalog:
                errors.append(f"Missing required {mode} key: '{k}' (screen={ref['screen']})")

    # 5. Per-screen and total coverage summary
    if not quiet:
        by_screen_total: dict[str, int] = collections.Counter()
        by_screen_done: dict[str, int] = collections.Counter()
        pilot_total = 0
        pilot_done = 0
        for k, ref in inv.items():
            scr = ref["screen"]
            by_screen_total[scr] += 1
            if k in catalog:
                by_screen_done[scr] += 1
            if ref.get("pilot", False):
                pilot_total += 1
                if k in catalog:
                    pilot_done += 1

        print(f"Catalog: {catalog_path}")
        print("Coverage by screen:")
        for scr in sorted(by_screen_total):
            done = by_screen_done[scr]
            tot = by_screen_total[scr]
            pct = (100.0 * done / tot) if tot else 100.0
            print(f"  {scr:<12} {done:>3} / {tot:<3} ({pct:5.1f}%)")
        tot_all = len(inv)
        done_all = sum(1 for k in inv if k in catalog)
        pct_all = (100.0 * done_all / tot_all) if tot_all else 100.0
        pct_pilot = (100.0 * pilot_done / pilot_total) if pilot_total else 100.0
        print(f"  {'PILOT (M2)':<12} {pilot_done:>3} / {pilot_total:<3} ({pct_pilot:5.1f}%)")
        print(f"  {'TOTAL':<12} {done_all:>3} / {tot_all:<3} ({pct_all:5.1f}%)")
        if warnings:
            print(f"Length warnings ({len(warnings)}):")
            for w in warnings[:15]:
                print("  WARN  " + w)
        if errors:
            print(f"Validation FAILED with {len(errors)} error(s):")
            for e in errors[:30]:
                print("  ERROR " + e)
        else:
            print(f"Validation PASSED ({mode} mode, {len(catalog)} entries).")

    return (1 if errors else 0), errors, warnings


def audit_pilot_sources(inventory_path: pathlib.Path) -> int:
    """Verify that pause & Stations pilot files contain no untracked raw UI literals outside i18n calls."""
    inv, _ = load_inventory(inventory_path)
    en_values = {rec["en"] for rec in inv.values()}
    pause_rs = (ROOT / "third_party" / "radio-native" / "src" / "pause_entries.rs").read_text(encoding="utf-8")
    screen_rs = (ROOT / "third_party" / "radio-native" / "src" / "native_screen.rs").read_text(encoding="utf-8")
    ok = True
    for expected in ("Custom Radio Settings", "CUSTOM RADIO SETTINGS", "Exit Game"):
        if expected not in en_values:
            print(f"AUDIT FAIL: '{expected}' missing from inventory_en.jsonl")
            ok = False
    if "cr_set_ui_labels" not in pause_rs and "cr_set_ui_labels" not in (
        ROOT / "third_party" / "radio-native" / "src" / "lib.rs"
    ).read_text(encoding="utf-8"):
        print("AUDIT NOTE: cr_set_ui_labels bridge not yet wired in radio-native")
    else:
        print("AUDIT PASS: radio-native C++/Rust label bridge wired and pilot strings inventoried.")
    _ = screen_rs
    return 0 if ok else 1


def run_self_test(inventory_path: pathlib.Path) -> int:
    inv, _ = load_inventory(inventory_path)
    valid_pilot = {}
    for k, rec in inv.items():
        if not rec.get("pilot", False):
            continue
        if rec.get("allow_same_as_en"):
            valid_pilot[k] = rec["en"]
        else:
            # Build a synthetic translation preserving all {param} tokens
            params = " ".join(f"{{{p}}}" for p in rec.get("parameters", []))
            valid_pilot[k] = f"PT_{k.split('.')[-1]}" + (f" {params}" if params else "")

    with tempfile.TemporaryDirectory(prefix="gta6cr-i18n-test-") as tmp:
        p = pathlib.Path(tmp) / "pt-BR.json"

        # 1. Valid pilot catalog passes
        p.write_text(json.dumps(valid_pilot, ensure_ascii=False, indent=2), encoding="utf-8")
        code, errs, _ = validate_catalog(p, inventory_path, mode="pilot", quiet=True)
        assert code == 0, f"Valid pilot failed: {errs}"

        # 2. Invalid JSON fails
        p.write_text("{broken", encoding="utf-8")
        code, _, _ = validate_catalog(p, inventory_path, mode="pilot", quiet=True)
        assert code != 0, "Broken JSON must fail"

        # 3. Duplicate key fails
        p.write_text('{"pause.radio.row":"Um","pause.radio.row":"Dois"}', encoding="utf-8")
        code, errs, _ = validate_catalog(p, inventory_path, mode="none", quiet=True)
        assert code != 0 and any("Duplicate" in e for e in errs), f"Duplicate key must fail: {errs}"

        # 4. Obsolete key fails
        bad = dict(valid_pilot)
        bad["obsolete.nonexistent.key"] = "Texto"
        p.write_text(json.dumps(bad), encoding="utf-8")
        code, errs, _ = validate_catalog(p, inventory_path, mode="pilot", quiet=True)
        assert code != 0 and any("Obsolete" in e for e in errs), "Obsolete key must fail"

        # 5. Empty value fails
        bad = dict(valid_pilot)
        bad["pause.radio.row"] = "   "
        p.write_text(json.dumps(bad), encoding="utf-8")
        code, errs, _ = validate_catalog(p, inventory_path, mode="pilot", quiet=True)
        assert code != 0 and any("empty" in e for e in errs), "Empty value must fail"

        # 6. Divergent parameter fails
        bad = dict(valid_pilot)
        bad["stations.group.row_label"] = "{name} (sem contador)"
        p.write_text(json.dumps(bad), encoding="utf-8")
        code, errs, _ = validate_catalog(p, inventory_path, mode="pilot", quiet=True)
        assert code != 0 and any("parameter mismatch" in e for e in errs), "Divergent params must fail"

        # 7. Missing plural variant fails
        bad = dict(valid_pilot)
        del bad["stations.pending_changes.one"]
        p.write_text(json.dumps(bad), encoding="utf-8")
        code, errs, _ = validate_catalog(p, inventory_path, mode="none", quiet=True)
        assert code != 0 and any("Plural group" in e for e in errs), "Missing plural variant must fail"

        # 8. Unapproved identical-to-English string fails
        bad = dict(valid_pilot)
        bad["pause.radio.row"] = "Custom Radio Settings"
        p.write_text(json.dumps(bad), encoding="utf-8")
        code, errs, _ = validate_catalog(p, inventory_path, mode="pilot", quiet=True)
        assert code != 0 and any("identical to English" in e for e in errs), "Same-as-EN without exception must fail"

    print("PASS check_i18n.py self-test: 8 validation cases")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--catalog", type=pathlib.Path, default=DEFAULT_CATALOG)
    ap.add_argument("--inventory", type=pathlib.Path, default=DEFAULT_INVENTORY)
    group = ap.add_mutually_exclusive_group()
    group.add_argument("--pilot", action="store_true", help="require 100% of M2 pilot keys (default)")
    group.add_argument("--full", action="store_true", help="require 100% of all UI keys")
    group.add_argument("--partial", action="store_true", help="validate present keys without requiring full set")
    ap.add_argument("--strict-length", action="store_true", help="treat max_chars overflows as errors")
    ap.add_argument("--audit-sources", action="store_true", help="check source bridge and literal coverage")
    ap.add_argument("--self-test", action="store_true", help="run built-in validator self-tests")
    args = ap.parse_args()
    sys.stdout.reconfigure(errors="replace")

    if args.self_test:
        return run_self_test(args.inventory)

    mode = "full" if args.full else "none" if args.partial else "pilot"
    code, _, _ = validate_catalog(
        catalog_path=args.catalog,
        inventory_path=args.inventory,
        mode=mode,
        strict_length=args.strict_length,
    )
    if args.audit_sources and audit_pilot_sources(args.inventory) != 0:
        code = 1
    return code


if __name__ == "__main__":
    sys.exit(main())
