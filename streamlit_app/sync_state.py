#!/usr/bin/env python3
"""
把 Mac mini 的 bot 狀態打包上傳到 GitHub Release `data-latest`。

流程：
  1. 讀取 pionex-bot/state/*.json + bots.toml
  2. 壓縮成 pionex_state.zip
  3. 透過 gh CLI 更新 data-latest release（建立 or 覆寫 asset）

執行：
  python3 sync_state.py
  python3 sync_state.py --repo datadigshawn/pionex_dashboard --tag data-latest
"""
import argparse
import io
import json
import os
import subprocess
import sys
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
STATE_DIR = BASE_DIR / "pionex-bot" / "state"
BOTS_TOML = BASE_DIR / "pionex-bot" / "bots.toml"


def build_zip() -> Path:
    """把 state/*.json + bots.toml 打包成暫存 zip。"""
    tmp = Path(tempfile.gettempdir()) / "pionex_state.zip"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zf:
        # state JSONs
        for p in STATE_DIR.glob("*.json"):
            zf.write(p, arcname=f"state/{p.name}")
        # bots.toml
        if BOTS_TOML.exists():
            zf.write(BOTS_TOML, arcname="bots.toml")
        # meta
        meta = {
            "synced_at": datetime.now().isoformat(),
            "state_files": [p.name for p in sorted(STATE_DIR.glob("*.json"))],
        }
        zf.writestr("_meta.json", json.dumps(meta, ensure_ascii=False, indent=2))
    return tmp


def gh_release_upload(repo: str, tag: str, zip_path: Path, *, release_name: str = "Bot state snapshot"):
    """確保 release 存在，然後上傳/覆寫 asset。"""
    # 1. 檢查 release 是否存在
    r = subprocess.run(
        ["gh", "release", "view", tag, "--repo", repo],
        capture_output=True, text=True,
    )
    if r.returncode != 0:
        # 建立 release
        print(f"[sync] 建立 release {tag}")
        c = subprocess.run(
            ["gh", "release", "create", tag,
             "--repo", repo,
             "--title", release_name,
             "--notes", "Auto-synced from Mac mini"],
            capture_output=True, text=True,
        )
        if c.returncode != 0:
            print(f"[sync] 建立 release 失敗: {c.stderr}", file=sys.stderr)
            return False

    # 2. 上傳 asset（--clobber 會覆寫）
    print(f"[sync] 上傳 {zip_path.name} 到 {repo}:{tag}")
    c = subprocess.run(
        ["gh", "release", "upload", tag, str(zip_path),
         "--repo", repo, "--clobber"],
        capture_output=True, text=True,
    )
    if c.returncode != 0:
        print(f"[sync] 上傳失敗: {c.stderr}", file=sys.stderr)
        return False

    print(f"[sync] ✅ 完成")
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=os.environ.get("DATA_REPO", "datadigshawn/pionex_dashboard"))
    ap.add_argument("--tag",  default=os.environ.get("DATA_TAG", "data-latest"))
    args = ap.parse_args()

    zp = build_zip()
    size_kb = zp.stat().st_size / 1024
    print(f"[sync] 打包 {zp} ({size_kb:.1f} KB)")

    ok = gh_release_upload(args.repo, args.tag, zp)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
