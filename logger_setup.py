"""로깅 설정 모듈 - RotatingFileHandler 지원"""

import logging
from logging.handlers import RotatingFileHandler


def setup_logger(name: str = "translator") -> logging.Logger:
    """로거를 설정합니다. 5MB * 3개 파일 로테이션."""
    _logger = logging.getLogger(name)
    if _logger.handlers:
        return _logger

    _logger.setLevel(logging.INFO)
    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")

    # 파일 핸들러 (5MB, 최대 3개 백업)
    file_handler = RotatingFileHandler(
        "translator.log",
        maxBytes=5 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)

    # 콘솔 핸들러
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    _logger.addHandler(file_handler)
    _logger.addHandler(console_handler)

    return _logger


logger = setup_logger()
