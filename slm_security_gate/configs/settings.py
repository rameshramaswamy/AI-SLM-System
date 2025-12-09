from pydantic_settings import BaseSettings
from functools import lru_cache

class Settings(BaseSettings):
    # App
    APP_ENV: str = "production"
    
    # Auth
    AUTH_SECRET_KEY: str # Will raise error if missing in Env
    AUTH_ALGORITHM: str = "HS256"
    AUTH_ISSUER: str = "enterprise_idp"
    
    # Security
    PII_ENABLED: bool = True
    ML_WAF_ENABLED: bool = True
    
    # Infrastructure
    REDIS_HOST: str = "localhost"
    ORCHESTRATOR_URL: str = "http://localhost:8000"

    class Config:
        env_file = ".env"

@lru_cache()
def get_settings():
    return Settings()