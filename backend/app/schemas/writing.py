"""Writing requests use the same UTF-16 positions as CodeMirror."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra='forbid')


class Snapshot(StrictModel):
    title: str = Field(default='', max_length=2000)
    category: str = Field(default='', max_length=100)
    content: str = Field(max_length=50000)
    start: int = Field(ge=0)
    end: int = Field(ge=0)
    version: int = Field(ge=0)

    @model_validator(mode='after')
    def validate_selection(self):
        raw = self.content.encode('utf-16-le')
        if self.start > self.end or self.end * 2 > len(raw):
            raise ValueError('文档选区越界')
        raw[:self.start * 2].decode('utf-16-le')
        raw[:self.end * 2].decode('utf-16-le')
        return self

    def selection(self):
        raw = self.content.encode('utf-16-le')
        return tuple(len(raw[:offset * 2].decode('utf-16-le')) for offset in (self.start, self.end))

    def position(self, index):
        return len(self.content[:index].encode('utf-16-le')) // 2


class Turn(StrictModel):
    role: Literal['user', 'assistant']
    text: str = Field(max_length=6000)


class WritingRequest(StrictModel):
    message: str = Field(min_length=1, max_length=3000)
    mode: Literal['auto', 'chat', 'edit']
    document: Snapshot
    history: list[Turn] = Field(default_factory=list, max_length=12)


class Edit(StrictModel):
    operation: Literal['insert', 'append', 'replace', 'delete', 'code']
    target: Literal['selection', 'document', 'match', 'cursor', 'section', 'block'] = 'selection'
    match: str = Field(default='', max_length=2000)
    index: int = Field(default=1, ge=1)
    instruction: str = Field(default='', max_length=2000)
