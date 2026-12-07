"""
AI Personal Finance Manager - Configuration Loader
"""

import os
import tempfile
import yaml
from pathlib import Path
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field


@dataclass
class AppConfig:
    name: str = "AI Personal Finance Manager"
    version: str = "2.0.0"
    debug: bool = False
    environment: str = "development"


@dataclass
class DatabaseConfig:
    type: str = "sqlite"
    path: str = "data/finance_manager.db"
    backup_enabled: bool = True
    backup_interval_hours: int = 24


@dataclass
class APIConfig:
    host: str = "0.0.0.0"
    port: int = 8000
    reload: bool = False
    workers: int = 1
    cors_origins: List[str] = field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:8000",
            "http://127.0.0.1:8000",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ]
    )


@dataclass
class AIModelConfig:
    provider: str = "groq"
    model_name: str = "qwen/qwen3.8-27b"
    fast_model_name: str = "qwen/qwen3.8-27b"
    api_key_env: str = "GROQ_API_KEY"
    temperature: float = 0.2
    max_tokens: int = 1500
    timeout_seconds: int = 25
    fallback_models: List[str] = field(default_factory=list)
    task_routing: Dict[str, str] = field(default_factory=dict)


@dataclass
class MLModelConfig:
    categorization: Dict[str, Any] = field(default_factory=dict)
    anomaly_detection: Dict[str, Any] = field(default_factory=dict)
    forecasting: Dict[str, Any] = field(default_factory=dict)
    clustering: Dict[str, Any] = field(default_factory=dict)


@dataclass
class FinancialConfig:
    default_currency: str = "INR"
    supported_currencies: List[str] = field(default_factory=lambda: ["INR", "USD", "EUR", "GBP", "JPY"])
    budget_defaults: Dict[str, Any] = field(default_factory=dict)
    health_score_weights: Dict[str, float] = field(default_factory=dict)
    subscription_detection: Dict[str, Any] = field(default_factory=dict)


@dataclass
class FileProcessingConfig:
    max_file_size_mb: int = 25
    supported_formats: List[str] = field(default_factory=lambda: ["csv", "xlsx", "xls"])
    csv: Dict[str, Any] = field(default_factory=dict)
    column_mappings: Dict[str, List[str]] = field(default_factory=dict)


@dataclass
class CacheConfig:
    enabled: bool = True
    type: str = "memory"
    ttl_seconds: int = 300
    max_size_mb: int = 100


@dataclass
class LoggingConfig:
    level: str = "INFO"
    format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    file: str = "logs/finance_manager.log"
    max_file_size_mb: int = 10
    backup_count: int = 5
    audit: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PerformanceConfig:
    max_query_time_seconds: float = 1.0
    max_ai_response_time_seconds: float = 2.0
    max_file_processing_time_seconds: float = 5.0
    async_workers: int = 4
    task_queue_size: int = 100


@dataclass
class SecurityConfig:
    hash_algorithm: str = "sha256"
    pbkdf2_iterations: int = 600000
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    max_failed_login_attempts: int = 5
    lockout_minutes: int = 15
    webhook_replay_window_seconds: int = 300
    data_retention_days: int = 2555
    session_timeout_minutes: int = 30
    rate_limit: Dict[str, Any] = field(default_factory=dict)


@dataclass
class FeaturesConfig:
    ai_chat: bool = True
    ai_insights: bool = True
    anomaly_detection: bool = True
    subscription_detection: bool = True
    spending_forecasting: bool = True
    behavioral_clustering: bool = True
    vector_search: bool = True
    data_versioning: bool = True
    audit_logging: bool = True
    upi_webhooks: bool = True
    goals_engine: bool = True
    net_worth_tracking: bool = True


class Config:
    """Main configuration class"""

    def __init__(self, config_path: Optional[str] = None):
        self._config_path = config_path or self._find_config_file()
        self._raw_config = self._load_config()

        self.app = AppConfig(**self._raw_config.get('app', {}))
        self.database = DatabaseConfig(**self._raw_config.get('database', {}))
        self.api = APIConfig(**self._raw_config.get('api', {}))
        self.ai_models = AIModelConfig(**self._raw_config.get('ai_models', {}))
        self.ml_models = MLModelConfig(**self._raw_config.get('ml_models', {}))
        self.financial = FinancialConfig(**self._raw_config.get('financial', {}))
        self.file_processing = FileProcessingConfig(**self._raw_config.get('file_processing', {}))
        self.cache = CacheConfig(**self._raw_config.get('cache', {}))
        self.logging = LoggingConfig(**self._raw_config.get('logging', {}))
        self.performance = PerformanceConfig(**self._raw_config.get('performance', {}))
        self.security = SecurityConfig(**self._raw_config.get('security', {}))
        self.features = FeaturesConfig(**self._raw_config.get('features', {}))

    def _find_config_file(self) -> str:
        """Find configuration file in standard locations"""
        project_root = Path(__file__).resolve().parent.parent
        possible_paths = [
            os.environ.get('AI_FINANCE_CONFIG'),
            str(project_root / 'config' / 'settings.yaml'),
            'config/settings.yaml',
            '../config/settings.yaml',
        ]
        for path in possible_paths:
            if path and os.path.exists(path):
                return path
        return str(project_root / 'config' / 'settings.yaml')

    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from YAML file"""
        if not os.path.exists(self._config_path):
            return {}
        try:
            with open(self._config_path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f) or {}
        except Exception:
            return {}

    def get_ai_api_key(self) -> Optional[str]:
        return os.environ.get(self.ai_models.api_key_env)

    def get_model_for_task(self, task: str) -> str:
        return self.ai_models.task_routing.get(task, self.ai_models.model_name)

    @staticmethod
    def is_serverless_env() -> bool:
        return bool(os.environ.get("VERCEL") or os.environ.get("AWS_LAMBDA_FUNCTION_NAME"))

    def get_database_path(self) -> str:
        env_db = os.environ.get('DB_PATH')
        if env_db:
            path = env_db
        elif self.is_serverless_env():
            return str(Path(tempfile.gettempdir()) / "aurelia_data" / "finance_manager.db")
        else:
            path = self.database.path
        if not os.path.isabs(path):
            config_dir = os.path.dirname(self._config_path)
            project_root = os.path.dirname(config_dir)
            path = os.path.join(project_root, path)
        return path

    def ensure_directories(self):
        db_path = self.get_database_path()
        db_dir = os.path.dirname(db_path)
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)
        if self.is_serverless_env():
            return
        try:
            log_dir = os.path.dirname(self.logging.file)
            if log_dir:
                os.makedirs(log_dir, exist_ok=True)
            audit_log_dir = os.path.dirname(self.logging.audit.get('file', 'logs/audit.log'))
            if audit_log_dir:
                os.makedirs(audit_log_dir, exist_ok=True)
        except OSError:
            pass


_config_instance: Optional[Config] = None


def get_config(config_path: Optional[str] = None) -> Config:
    global _config_instance
    if _config_instance is None or config_path is not None:
        _config_instance = Config(config_path)
    return _config_instance


def reload_config(config_path: Optional[str] = None) -> Config:
    global _config_instance
    _config_instance = Config(config_path)
    return _config_instance
