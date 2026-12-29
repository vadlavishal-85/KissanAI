export type MarketStatus =
  | 'ok'
  | 'cached_fallback'
  | 'api_key_missing'
  | 'invalid_api_key'
  | 'rate_limited'
  | 'source_unavailable'
  | 'empty';

export interface MarketPriceRecord {
  state: string;
  district: string;
  market: string;
  commodity: string;
  variety: string;
  grade: string | null;
  arrival_date: string;
  min_price: number | null;
  max_price: number | null;
  modal_price: number | null;
  arrival_quantity: string | null;
  unit: string;
  source: string;
}

export interface PriceSummary {
  min_price: number | null;
  max_price: number | null;
  modal_price: number | null;
  unit: string;
  latest_arrival_date: string | null;
}

export interface MarketPricesData {
  status: MarketStatus;
  message: string;
  source_name: string;
  source_url: string;
  resource_id: string;
  is_cached: boolean;
  fetched_at: string | null;
  source_updated_date: string | null;
  records: MarketPriceRecord[];
  total_records: number;
  page: number;
  page_size: number;
  summary: PriceSummary;
  available_districts: string[];
  available_markets: string[];
  available_varieties: string[];
  disclaimer: string;
}

export interface MarketFiltersData {
  api_configured: boolean;
  states: string[];
  commodities: string[];
  default_state: string;
  default_commodity: string;
}

export interface MarketCompareItem {
  market: string;
  district: string;
  variety: string;
  min_price: number | null;
  max_price: number | null;
  modal_price: number | null;
  arrival_date: string;
  unit: string;
}

export interface MarketCompareData {
  status: MarketStatus;
  message: string;
  state: string;
  commodity: string;
  items: MarketCompareItem[];
  disclaimer: string;
}

export interface MarketHistoryPoint {
  arrival_date: string;
  min_price: number | null;
  max_price: number | null;
  modal_price: number | null;
  market: string;
}

export interface MarketHistoryData {
  status:
    | 'ok'
    | 'historical_unavailable'
    | 'api_key_missing'
    | 'invalid_api_key'
    | 'rate_limited'
    | 'source_unavailable';
  message: string;
  days_requested: number;
  points: MarketHistoryPoint[];
  source_name: string;
  disclaimer: string;
}
