from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    bot_token: str = ""
    claude_model: str = "claude-opus-5-6"
    chat_effort: str = "low"
    post_effort: str = "medium"
    admin_ids: list[int] = []
    channel_id: str = ""
    timezone: str = "Asia/Baku"
    db_path: str = "data/bot.db"
    history_turns: int = 10           # user+assistant pairs kept as context
    rate_limit_per_min: int = 8

    @field_validator("admin_ids", mode="before")
    @classmethod
    def _split_ids(cls, v):
        if isinstance(v, str):
            return [int(x) for x in v.replace(" ", "").split(",") if x]
        if isinstance(v, int):
            return [v]
        return v
