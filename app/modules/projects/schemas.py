import uuid

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.projects.models import ProjectRole


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None

    @classmethod
    def _normalize_name(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Название проекта не может быть пустым")

        return value

    @model_validator(mode="after")
    def validate_data(self):
        self.name = self._normalize_name(self.name)
        return self


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None

    @model_validator(mode="after")
    def validate_patch(self):
        if not self.model_fields_set:
            raise ValueError("PATCH не должен быть пустым")

        if "name" in self.model_fields_set:
            if self.name is None:
                raise ValueError("Название проекта не может быть null")

            self.name = self.name.strip()

            if not self.name:
                raise ValueError("Название проекта не может быть пустым")

        return self


class ProjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None
    owner_id: uuid.UUID


class ProjectMemberAdd(BaseModel):
    user_id: uuid.UUID


class ProjectMemberRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: uuid.UUID
    project_id: uuid.UUID
    role: ProjectRole
