from pydantic import BaseModel, ConfigDict, Field, model_validator


class ArticleSection(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=1)
    content: str = Field(min_length=1)


class GeneratedArticlePayload(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    headline: str = Field(min_length=1)
    dek: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    sections: list[ArticleSection] = Field(min_length=1)

    @model_validator(mode="after")
    def ensure_section_titles_are_unique(self) -> "GeneratedArticlePayload":
        titles = [section.title.casefold() for section in self.sections]
        if len(titles) != len(set(titles)):
            raise ValueError("section titles must be unique")
        return self

