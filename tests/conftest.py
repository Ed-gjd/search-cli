"""pytest 共享配置"""

from pathlib import Path
from typing import Generator

import pytest


@pytest.fixture
def tmp_path() -> Generator[Path, None, None]:
    """提供临时目录（兼容各类环境）"""
    import tempfile
    with tempfile.TemporaryDirectory(prefix="search_cli_test_") as td:
        yield Path(td)
