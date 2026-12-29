import type { LanguageCode } from './api';

export type SchemeLevel = 'central' | 'telangana';

export interface SchemeView {
  scheme_id: string;
  official_name: string;
  government_level: SchemeLevel;
  category: string;
  short_description: string;
  main_benefit: string;
  eligibility: string[];
  required_documents: string[];
  application_steps: string[];
  official_url: string;
  source_url: string;
  source_name: string;
  last_verified_date: string;
  application_deadline: string | null;
  current_status: string;
  verification_status: string;
  language: LanguageCode;
  translation_note: string;
}

export interface SchemesListData {
  schemes: SchemeView[];
  total_count: number;
  available_categories: string[];
  disclaimer: string;
}
