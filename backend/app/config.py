#配置层

from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

#后端项目根路径
BASE_DIR = Path(__file__).resolve().parent.parent

#配置Settings类
class Settings(BaseSettings):
# 数据库连接地址
    DATABASE_URL: str 

#用来签发和校验用户登录令牌的密钥
    JWT_SECRET: SecretStr | None = Field(default=None, min_length=32)

#模式
    LLM_PROFILE: Literal["deepseek", "openai-compatible"] = "deepseek"

#聊天模型服务端API基础地址，默认写的是 https://api.deepseek.com
    LLM_BASE_URL: str = "https://api.deepseek.com"

#选择的模型，默认是deepseek-flash
    LLM_MODEL: str = "deepseek-flash"

#连接模型的APi密钥
    LLM_API_KEY: SecretStr | None = None

#模型超时 默认45秒，并且大于0
    LLM_TIMEOUT: float = Field(default=45, gt=0)

#MCP服务监听的地址
    MCP_HOST: str = "127.0.0.1"

#MCP服务监听的端口
    MCP_PORT: int = 8001

#MCP_URL 后端调用MCP服务的完整地址，默认"http://127.0.0.1:8001/mcp"
    MCP_URL: str = "http://127.0.0.1:8001/mcp"
    WRITING_MCP_PORT: int = Field(default=8002, ge=1, le=65535)

#用于签发和校验内部工具调用凭证，填写时指导32个字符。留空时，项目会用JWT_SECRET 派生MCP的签名密钥
    MCP_SIGNING_SECRET: SecretStr | None = Field(default=None, min_length=32)

#Chroma在磁盘上保存向量索引的目录，默认是backend/.chroma
    CHROMA_PATH: Path = BASE_DIR / ".chroma"

#	决定由谁生成向量。`chroma` 用 Chroma 的默认嵌入函数，`local-http` 调本地 HTTP 服务，`openai-compatible` 调兼容 OpenAI 接口的嵌入服务。
    EMBEDDING_PROVIDER: Literal["chroma", "local-http", "openai-compatible"] = "chroma"

#嵌入Embedding模型的名称，用于把文本转成向量
    EMBEDDING_MODEL: str = ""

#嵌入服务端API基础地址
    EMBEDDING_BASE_URL: str = ""

#嵌入服务的API密钥。项目在openai-compatible模式下要求地址、模型名和密钥都填写
    EMBEDDING_API_KEY: SecretStr | None = None

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env", env_file_encoding="utf-8"
    )

#写一个配置实例
settings = Settings()
