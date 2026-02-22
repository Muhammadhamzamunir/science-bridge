export interface MarketSize {
  current_usd: string;
  cagr_percent: string;
  five_year_usd_out: string;
  citation: string;
}

export interface Epidemiology {
  global: string;
  us: string;
  citation: string;
}

export interface UnmetNeedAndMarketOverview {
  market_size: {
    global: MarketSize;
    us: MarketSize;
  };
  epidemiology: {
    prevalence: Epidemiology;
    incidence: Epidemiology;
  };
}

export interface MechanismOfAction {
  description: string;
  citation: string;
}

export interface TechnologicalDifferentiation {
  mechanism_of_action: MechanismOfAction;
  indication: string;
  therapeutic_area: string;
  modality: string;
  route_of_administration: string;
}

export interface CurrentTreatmentParadigm {
  if_indication_listed: {
    first_line: string[];
    second_line: string[];
    third_line: string[];
    citation: string;
  };
  if_indication_not_listed: {
    recommended_indications_based_on_moa: string[];
    gold_standard_treatments_for_recommended_indications: string[];
    citation: string;
  };
}

export interface CompetitiveAsset {
  product?: string;
  company?: string;
  modality?: string;
  moa?: string;
  stage?: string;
  key_ref_or_nct?: string;
  citation?: string;
  year_of_approval?: string;
  sales_or_share_ref?: string;
  phase?: string;
  pivotal_endpoint?: string;
  pdufa_or_milestone?: string;
  program?: string;
  company_or_institution?: string;
  reference_id?: string;
  title_or_handle?: string;
  note?: string;
}

export interface CompetitiveLandscape {
  clinical_stage_assets_global: CompetitiveAsset[];
  on_market_drugs: CompetitiveAsset[];
  drugs_in_clinical_trials: CompetitiveAsset[];
  preclinical_stage_assets_global: CompetitiveAsset[];
  internal_ip_db_similar: CompetitiveAsset[];
}

export interface PatentPortfolioAndStrength {
  composition_of_matter: {
    patents: string[];
    expiry: string;
    jurisdictions: string[];
    citation: string;
  };
  method_of_use: {
    patents: string[];
    expiry: string;
    citation: string;
  };
  formulation_or_process: {
    patents: string[];
    expiry: string;
    citation: string;
  };
  overall_strength_commentary: string;
}

export interface IntellectualProperty {
  patent_portfolio_and_strength: PatentPortfolioAndStrength;
  cas_novelty_and_ip_risk_notes: {
    commentary: string;
    citation: string;
  };
}

export interface ResearchPlanAndMilestone {
  milestone: string;
  timeline_quarter_year: string;
  success_criteria: string;
  citation: string;
}

export interface MarketScopeItem {
  name: string;
  market_size_usd: string;
  cagr_percent: string;
  five_year_usd_out: string;
  citation: string;
}

export interface MarketScope {
  origin_country: MarketScopeItem;
  global: MarketScopeItem;
  us: MarketScopeItem;
}

export interface Partnership {
  company: string;
  rationale: string;
  precedent_deals_refs: string[];
  citation: string;
}

export interface ExitStrategy {
  options: string[];
  potential_acquirers: string[];
  valuation_range: {
    low: string;
    high: string;
    citation: string;
  };
}

export interface PartnershipRecommendationsAndExitStrategy {
  partnerships: Partnership[];
  exit_strategy: ExitStrategy;
}

export interface CommercializationStrategy {
  go_to_market: string;
  access_and_pricing: {
    benchmark_products: string[];
    expected_price_range: string;
    citation: string;
  };
  medical_affairs_and_kol: string;
  launch_phasing: string;
}

export interface PillarScore {
  score: number;
  rationale: string;
  citation: string;
}

export interface Scores {
  pillars: {
    clinical_evidence: PillarScore;
    regulatory_clarity: PillarScore;
    ip_strength: PillarScore;
    market_attractiveness: PillarScore;
    manufacturing_cmc_readiness: PillarScore;
    competitive_moat: PillarScore;
    team_inventor_quality: PillarScore;
    source_quality: PillarScore;
  };
  methodology: {
    weights: {
      clinical_evidence: number;
      regulatory_clarity: number;
      ip_strength: number;
      market_attractiveness: number;
      manufacturing_cmc_readiness: number;
      competitive_moat: number;
      team_inventor_quality: number;
      source_quality: number;
    };
    scoring_notes: string;
    limitations: string;
  };
}

export interface CitationsSummary {
  total_citations: number;
  peer_reviewed_papers: number;
  regulatory_documents: number;
  clinical_trial_refs: number;
  primary_sources: string[];
}

export interface BibliographyItem {
  category: string;
  citation: string;
}

export interface DiligenceReportResponse {
  meta: {
    analysis_date: string;
    stage_breadth_mode: string;
    analysis_type: string;
  };
  executive_summary: {
    summary_bullets: string[];
    key_takeaway: string;
    citation: string;
  };
  unmet_need_and_market_overview: UnmetNeedAndMarketOverview;
  technological_differentiation: TechnologicalDifferentiation;
  current_treatment_paradigm: CurrentTreatmentParadigm;
  competitive_landscape: CompetitiveLandscape;
  intellectual_property: IntellectualProperty;
  research_plan_and_milestones: ResearchPlanAndMilestone[];
  market_scope: MarketScope;
  partnership_recommendations_and_exit_strategy: PartnershipRecommendationsAndExitStrategy;
  commercialization_strategy: CommercializationStrategy;
  scores: Scores;
  citations_summary: CitationsSummary;
  data_gaps: string[];
  bibliography: BibliographyItem[];
}
