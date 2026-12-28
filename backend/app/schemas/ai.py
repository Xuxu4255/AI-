from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Scope(BaseModel):
    model_config = ConfigDict(extra="forbid")
    space: Literal["personal", "public"] = "personal"
    category_id: int | None = Field(default=None, gt=0)
    knowledge_id: int | None = Field(default=None, gt=0)


class ChatInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: str | None = Field(default=None, min_length=32, max_length=32)
    scope: Scope = Field(default_factory=Scope)
    mode: Literal["chat", "quiz"] = "chat"
    quiz_count: int = Field(default=3, ge=1, le=8)


class SearchInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    query: str = Field(min_length=1, max_length=500)
    scope: Scope = Field(default_factory=Scope)
    mode: Literal["semantic", "keyword"] = "semantic"


class Question(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    prompt: str = Field(min_length=1, max_length=500)
    options: list[str] = Field(min_length=4, max_length=4)
    answer_index: int = Field(ge=0, le=3)
    explanation: str = Field(min_length=1, max_length=800)
    source_number: int = Field(ge=1)

    @model_validator(mode="after")
    def check_options(self):
        normalized = {option.strip().casefold() for option in self.options}
        if len(normalized) != 4 or "" in normalized or any(len(option) > 300 for option in self.options):
            raise ValueError("题目必须有四个互不相同的有效选项")
        return self


class QuizDraft(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    title: str = Field(min_length=1, max_length=100)
    questions: list[Question] = Field(min_length=1, max_length=8)


class QuizSubmit(BaseModel):
    answers: list[int | None] = Field(min_length=1, max_length=8)

    @model_validator(mode="after")
    def check_answers(self):
        if any(answer is not None and not 0 <= answer <= 3 for answer in self.answers):
            raise ValueError("选项编号须在 0 到 3 之间")
        return self
