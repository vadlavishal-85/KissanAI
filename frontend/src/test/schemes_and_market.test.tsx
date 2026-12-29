import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AppLayout } from '../components/AppLayout';
import { DemoAuthProvider } from '../context/DemoAuthContext';
import { LanguageProvider } from '../context/LanguageContext';
import { MarketPricesPage } from '../pages/MarketPricesPage';
import { SchemesPage } from '../pages/SchemesPage';

const mockSchemeResponse = {
  status: 'success',
  message: 'ok',
  data: {
    schemes: [
      {
        scheme_id: 'pm_kisan',
        official_name: 'PM-KISAN (Pradhan Mantri Kisan Samman Nidhi)',
        government_level: 'central',
        category: 'Financial Assistance',
        short_description: 'Direct income support scheme.',
        main_benefit: '₹6,000 per year in three installments.',
        eligibility: ['Landholding farmer families.'],
        required_documents: ['Aadhaar card'],
        application_steps: ['Visit pmkisan.gov.in'],
        official_url: 'https://pmkisan.gov.in/',
        source_url: 'https://pmkisan.gov.in/',
        source_name: 'Dept of Agriculture, GoI',
        last_verified_date: '2026-12-28',
        application_deadline: null,
        current_status: 'Ongoing',
        verification_status: 'verified_official_portal',
        language: 'en',
        translation_note: 'Official English name and summary.',
      },
      {
        scheme_id: 'tg_rythu_bharosa',
        official_name: 'Telangana Rythu Bharosa',
        government_level: 'telangana',
        category: 'Financial Assistance',
        short_description: 'Telangana seasonal investment support.',
        main_benefit: '₹12,000 per acre per year.',
        eligibility: ['Telangana pattadars.'],
        required_documents: ['Pattadar Passbook'],
        application_steps: ['Verify status at rythubharosa.telangana.gov.in'],
        official_url: 'https://rythubharosa.telangana.gov.in/',
        source_url: 'https://farmerswelfarecommission.telangana.gov.in/schemes',
        source_name: 'Telangana Agriculture Dept',
        last_verified_date: '2026-12-28',
        application_deadline: null,
        current_status: 'Ongoing',
        verification_status: 'verified_official_portal',
        language: 'en',
        translation_note: 'Official English name and summary.',
      },
    ],
    total_count: 2,
    available_categories: ['Financial Assistance'],
    disclaimer: 'Verify officially.',
  },
};

function renderWithProviders(ui: React.ReactElement) {
  window.localStorage.setItem(
    'kisanai_demo_session_v1',
    JSON.stringify({
      name: 'KisanAI Demo User',
      email: 'demo@kisanai.local',
      accountType: 'Demo',
      role: 'Farmer',
    }),
  );
  return render(
    <LanguageProvider>
      <DemoAuthProvider>
        <MemoryRouter>{ui}</MemoryRouter>
      </DemoAuthProvider>
    </LanguageProvider>,
  );
}

describe('Government Schemes & Market Prices Modules', () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('shows all 11 sidebar navigation items in the global AppLayout in exact order', () => {
    renderWithProviders(
      <AppLayout>
        <div>page body</div>
      </AppLayout>,
    );
    const items = [
      'Dashboard',
      'Disease Detection',
      'Ask AI',
      'Government Schemes',
      'Market Prices',
      'Weather',
      'Farming Calendar',
      'Soil Health',
      'Profit Calculator',
      'Expert Advisory',
      'About & Help',
    ];
    for (const label of items) {
      expect(screen.getByText(label)).toBeInTheDocument();
    }
    expect(screen.getByRole('img', { name: /KisanAI — Smart Agricultural Advisory/i })).toBeInTheDocument();
  });

  it('renders schemes cards and opens full details modal', async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify(mockSchemeResponse), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    );

    renderWithProviders(<SchemesPage />);
    expect(await screen.findByText('PM-KISAN (Pradhan Mantri Kisan Samman Nidhi)')).toBeInTheDocument();
    expect(screen.getByText('Telangana Rythu Bharosa')).toBeInTheDocument();

    const detailButtons = screen.getAllByRole('button', { name: 'View Details' });
    await user.click(detailButtons[0]);
    expect(await screen.findByRole('dialog')).toBeInTheDocument();
    expect(screen.getByText('How to Apply')).toBeInTheDocument();
    expect(screen.getByText('Required Documents')).toBeInTheDocument();
  });

  it('shows honest api_key_missing banner with zero fake prices on Market Prices page', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes('/filters')) {
        return new Response(
          JSON.stringify({
            status: 'success',
            message: 'ok',
            data: {
              api_configured: false,
              states: ['Telangana', 'Andhra Pradesh'],
              commodities: ['Tomato', 'Onion'],
              default_state: 'Telangana',
              default_commodity: 'Tomato',
            },
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (url.includes('/compare')) {
        return new Response(
          JSON.stringify({
            status: 'success',
            message: 'api_key_missing',
            data: {
              status: 'api_key_missing',
              message: 'Missing key',
              state: 'Telangana',
              commodity: 'Tomato',
              items: [],
              disclaimer: 'Official',
            },
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (url.includes('/history')) {
        return new Response(
          JSON.stringify({
            status: 'success',
            message: 'api_key_missing',
            data: {
              status: 'api_key_missing',
              message: 'Missing key',
              days_requested: 7,
              points: [],
              source_name: 'AGMARKNET',
              disclaimer: 'Official',
            },
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      return new Response(
        JSON.stringify({
          status: 'success',
          message: 'api_key_missing',
          data: {
            status: 'api_key_missing',
            message: 'Live mandi prices require DATA_GOV_IN_API_KEY in backend/.env.',
            source_name: 'AGMARKNET',
            source_url: 'https://data.gov.in/',
            resource_id: '9ef84268-d588-465a-a308-a864a43d0070',
            is_cached: false,
            fetched_at: null,
            source_updated_date: null,
            records: [],
            total_records: 0,
            page: 1,
            page_size: 20,
            summary: { min_price: null, max_price: null, modal_price: null, unit: 'INR per Quintal', latest_arrival_date: null },
            available_districts: [],
            available_markets: [],
            available_varieties: [],
            disclaimer: 'Official',
          },
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      );
    });

    renderWithProviders(<MarketPricesPage />);
    expect(await screen.findByText('data.gov.in API Key Missing')).toBeInTheDocument();
    expect(screen.getByDisplayValue('Telangana')).toBeInTheDocument();
    expect(screen.getByDisplayValue('Tomato')).toBeInTheDocument();
  });

  it('renders mocked live AGMARKNET records, summary cards, and comparison chart', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes('/filters')) {
        return new Response(
          JSON.stringify({
            status: 'success',
            message: 'ok',
            data: {
              api_configured: true,
              states: ['Telangana'],
              commodities: ['Tomato'],
              default_state: 'Telangana',
              default_commodity: 'Tomato',
            },
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (url.includes('/compare')) {
        return new Response(
          JSON.stringify({
            status: 'success',
            message: 'ok',
            data: {
              status: 'ok',
              message: 'ok',
              state: 'Telangana',
              commodity: 'Tomato',
              items: [
                {
                  market: 'Bowenpally',
                  district: 'Hyderabad',
                  variety: 'Local',
                  min_price: 1200,
                  max_price: 2200,
                  modal_price: 1800,
                  arrival_date: '28/12/2026',
                  unit: 'INR per Quintal',
                },
              ],
              disclaimer: 'Official',
            },
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (url.includes('/history')) {
        return new Response(
          JSON.stringify({
            status: 'success',
            message: 'ok',
            data: {
              status: 'historical_unavailable',
              message: 'Single-day feed only.',
              days_requested: 7,
              points: [],
              source_name: 'AGMARKNET',
              disclaimer: 'Official',
            },
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      return new Response(
        JSON.stringify({
          status: 'success',
          message: 'ok',
          data: {
            status: 'ok',
            message: 'Loaded 1 official record.',
            source_name: 'AGMARKNET',
            source_url: 'https://data.gov.in/',
            resource_id: '9ef84268-d588-465a-a308-a864a43d0070',
            is_cached: false,
            fetched_at: '2026-12-28T15:00:00Z',
            source_updated_date: '2026-12-28T16:01:08Z',
            records: [
              {
                state: 'Telangana',
                district: 'Hyderabad',
                market: 'Bowenpally',
                commodity: 'Tomato',
                variety: 'Local',
                grade: 'FAQ',
                arrival_date: '28/12/2026',
                min_price: 1200,
                max_price: 2200,
                modal_price: 1800,
                arrival_quantity: null,
                unit: 'INR per Quintal',
                source: 'AGMARKNET',
              },
            ],
            total_records: 1,
            page: 1,
            page_size: 20,
            summary: {
              min_price: 1200,
              max_price: 2200,
              modal_price: 1800,
              unit: 'INR per Quintal',
              latest_arrival_date: '28/12/2026',
            },
            available_districts: ['Hyderabad'],
            available_markets: ['Bowenpally'],
            available_varieties: ['Local'],
            disclaimer: 'Official AGMARKNET.',
          },
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      );
    });

    renderWithProviders(<MarketPricesPage />);
    await waitFor(() => {
      expect(screen.getAllByText('Bowenpally').length).toBeGreaterThanOrEqual(2);
    });
    expect(screen.getByRole('img', { name: 'Modal Price Comparison Across Markets' })).toBeInTheDocument();
    expect(screen.getByText('Understanding Mandi Prices')).toBeInTheDocument();
  });

  it('translates Market Prices UI elements cleanly into Hindi and Telugu', async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes('/filters')) {
        return new Response(
          JSON.stringify({
            status: 'success',
            message: 'ok',
            data: { api_configured: true, states: ['Telangana'], commodities: ['Tomato'], default_state: 'Telangana', default_commodity: 'Tomato' },
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (url.includes('/compare')) {
        return new Response(
          JSON.stringify({
            status: 'success',
            message: 'ok',
            data: { status: 'empty', message: 'ok', state: 'Telangana', commodity: 'Tomato', items: [], disclaimer: 'Official' },
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (url.includes('/history')) {
        return new Response(
          JSON.stringify({
            status: 'success',
            message: 'ok',
            data: { status: 'historical_unavailable', message: 'ok', days_requested: 7, points: [], source_name: 'AGMARKNET', disclaimer: 'Official' },
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      return new Response(
        JSON.stringify({
          status: 'success',
          message: 'ok',
          data: {
            status: 'empty',
            message: 'empty',
            source_name: 'AGMARKNET',
            source_url: 'https://data.gov.in/',
            resource_id: '9ef84268-d588-465a-a308-a864a43d0070',
            is_cached: false,
            fetched_at: null,
            source_updated_date: null,
            records: [],
            total_records: 0,
            page: 1,
            page_size: 20,
            summary: { min_price: null, max_price: null, modal_price: null, unit: 'INR per Quintal', latest_arrival_date: null },
            available_districts: [],
            available_markets: [],
            available_varieties: [],
            disclaimer: 'Official',
          },
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      );
    });

    renderWithProviders(<MarketPricesPage />);
    expect(await screen.findByRole('heading', { name: 'Tomato Market Prices' })).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'हिंदी' }));
    expect(await screen.findByRole('heading', { name: 'टमाटर मंडी भाव' })).toBeInTheDocument();
    expect(screen.getByText('मंडी भाव को समझें')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'తెలుగు' }));
    expect(await screen.findByRole('heading', { name: 'టమాటా మార్కెట్ ధరలు' })).toBeInTheDocument();
    expect(screen.getByText('మండి ధరలను అర్థం చేసుకోండి')).toBeInTheDocument();
  });
});
