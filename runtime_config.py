"""Runtime configuration validation, kept independent for unit testing."""

from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def validate_runtime_config(
    web_host: str,
    dashboard_token: str,
    timezone_name: str,
    s3_bucket: str = "",
    aws_access_key_id: str = "",
    aws_secret_access_key: str = "",
) -> None:
    problems = []
    if web_host not in {"127.0.0.1", "localhost", "::1"} and not dashboard_token:
        problems.append("DASHBOARD_TOKEN обязателен при WEB_HOST, доступном из сети")
    try:
        ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError, ValueError):
        problems.append(f"TIMEZONE содержит неизвестную зону: {timezone_name}")
    if bool(aws_access_key_id) != bool(aws_secret_access_key):
        problems.append("AWS_ACCESS_KEY_ID и AWS_SECRET_ACCESS_KEY нужно задать вместе")
    if (aws_access_key_id or aws_secret_access_key) and not s3_bucket:
        problems.append("Для S3-ключей нужно указать BACKUP_S3_BUCKET")
    if problems:
        raise ValueError("; ".join(problems))
