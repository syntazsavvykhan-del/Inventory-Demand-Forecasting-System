"""Download H&M articles.csv and transactions_train.csv from Hugging Face.

Inspects the repository file tree first to verify exact paths, downloads the
target CSV files via ``huggingface_hub``, copies them into ``data/raw/`` without
modifying or overwriting any existing files in ``data/raw/``, and prints the
final file sizes.
"""

from pathlib import Path
import shutil

from huggingface_hub import HfApi, hf_hub_download


REPO_ID = "einrafh/hnm-fashion-recommendations-data"
REPO_TYPE = "dataset"
TARGET_FILES = {
    "data/raw/articles.csv": "articles.csv",
    "data/raw/transactions_train.csv": "transactions_train.csv",
}

ROOT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT_DIR / "data" / "raw"


def format_size(num_bytes: int) -> str:
    """Format byte size into a human-readable string."""
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024.0 or unit == "TB":
            return f"{size:.2f} {unit}"
        size /= 1024.0
    return f"{num_bytes} B"


def verify_repo_files(repo_id: str = REPO_ID) -> dict[str, int | None]:
    """Verify that expected files exist in the Hugging Face dataset repository."""
    api = HfApi()
    entries = list(
        api.list_repo_tree(
            repo_id=repo_id,
            path_in_repo="data/raw",
            repo_type=REPO_TYPE,
            recursive=False,
        )
    )
    available = {entry.path: getattr(entry, "size", None) for entry in entries}

    missing = [repo_path for repo_path in TARGET_FILES if repo_path not in available]
    if missing:
        raise FileNotFoundError(
            f"Expected files not found in {repo_id}: {missing}. "
            f"Available in data/raw: {sorted(available)}"
        )
    return available


def main() -> None:
    """Verify remote filenames, download to data/raw/, and report file sizes."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    available = verify_repo_files(REPO_ID)

    print(f"Verified remote files in {REPO_ID}:")
    for repo_path in TARGET_FILES:
        remote_size = available.get(repo_path)
        size_str = format_size(remote_size) if remote_size is not None else "unknown"
        print(f"  - {repo_path} ({remote_size} bytes / {size_str})")
    print()

    for repo_path, local_name in TARGET_FILES.items():
        dest_path = RAW_DIR / local_name
        if dest_path.exists():
            size_bytes = dest_path.stat().st_size
            print(
                f"Skipping existing file (not overwriting): {dest_path} "
                f"({size_bytes:,} bytes / {format_size(size_bytes)})"
            )
            continue

        print(f"Downloading {repo_path}...")
        cached_path = Path(
            hf_hub_download(
                repo_id=REPO_ID,
                filename=repo_path,
                repo_type=REPO_TYPE,
            )
        )
        shutil.copyfile(cached_path, dest_path)

        size_bytes = dest_path.stat().st_size
        print(
            f"Saved: {dest_path} "
            f"({size_bytes:,} bytes / {format_size(size_bytes)})"
        )

    print("\nCurrent files in data/raw/:")
    for item in sorted(RAW_DIR.iterdir()):
        if item.is_file():
            size_bytes = item.stat().st_size
            print(f"  - {item.name}: {size_bytes:,} bytes ({format_size(size_bytes)})")


if __name__ == "__main__":
    main()
