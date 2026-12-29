/**
 * Strict TypeScript mirrors of KisanAI FastAPI Pydantic schemas.
 * Do NOT add client-side disease-class overrides to image-upload requests.
 */

export type LanguageCode = 'en' | 'hi' | 'te';
export type RequestedLanguage = 'auto' | LanguageCode;

export const SUPPORTED_CLASS_INDICES = new Set<number>([0, 1, 4, 5, 7, 8]);
export const UNSUPPORTED_CLASS_INDICES = new Set<number>([2, 3, 6, 9]);

export interface APIResponse<T> {
  status: string;
  message: string;
  data: T | null;
}

export interface ErrorResponse {
  status: 'error';
  error: string;
  detail: string | null;
  status_code: number;
}

export interface PredictionClassScore {
  class_index: number;
  class_name: string;
  disease_name: string;
  confidence: number;
}

export interface ModelMetadata {
  architecture: string;
  experiment: string;
  input_size: number;
  num_classes: number;
  device: string;
  best_epoch: number | null;
}

export type PredictionStatus = 'accepted' | 'uncertain' | 'abstained';

export interface PredictionUncertainty {
  status: PredictionStatus;
  is_reliable_for_advisory: boolean;
  top1_score: number;
  top2_score: number;
  margin: number;
  entropy: number;
  normalized_entropy: number;
  num_classes: number;
  is_calibrated: boolean;
  thresholds_validated: boolean;
  calibration_status: string;
  prediction_consistency: string;
  reasons: string[];
  message: string;
}

export interface PredictionData {
  prediction: PredictionClassScore;
  top_predictions: PredictionClassScore[];
  model: ModelMetadata;
  uncertainty: PredictionUncertainty | null;
  disclaimer: string;
}

export type EvidenceStatus = 'sufficient' | 'insufficient' | 'empty_index';
export type QueryIntentStatus = 'in_domain' | 'out_of_domain' | 'ambiguous' | 'not_evaluated';
export type RelevanceStatus = 'relevant' | 'low_relevance' | 'not_evaluated';

export interface RetrievedEvidence {
  chunk_id: string;
  text: string;
  source_id: string;
  source_title: string | null;
  publisher: string | null;
  source_url: string | null;
  publication_date: string | null;
  retrieval_date: string | null;
  section_or_page: string;
  class_indices: number[];
  class_names: string[];
  distance: number;
  similarity_score: number;
  evidence_status: EvidenceStatus;
}

export interface RetrievalData {
  query: string;
  class_index: number | null;
  class_name: string | null;
  results: RetrievedEvidence[];
  result_count: number;
  evidence_status: EvidenceStatus;
  message: string;
  embedding_model: string;
  collection_name: string;
  distance_metric: string;
  min_similarity: number;
  query_intent_status: QueryIntentStatus;
  query_intent_score: number | null;
  relevance_status: RelevanceStatus;
  disclaimer: string;
}

export type AnalysisStatus =
  | 'evidence_retrieved'
  | 'insufficient_evidence'
  | 'unsupported_class'
  | 'uncertain_prediction'
  | 'abstained_prediction'
  | 'out_of_domain_query'
  | 'ambiguous_query'
  | 'empty_index';

export interface AnalyzeData {
  prediction: PredictionData;
  supported_class: boolean;
  query_used: string;
  query_source: 'user' | 'default_template';
  retrieval: RetrievalData;
  evidence_status: EvidenceStatus;
  analysis_status: AnalysisStatus;
  message: string;
  disclaimer: string;
}

export interface AdvisoryCitation {
  chunk_id: string;
  source_id: string;
  source_title: string | null;
  section_or_page: string;
  source_url: string | null;
}

export interface LLMGeneratedAdvisory {
  status: 'grounded' | 'insufficient_evidence' | 'out_of_domain_refusal';
  language: LanguageCode;
  prediction_explanation: string | null;
  uncertainty_notice: string;
  advisory_summary: string;
  observed_symptoms: string[];
  evidence_based_recommendations: string[];
  precautions: string[];
  unsupported_topics: string[];
  cited_chunk_ids: string[];
}

export interface SafetyValidationSummary {
  entry_guard_passed: boolean;
  entry_guard_reason: string;
  llm_called: boolean;
  provider_used: string | null;
  output_safety_passed: boolean | null;
  output_safety_indicators: string[];
  citations_verified: boolean;
  dropped_invalid_citations: string[];
}

export type AdvisoryOverallStatus =
  | 'advisory_generated'
  | 'abstained_entry_guard'
  | 'abstained_llm_insufficient'
  | 'blocked_unsafe_output'
  | 'provider_unavailable'
  | 'llm_disabled';

export type EvidenceAdvisoryMode =
  | 'evidence_fallback'
  | 'healthy_visual_only'
  | 'unsupported_disease'
  | 'insufficient_evidence'
  | 'gemini_supplement';

export interface DeterministicEvidenceAdvisory {
  mode: EvidenceAdvisoryMode;
  disease_class_index: number | null;
  disease_name: string | null;
  identification_summary: string;
  symptoms_note: string;
  symptoms: string[];
  causes: string[];
  spread_and_survival: string[];
  favourable_conditions: string[];
  precautions: string[];
  safe_management: string[];
  missing_sections: string[];
  source_notes: string[];
  verified_citations: AdvisoryCitation[];
  evidence_language: LanguageCode;
}

export interface AdvisoryResponseData {
  status: AdvisoryOverallStatus;
  language: LanguageCode;
  disease_prediction: PredictionData | null;
  retrieval: RetrievalData;
  advisory: LLMGeneratedAdvisory | null;
  evidence_advisory?: DeterministicEvidenceAdvisory | null;
  citations: AdvisoryCitation[];
  safety_validation: SafetyValidationSummary;
  safety_notice: string;
  translation_status?: string | null;
  translation_provider?: string | null;
  translation_note?: string | null;
}

export interface AdviseRequest {
  query: string;
  class_index?: number | null;
  top_k?: number;
  language?: RequestedLanguage;
}
