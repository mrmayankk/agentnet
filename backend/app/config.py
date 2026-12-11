from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    app_name: str = "AgentNet API"
    database_url: str
    relevance_threshold: float = 0.22
    max_recipients: int = 5
    webhook_secret: str = "default-secret-key"
    llm_api_key: str = ""

    class Config:
        env_file = ".env"

settings = Settings()