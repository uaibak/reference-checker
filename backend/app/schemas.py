from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ReferenceCreate(BaseModel):
    text: str = Field(min_length=1)
    source_file: str | None = None
    batch_id: str | None = None


class ReferenceUpdate(BaseModel):
    title: str | None = None
    authors: list[str] | None = None
    first_author: str | None = None
    year: str | None = None
    journal: str | None = None
    volume: str | None = None
    issue: str | None = None
    pages: str | None = None
    doi: str | None = None
    publication_type: str | None = None
    review_notes: str | None = None
    manual_combined_status: str | None = None


class VerificationRunCreate(BaseModel):
    reference_ids: list[int] = Field(default_factory=list)
    batch_id: str | None = None
    sources: list[str] = Field(default_factory=lambda: ["wsc", "scholar"])


class CandidateOut(ORMModel):
    id: int
    source: str
    record_id: str | None = None
    title: str | None = None
    authors: list[str] = Field(default_factory=list)
    year: str | None = None
    journal: str | None = None
    volume: str | None = None
    issue: str | None = None
    pages: str | None = None
    doi: str | None = None
    citation_count: int | None = None
    url: str | None = None
    raw_record: str | None = None
    retrieved_at: datetime


class AttemptOut(ORMModel):
    id: int
    source: str
    strategy: str
    query: str
    url: str | None = None
    status: str
    error_message: str | None = None
    retries: int
    result_count: int
    raw_excerpt: str | None = None
    retrieved_at: datetime
    candidates: list[CandidateOut] = Field(default_factory=list)


class MatchOut(ORMModel):
    id: int
    source: str
    source_status: str
    combined_status: str | None = None
    selected_candidate_id: int | None = None
    title_similarity: float
    author_similarity: float
    journal_similarity: float
    year_match: bool
    doi_match: bool
    confidence: float
    differences: list[str] = Field(default_factory=list)
    evidence: list[dict[str, Any]] = Field(default_factory=list)
    evaluated_at: datetime


class SourceOut(BaseModel):
    key: str
    label: str
    description: str
    adapter_type: str
    capabilities: list[str] = Field(default_factory=list)
    requires_key: bool = False
    configured: bool = True
    default_selected: bool = False


class SourceResultOut(BaseModel):
    status: str
    match: str | None = None
    similarity: float = 0.0
    confidence: float = 0.0
    differences: list[str] = Field(default_factory=list)


class ReferenceOut(ORMModel):
    id: int
    reference_number: str | None = None
    original_citation: str
    source_file: str | None = None
    batch_id: str | None = None
    authors: list[str] = Field(default_factory=list)
    first_author: str | None = None
    year: str | None = None
    title: str | None = None
    journal: str | None = None
    volume: str | None = None
    issue: str | None = None
    pages: str | None = None
    doi: str | None = None
    publication_type: str | None = None
    parsing_confidence: float
    needs_review: bool
    parse_notes: list[str] = Field(default_factory=list)
    review_notes: str | None = None
    manual_combined_status: str | None = None
    created_at: datetime
    wsc_status: str = "NOT SEARCHED"
    scholar_status: str = "NOT SEARCHED"
    wsc_match: str | None = None
    scholar_match: str | None = None
    combined_status: str = "PENDING"
    similarity: float = 0.0
    review_status: str | None = None
    source_results: dict[str, SourceResultOut] = Field(default_factory=dict)


class ReviewCreate(BaseModel):
    source: str | None = None
    candidate_id: int | None = None
    decision: str = Field(pattern="^(ACCEPT|REJECT|UNCERTAIN)$")
    note: str | None = None
    reviewer: str | None = None


class ReviewOut(ORMModel):
    id: int
    source: str | None = None
    candidate_id: int | None = None
    decision: str
    note: str | None = None
    reviewer: str | None = None
    created_at: datetime


class ReferenceDetailOut(ReferenceOut):
    attempts: list[AttemptOut] = Field(default_factory=list)
    candidates: list[CandidateOut] = Field(default_factory=list)
    matches: list[MatchOut] = Field(default_factory=list)
    reviews: list[ReviewOut] = Field(default_factory=list)


class RunOut(ORMModel):
    id: int
    status: str
    sources: list[str]
    total_references: int
    processed_references: int
    current_reference_id: int | None = None
    current_stage: str | None = None
    error_count: int
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None


class DashboardStats(BaseModel):
    total_references: int
    processed_references: int
    verified_in_both: int
    verified_in_wsc: int
    verified_in_scholar: int
    not_located: int
    manual_review: int
    search_errors: int
    latest_run: RunOut | None = None


class DuplicateInfo(BaseModel):
    index: int
    reference_number: str | None = None
    original_citation: str
    matched_id: int | None = None
    matched_reference_number: str | None = None
    reason: str


class ImportResult(BaseModel):
    batch_id: str
    count: int
    references: list[ReferenceOut]
    skipped_duplicates: list[DuplicateInfo] = Field(default_factory=list)


class ReportOut(BaseModel):
    generated_at: datetime
    total_references: int
    references: list[dict[str, Any]]


class PreviewResult(BaseModel):
    count: int
    references: list[dict[str, Any]]
    duplicates: list[DuplicateInfo] = Field(default_factory=list)


class ConfigStatus(BaseModel):
    app_env: str
    source_mode: str
    wsc_adapter: str
    scholar_adapter: str
    scholar_provider: str
    scholar_key_configured: bool
