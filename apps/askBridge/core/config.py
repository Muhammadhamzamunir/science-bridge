from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    openai_api_key: str
    mongodb_uri: str
    redis_url: str
    chromadb_path: str

settings = Settings()
