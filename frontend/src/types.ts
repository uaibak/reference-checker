export interface Candidate {
  id: number
  source: string
  record_id?: string | null
  title?: string | null
  authors: string[]
  year?: string | null
  journal?: string | null
  volume?: string | null
  issue?: string | null
  pages?: string | null
  doi?: string | null
  citation_count?: number | null
  url?: string | null
  raw_record?: string | null
  retrieved_at: string
}

export interface Attempt {
  id: number
  source: string
  strategy: string
  query: string
  url?: string | null
  status: string
  error_message?: string | null
  retries: number
  result_count: number
  raw_excerpt?: string | null
  retrieved_at: string
  candidates: Candidate[]
}

export interface EvidenceItem {
  field: string
  submitted: string | null
  retrieved: string | null
}

export interface Match {
  id: number
  source: string
  source_status: string
  combined_status?: string | null
  selected_candidate_id?: number | null
  title_similarity: number
  author_similarity: number
  journal_similarity: number
  year_match: boolean
  doi_match: boolean
  confidence: number
  differences: string[]
  evidence: EvidenceItem[]
  evaluated_at: string
}

export interface Reference {
  id: number
  reference_number?: string | null
  original_citation: string
  source_file?: string | null
  batch_id?: string | null
  authors: string[]
  first_author?: string | null
  year?: string | null
  title?: string | null
  journal?: string | null
  volume?: string | null
  issue?: string | null
  pages?: string | null
  doi?: string | null
  publication_type?: string | null
  parsing_confidence: number
  needs_review: boolean
  parse_notes: string[]
  review_notes?: string | null
  manual_combined_status?: string | null
  created_at: string
  wsc_status: string
  scholar_status: string
  wsc_match?: string | null
  scholar_match?: string | null
  combined_status: string
  similarity: number
  review_status?: string | null
  source_results: Record<string, SourceResult>
}

export interface Review {
  id: number
  source?: string | null
  candidate_id?: number | null
  decision: string
  note?: string | null
  reviewer?: string | null
  created_at: string
}

export interface ReferenceDetail extends Reference {
  attempts: Attempt[]
  candidates: Candidate[]
  matches: Match[]
  reviews: Review[]
}

export interface Run {
  id: number
  status: string
  sources: string[]
  total_references: number
  processed_references: number
  current_reference_id?: number | null
  current_stage?: string | null
  error_count: number
  created_at: string
  started_at?: string | null
  finished_at?: string | null
}

export interface DashboardStats {
  total_references: number
  processed_references: number
  verified_in_both: number
  verified_in_wsc: number
  verified_in_scholar: number
  not_located: number
  manual_review: number
  search_errors: number
  latest_run: Run | null
}

export interface DuplicateInfo {
  index: number
  reference_number?: string | null
  original_citation: string
  matched_id?: number | null
  matched_reference_number?: string | null
  reason: string
}

export interface ImportResult {
  batch_id: string
  count: number
  references: Reference[]
  skipped_duplicates: DuplicateInfo[]
}

export interface SourceInfo {
  key: string
  label: string
  description: string
  adapter_type: string
  capabilities: string[]
  requires_key: boolean
  configured: boolean
  default_selected: boolean
}

export interface SourceResult {
  status: string
  match?: string | null
  similarity: number
  confidence: number
  differences: string[]
}

export interface ConfigStatus {
  app_env: string
  source_mode: string
  wsc_adapter: string
  scholar_adapter: string
  scholar_provider: string
  scholar_key_configured: boolean
}

export interface PreviewReference {
  reference_number?: string | null
  original_citation: string
  title?: string | null
  first_author?: string | null
  year?: string | null
  journal?: string | null
  doi?: string | null
  needs_review: boolean
  parse_notes: string[]
}

export interface PreviewResult {
  count: number
  references: PreviewReference[]
  duplicates: DuplicateInfo[]
}
