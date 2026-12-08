from __future__ import annotations
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

_SEED = ["AI agent", "multi-agent", "RAG", "LLM inference", "voice", "robotics", "python backend"]


@dataclass(frozen=True)
class ProviderChoice:
    name: str
    base_url: str
    api_key: str
    model: str


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # 飞书配置
    feishu_app_id: str = ""
    feishu_app_secret: str = ""
    feishu_target_chat_id: str = ""
    feishu_allowlist: list[str] = []

    # GitHub 配置
    github_token: str = ""
    github_api_base_url: str = "https://api.github.com"
    github_http_timeout: float = 20.0
    github_search_per_page: int = 20

    # 推送配置
    push_hour: int = 9
    push_minute: int = 0
    push_timezone: str = "Asia/Shanghai"
    top_n: int = 5
    seed_keywords: list[str] = list(_SEED)
    candidate_min_stars: int = 50
    candidate_window_days: int = 14

    # 反馈/画像配置
    feedback_rewrite_threshold: int = 5  # 累积多少条 👍/👎 触发画像重写

    # 日志配置
    log_level: str = "INFO"

    # 仪表板配置
    dashboard_port: int = 8765
    dashboard_password: str = ""  # 留空不鉴权；填了则 API 请求需 Authorization: Bearer <password>

    # 模型 provider 配置
    default_provider: str = "deepseek"
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_api_key: str = ""
    deepseek_model: str = "deepseek-chat"
    volcengine_base_url: str = "https://ark.cn-beijing.volces.com/api/coding/v3"
    volcengine_api_key: str = ""
    volcengine_model: str = "doubao-seed-2.0-code"

    # MCP 配置（v1 预留，留空则不启用）
    github_mcp_url: str = ""
    github_mcp_token: str = ""

    # Ollama 本地模型配置
    ollama_base_url: str = "http://localhost:11434/v1"
    ollama_model: str = "qwen2.5:3b"

    # 数据目录
    data_dir: Path = Path("data")

    def current_provider(self) -> ProviderChoice:
        table = {
            "deepseek": ProviderChoice("deepseek", self.deepseek_base_url, self.deepseek_api_key, self.deepseek_model),
            "volcengine": ProviderChoice("volcengine", self.volcengine_base_url, self.volcengine_api_key, self.volcengine_model),
            "ollama": ProviderChoice("ollama", self.ollama_base_url, "", self.ollama_model),
        }
        if self.default_provider not in table:
            raise ValueError(f"未知 provider {self.default_provider!r}; 可选: {sorted(table)}")
        return table[self.default_provider]

    @property
    def db_path(self) -> Path:
        return self.data_dir / "gitscout.db"

    @property
    def profile_path(self) -> Path:
        return self.data_dir / "profile.md"

    @property
    def checkpoint_path(self) -> Path:
        return self.data_dir / "checkpoints.db"


def assert_not_anaconda() -> None:
    """禁止 anaconda 启动(缺 lark_oapi 且会双跑)。
    允许 conda 子环境(如 cat_dev)和 docker，通过 GITSCOUT_ALLOW_CONDA=1 显式放行。
    """
    if os.environ.get("GITSCOUT_ALLOW_CONDA") == "1":
        return
    if os.environ.get("CONDA_DEFAULT_ENV"):
        # 在 conda 子环境中（如 cat_dev），需要显式放行
        return
    p = sys.prefix.lower()
    if "anaconda" in p:
        raise RuntimeError(
            f"禁止在 anaconda base 下启动,请用 conda activate cat_dev 或 .venv "
            f"(sys.prefix={sys.prefix})"
        )
