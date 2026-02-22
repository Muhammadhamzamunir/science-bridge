export interface DiligenceReportHeader {
  title?: string;
  institution?: string;
  dateGenerated?: string;
}

export interface DiligenceFullTextEntry {
  report?: DiligenceReportHeader;
  executiveSummary?: string;
  unmetNeed?: string;
  moaAndScience?: string;
  indications?: string;
  market?: string;
  competitiveLandscape?: string;
  ipStatus?: string;
  evidenceAndStage?: string;
  commercialization?: string;
  cas?: string;
  risks?: string;
  conclusion?: string;
  sources?: string;
  // Allow future fields without breaking types
  [key: string]: unknown;
}

export interface TokenCountDetails {
  cached_tokens?: number | string;
  [key: string]: unknown;
}

export interface UsageDetails {
  input_tokens?: number | string | { $numberInt?: string } | TokenCountDetails;
  input_tokens_details?: TokenCountDetails;
  output_tokens?: number | string | { $numberInt?: string } | TokenCountDetails;
  output_tokens_details?: TokenCountDetails;
  total_tokens?: number | string | { $numberInt?: string } | TokenCountDetails;
  [key: string]: unknown;
}

export interface DiligenceAgentResult {
  status: string; // typically 'AGENT_DONE'
  message: string; // e.g., 'Report complete'
  full_text: DiligenceFullTextEntry[];
  usage?: UsageDetails;
  // Allow additional metadata in future
  [key: string]: unknown;
}
