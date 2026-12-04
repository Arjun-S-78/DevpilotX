"""Repository connection and status schemas."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class RepositoryConnectRequest(BaseModel):
    """Request to connect a read-only GitHub, Git, or local repository to a project."""

    project_id: UUID
    name: str = Field(min_length=1, max_length=150)
    provider: Literal["github", "local", "git"] = "github"
    repo_url: str | None = Field(default=None, max_length=500)
    local_path: str | None = Field(default=None, max_length=500)
    default_branch: str = Field(default="main", min_length=1, max_length=100)

    @model_validator(mode="after")
    def validate_source_location(self):
        """Ensure either repo_url or local_path matches the selected provider."""
        if self.provider in ("github", "git") and not self.repo_url:
            raise ValueError("repo_url is required for github or git providers.")
        if self.provider == "local" and not self.local_path:
            raise ValueError("local_path is required for local provider.")
        if self.repo_url and not (
            self.repo_url.startswith("https://") or self.repo_url.startswith("http://")
        ):
            raise ValueError("repo_url must use http:// or https://.")
        return self


class RepositoryResponse(BaseModel):
    """Public repository metadata (credentials are always redacted/omitted)."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    name: str
    provider: str
    repo_url: str | None
    local_path: str | None
    default_branch: str
    access_mode: str
    connection_status: str
    last_commit_sha: str | None
    last_synced_at: datetime | None
    status_message: str | None
    created_at: datetime
    updated_at: datetime
