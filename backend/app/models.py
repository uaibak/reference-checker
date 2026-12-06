from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Table,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class SourceStatus:
    FOUND = "FOUND"
    POSSIBLE_MATCH = "POSSIBLE MATCH"
    NOT_FOUND = "NOT FOUND"
    MANUAL_REVIEW = "MANUAL REVIEW"
    SEARCH_ERROR = "SEARCH ERROR"
    NOT_SEARCHED = "NOT SEARCHED"
    SKIPPED = "SKIPPED"


class CombinedStatus:
    PENDING = "PENDING"
    VERIFIED_IN_BOTH = "VERIFIED IN BOTH"
    VERIFIED_IN_WSC = "VERIFIED IN WSC"
    VERIFIED_IN_SCHOLAR = "VERIFIED IN GOOGLE SCHOLAR"
    VERIFIED_IN_SCHOLAR_WSC_REVIEW = "VERIFIED IN GOOGLE SCHOLAR; WSC REVIEW"
    VERIFIED_IN_WSC_SCHOLAR_ERROR = "VERIFIED IN WSC; SCHOLAR ERROR"
    VERIFIED_IN_SCHOLAR_WSC_ERROR = "VERIFIED IN GOOGLE SCHOLAR; WSC ERROR"
    NOT_LOCATED = "NOT LOCATED IN EITHER SOURCE"
    NOT_LOCATED_IN_SEARCHED = "NOT LOCATED IN SEARCHED SOURCE"
    VERIFICATION_INCOMPLETE = "VERIFICATION INCOMPLETE"
    MANUAL_REVIEW_REQUIRED = "MANUAL REVIEW REQUIRED"
    PARTIAL = "PARTIALLY VERIFIED"


run_references = Table(
    "run_references",
    Base.metadata,
    Column("run_id", ForeignKey("verification_runs.id", ondelete="CASCADE"), primary_key=True),
    Column("reference_id", ForeignKey("references.id", ondelete="CASCADE"), primary_key=True),
)


class Reference(Base):
    __tablename__ = "references"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    reference_number: Mapped[str | None] = mapped_column(String(32))
    original_citation: Mapped[str] = mapped_column(Text, nullable=False)
    source_file: Mapped[str | None] = mapped_column(String(255))
    batch_id: Mapped[str | None] = mapped_column(String(64), index=True)

    authors: Mapped[list] = mapped_column(JSON, default=list)
    first_author: Mapped[str | None] = mapped_column(String(255))
    year: Mapped[str | None] = mapped_column(String(16))
    title: Mapped[str | None] = mapped_column(Text)
    journal: Mapped[str | None] = mapped_column(Text)
    volume: Mapped[str | None] = mapped_column(String(64))
    issue: Mapped[str | None] = mapped_column(String(64))
    pages: Mapped[str | None] = mapped_column(String(64))
    doi: Mapped[str | None] = mapped_column(String(255))
    publication_type: Mapped[str | None] = mapped_column(String(64))

    parsing_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False)
    parse_notes: Mapped[list] = mapped_column(JSON, default=list)
    review_notes: Mapped[str | None] = mapped_column(Text)
    manual_combined_status: Mapped[str | None] = mapped_column(String(128))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    attempts: Mapped[list["SearchAttempt"]] = relationship(
        back_populates="reference", cascade="all, delete-orphan"
    )
    candidates: Mapped[list["CandidateRecord"]] = relationship(
        back_populates="reference", cascade="all, delete-orphan"
    )
    matches: Mapped[list["MatchResult"]] = relationship(
        back_populates="reference", cascade="all, delete-orphan"
    )
    runs: Mapped[list["VerificationRun"]] = relationship(
        secondary=run_references, back_populates="references"
    )
    reviews: Mapped[list["ReviewDecision"]] = relationship(
        back_populates="reference", cascade="all, delete-orphan"
    )


class VerificationRun(Base):
    __tablename__ = "verification_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    status: Mapped[str] = mapped_column(String(32), default="PENDING")
    sources: Mapped[list] = mapped_column(JSON, default=list)
    total_references: Mapped[int] = mapped_column(Integer, default=0)
    processed_references: Mapped[int] = mapped_column(Integer, default=0)
    current_reference_id: Mapped[int | None] = mapped_column(Integer)
    current_stage: Mapped[str | None] = mapped_column(String(64))
    error_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    references: Mapped[list[Reference]] = relationship(
        secondary=run_references, back_populates="runs"
    )
    attempts: Mapped[list["SearchAttempt"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )
    matches: Mapped[list["MatchResult"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )


class SearchAttempt(Base):
    __tablename__ = "search_attempts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("verification_runs.id", ondelete="CASCADE"))
    reference_id: Mapped[int] = mapped_column(ForeignKey("references.id", ondelete="CASCADE"))
    source: Mapped[str] = mapped_column(String(32))
    strategy: Mapped[str] = mapped_column(String(64))
    query: Mapped[str] = mapped_column(Text)
    url: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(32))
    error_message: Mapped[str | None] = mapped_column(Text)
    retries: Mapped[int] = mapped_column(Integer, default=0)
    result_count: Mapped[int] = mapped_column(Integer, default=0)
    raw_excerpt: Mapped[str | None] = mapped_column(Text)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    run: Mapped[VerificationRun] = relationship(back_populates="attempts")
    reference: Mapped[Reference] = relationship(back_populates="attempts")
    candidates: Mapped[list["CandidateRecord"]] = relationship(
        back_populates="attempt", cascade="all, delete-orphan"
    )


class CandidateRecord(Base):
    __tablename__ = "candidate_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    attempt_id: Mapped[int] = mapped_column(ForeignKey("search_attempts.id", ondelete="CASCADE"))
    run_id: Mapped[int] = mapped_column(ForeignKey("verification_runs.id", ondelete="CASCADE"))
    reference_id: Mapped[int] = mapped_column(ForeignKey("references.id", ondelete="CASCADE"))
    source: Mapped[str] = mapped_column(String(32))
    record_id: Mapped[str | None] = mapped_column(String(128))
    title: Mapped[str | None] = mapped_column(Text)
    authors: Mapped[list] = mapped_column(JSON, default=list)
    year: Mapped[str | None] = mapped_column(String(16))
    journal: Mapped[str | None] = mapped_column(Text)
    volume: Mapped[str | None] = mapped_column(String(64))
    issue: Mapped[str | None] = mapped_column(String(64))
    pages: Mapped[str | None] = mapped_column(String(64))
    doi: Mapped[str | None] = mapped_column(String(255))
    citation_count: Mapped[int | None] = mapped_column(Integer)
    url: Mapped[str | None] = mapped_column(Text)
    raw_record: Mapped[str | None] = mapped_column(Text)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    attempt: Mapped[SearchAttempt] = relationship(back_populates="candidates")
    run: Mapped[VerificationRun] = relationship()
    reference: Mapped[Reference] = relationship(back_populates="candidates")


class MatchResult(Base):
    __tablename__ = "match_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("verification_runs.id", ondelete="CASCADE"))
    reference_id: Mapped[int] = mapped_column(ForeignKey("references.id", ondelete="CASCADE"))
    source: Mapped[str] = mapped_column(String(32))
    source_status: Mapped[str] = mapped_column(String(32))
    combined_status: Mapped[str | None] = mapped_column(String(128))
    selected_candidate_id: Mapped[int | None] = mapped_column(
        ForeignKey("candidate_records.id", ondelete="SET NULL")
    )
    title_similarity: Mapped[float] = mapped_column(Float, default=0.0)
    author_similarity: Mapped[float] = mapped_column(Float, default=0.0)
    journal_similarity: Mapped[float] = mapped_column(Float, default=0.0)
    year_match: Mapped[bool] = mapped_column(Boolean, default=False)
    doi_match: Mapped[bool] = mapped_column(Boolean, default=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    differences: Mapped[list] = mapped_column(JSON, default=list)
    evidence: Mapped[list] = mapped_column(JSON, default=list)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    run: Mapped[VerificationRun] = relationship(back_populates="matches")
    reference: Mapped[Reference] = relationship(back_populates="matches")


class ReviewDecision(Base):
    __tablename__ = "review_decisions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    reference_id: Mapped[int] = mapped_column(
        ForeignKey("references.id", ondelete="CASCADE"), nullable=False
    )
    source: Mapped[str | None] = mapped_column(String(32))
    candidate_id: Mapped[int | None] = mapped_column(
        ForeignKey("candidate_records.id", ondelete="SET NULL")
    )
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    note: Mapped[str | None] = mapped_column(Text)
    reviewer: Mapped[str | None] = mapped_column(String(128))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    reference: Mapped[Reference] = relationship(back_populates="reviews")


class SearchCache(Base):
    __tablename__ = "search_cache"

    cache_key: Mapped[str] = mapped_column(String(128), primary_key=True)
    source: Mapped[str] = mapped_column(String(32))
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


Index("ix_attempts_run_ref", SearchAttempt.run_id, SearchAttempt.reference_id)
Index("ix_candidates_run_ref", CandidateRecord.run_id, CandidateRecord.reference_id)
Index("ix_matches_run_ref", MatchResult.run_id, MatchResult.reference_id)
