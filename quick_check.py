from __future__ import annotations

import json
import os
from datetime import datetime, timezone

from config import SEEN_CODES_FILE
from sources import collect_sources


def write_output(should_run: bool, reason: str) -> None:
    """GitHub Actions に重い交換処理を続けるか通知する。"""
    value = "true" if should_run else "false"
    output_file = os.environ.get("GITHUB_OUTPUT", "").strip()

    if output_file:
        with open(output_file, "a", encoding="utf-8") as file_handle:
            file_handle.write(f"should_run={value}\n")
            file_handle.write(f"reason={reason}\n")

    print(f"should_run={value}")
    print(f"reason={reason}")



def load_seen_codes():
    if not SEEN_CODES_FILE.exists():
        return False, set(), {}

    try:
        data = json.loads(
            SEEN_CODES_FILE.read_text(encoding="utf-8")
        )
    except (json.JSONDecodeError, OSError):
        return False, set(), {}

    initialized = bool(data.get("initialized", False))

    seen_codes = {
        str(code).strip()
        for code in data.get("seen_codes", [])
        if str(code).strip()
    }

    validation_retry = dict(
        data.get("validation_retry_codes", {})
    )

    return initialized, seen_codes, validation_retry




def main() -> int:
    initialized, seen_codes, validation_retry = load_seen_codes()

    if not initialized:
        write_output(True, "state_not_initialized")
        return 0

    # 再検証予定時刻に達したコードを確認
    current_time = datetime.now(timezone.utc)
    due_codes = set()

    for code, info in validation_retry.items():
        next_retry = datetime.fromisoformat(
            info["next_retry_at"]
        )

        if current_time >= next_retry:
            due_codes.add(code)

    if due_codes:
        print(f"再検証対象コード: {sorted(due_codes)}")
        write_output(True, "validation_retry_due")
        return 0

    sources, errors = collect_sources()

    if errors or not sources:
        write_output(True, "source_error")
        return 0

    current_codes: set[str] = set()

    for codes in sources.values():
        current_codes.update(codes)

    # 処理済み・再検証待ちのコードを除外
    new_codes = sorted(
        current_codes - seen_codes - set(validation_retry),
        key=str.casefold
    )

    if new_codes:
        print(f"新しいギフトコード候補: {new_codes}")
        write_output(True, "new_code")
    else:
        print("新しいギフトコードはありません。")
        write_output(False, "no_new_code")

    return 0



if __name__ == "__main__":
    raise SystemExit(main())
