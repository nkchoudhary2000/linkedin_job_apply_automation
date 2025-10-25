from __future__ import annotations

from pathlib import Path
from typing import List, Literal, Optional, Sequence

from pydantic import BaseModel, Field, field_validator, model_validator


class LoginConfig(BaseModel):
    use_storage_state: bool = True
    storage_state_path: str = "state/storage_state.json"
    two_fa_enabled: bool = False
    login_url: str = "https://www.linkedin.com/login"

    @property
    def storage_path(self) -> Path:
        return Path(self.storage_state_path)


class SearchConfig(BaseModel):
    keywords: Sequence[str | None] | str = Field(default_factory=lambda: ["Python Developer"])
    seniority: Sequence[str] = Field(default_factory=list)
    locations: Sequence[str] = Field(default_factory=list)
    remote: Sequence[str] = Field(default_factory=list)
    date_posted: Literal["past_24_hours", "past_week", "past_month"] = "past_week"
    employment_types: Sequence[str] = Field(default_factory=list)
    only_easy_apply: bool = True
    max_listings: int = 50

    @field_validator("max_listings")
    @classmethod
    def ensure_positive_max(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("max_listings must be greater than zero")
        return v


class ApplyConfig(BaseModel):
    human_in_loop: bool = True
    pause_message: str = (
        "Please complete/verify fields, then press ENTER in the terminal to continue."
    )
    check_resume_attached: bool = True
    cover_letter_behavior: Literal["always", "never", "if_required"] = "if_required"
    per_job_timeout_sec: int = 180
    skip_if_screening_questions: bool = False
    notes_template: str = ""


class DedupeConfig(BaseModel):
    enable: bool = True
    lookback_days: int = 10
    scope: Sequence[Literal["job_id", "company"]] = Field(default_factory=lambda: ["job_id", "company"])

    @field_validator("lookback_days")
    @classmethod
    def ensure_positive(cls, v: int) -> int:
        if v < 0:
            raise ValueError("lookback_days must be non-negative")
        return v


class RateLimitConfig(BaseModel):
    enable: bool = True
    daily_application_cap: int = 15
    min_delay_sec: float = 3.0
    max_delay_sec: float = 8.0

    @model_validator(mode="after")
    def validate_delays(self) -> "RateLimitConfig":
        if self.min_delay_sec < 0 or self.max_delay_sec < 0:
            raise ValueError("Delay values must be non-negative")
        if self.max_delay_sec < self.min_delay_sec:
            raise ValueError("max_delay_sec must be >= min_delay_sec")
        return self


class LoggingConfig(BaseModel):
    csv_path: str = "records/applications.csv"
    json_dir: str = "records/json"
    run_log_dir: str = "records/logs"
    save_job_html_snapshot: bool = False
    verbose: bool = True


class DebugConfig(BaseModel):
    screenshot_on_error: bool = True
    screenshot_dir: str = "records/debug_screens"


class Settings(BaseModel):
    login: LoginConfig
    search: SearchConfig
    apply: ApplyConfig
    dedupe: DedupeConfig
    rate_limits: RateLimitConfig
    logging: LoggingConfig
    debug: DebugConfig
    run_id: str = Field(default_factory=lambda: "")

    @model_validator(mode="after")
    def attach_paths(self) -> "Settings":
        Path(self.logging.json_dir).mkdir(parents=True, exist_ok=True)
        Path(self.logging.csv_path).parent.mkdir(parents=True, exist_ok=True)
        Path(self.logging.run_log_dir).mkdir(parents=True, exist_ok=True)
        Path(self.debug.screenshot_dir).mkdir(parents=True, exist_ok=True)
        self.login.storage_path.parent.mkdir(parents=True, exist_ok=True)
        return self
