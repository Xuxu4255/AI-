from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CategoryCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=100)
    description: Optional[str] = Field(default=None, max_length=1000)


class CategoryUpdate(CategoryCreate):
    pass


class KnowledgeSubmission(BaseModel):
    """知识内容与来源字段；公开性和所有权由服务端处理。"""
    model_config = ConfigDict(str_strip_whitespace=True, extra='forbid')
    title: str = Field(min_length=5, max_length=255)
    content: str = Field(min_length=10, max_length=10000)
    summary: Optional[str] = Field(default=None, max_length=1000)
    category_id: int = Field(gt=0)
    keyword: str = Field(default='', max_length=255)
    source_name: str = Field(default='', max_length=255)
    source_url: Optional[str] = Field(default=None, max_length=500)

    @field_validator('source_url')
    @classmethod
    def validate_source_url(cls, value):
        from urllib.parse import urlsplit
        if not value:
            return None
        parsed = urlsplit(value)
        if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError('来源链接需为不含账号密码的 http 或 https 地址')
        return value
