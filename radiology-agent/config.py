from pydantic_settings import  BaseSettings


class Settings(BaseSettings):
    DEFAULT_MODEL: str 
    OLLAMA_HOST: str


    class Config:
        env_file = ".env"


def get_settings() -> Settings:
    return Settings()