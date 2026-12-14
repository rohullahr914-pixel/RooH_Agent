from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')
    groq_api_key: str = ''
    groq_model: str = 'openai/gpt-oss-20b'
    database_url: str = ''
    storage_backend: str = 'sqlite'
    knowledge_path: str = 'data/knowledge.sqlite3'
    auth_path: str = 'data/auth.sqlite3'
    auth_backend: str = 'local'
    supabase_url: str = ''
    supabase_anon_key: str = ''
    embedding_model: str = 'intfloat/multilingual-e5-small'
    state_path: str = 'data/state.sqlite3'
    manifest_path: str = 'data/textbook_sources.json'
    books_path: str = 'data/books'
    requests_per_minute: int = Field(8, ge=1)
    requests_per_day: int = Field(60, ge=1)
    global_generations_per_day: int = Field(500, ge=1)
    max_output_tokens: int = Field(1200, ge=128, le=4096)
    cache_seconds: int = Field(3600, ge=0)
    dev_auth_token: str = ''
