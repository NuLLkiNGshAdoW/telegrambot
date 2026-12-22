"""Optional S3-compatible off-site backup uploads."""

from pathlib import Path
from contextlib import closing
import sqlite3
import tempfile


def upload_backup(
    path: str | Path,
    bucket: str,
    prefix: str = "telegram-publisher",
    endpoint_url: str = "",
    region: str = "",
) -> str:
    """Upload a backup without logging credentials and return its object key."""
    backup_path = Path(path)
    if not bucket:
        raise ValueError("S3 bucket is required")

    import boto3

    client_options = {}
    if endpoint_url:
        client_options["endpoint_url"] = endpoint_url
    if region:
        client_options["region_name"] = region
    client = boto3.client("s3", **client_options)
    safe_prefix = prefix.strip("/")
    key = f"{safe_prefix}/{backup_path.name}" if safe_prefix else backup_path.name
    client.upload_file(str(backup_path), bucket, key)
    return key


def verify_remote_backup(
    bucket: str,
    key: str,
    endpoint_url: str = "",
    region: str = "",
) -> tuple[bool, str]:
    """Download an object from S3-compatible storage and run a restore drill."""
    try:
        import boto3

        client_options = {}
        if endpoint_url:
            client_options["endpoint_url"] = endpoint_url
        if region:
            client_options["region_name"] = region
        client = boto3.client("s3", **client_options)
        with tempfile.TemporaryDirectory(prefix="telegram-s3-verify-") as workdir:
            local_path = Path(workdir) / "remote-backup.sqlite3"
            client.download_file(bucket, key, str(local_path))
            return verify_backup_restore(local_path)
    except Exception as exc:
        return False, str(exc)[:300]


def verify_backup_restore(path: str | Path) -> tuple[bool, str]:
    """Restore a backup into a temporary SQLite file and validate core tables."""
    backup_path = Path(path)
    if not backup_path.is_file():
        return False, "файл резервной копии не найден"
    try:
        with tempfile.TemporaryDirectory(
            prefix="telegram-backup-verify-", dir=backup_path.parent
        ) as workdir:
            restored_path = Path(workdir) / "restored.sqlite3"
            with closing(sqlite3.connect(backup_path)) as source, closing(
                sqlite3.connect(restored_path)
            ) as target:
                source.backup(target)
            with closing(sqlite3.connect(restored_path)) as restored:
                check = str(restored.execute("PRAGMA integrity_check").fetchone()[0])
                if check != "ok":
                    return False, check
                tables = {
                    row[0]
                    for row in restored.execute(
                        "SELECT name FROM sqlite_master WHERE type = 'table'"
                    )
                }
                missing = {"drafts", "sources"}.difference(tables)
                if missing:
                    return False, f"отсутствуют таблицы: {', '.join(sorted(missing))}"
        return True, "восстановление и проверка прошли успешно"
    except (OSError, sqlite3.Error) as exc:
        return False, str(exc)[:300]
