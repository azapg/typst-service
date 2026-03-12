from typing import Any

from pydantic import BaseModel, Field, HttpUrl

class CreateTemplateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    typst_code: str = Field(min_length=1)


class CreateTemplateResponse(BaseModel):
    template_id: str


class TemplateSummary(BaseModel):
    template_id: str
    name: str
    created_at: str


class TemplateDetail(TemplateSummary):
    typst_code: str


class UpdateTemplateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    typst_code: str = Field(min_length=1)


class CompileRequest(BaseModel):
    template_id: str = Field(min_length=1)
    format: str
    data: dict[str, Any] = Field(default_factory=dict)
    assets: dict[str, HttpUrl] = Field(default_factory=dict)

