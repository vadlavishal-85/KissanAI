import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { LanguageProvider } from '../context/LanguageContext';
import { WeatherPage } from '../pages/WeatherPage';

const mockForecast = (temp = 26) => ({
  current: {
    time: '2026-12-28T22:00',
    temperature_2m: temp,
    apparent_temperature: temp + 1,
    relative_humidity_2m: 62,
    precipitation: 0.4,
    weather_code: 1,
    wind_speed_10m: 11.5,
    wind_direction_10m: 180,
  },
  hourly: {
    time: ['2026-12-28T22:00', '2026-12-28T23:00', '2026-12-29T00:00'],
    temperature_2m: [temp, temp - 1, temp - 2],
    precipitation_probability: [15, 20, 10],
    precipitation: [0.2, 0.0, 0.0],
    weather_code: [1, 2, 0],
  },
  daily: {
    time: [
      '2026-12-28',
      '2026-12-29',
      '2026-12-30',
      '2026-12-31',
      '2027-01-01',
      '2027-01-02',
      '2027-01-03',
    ],
    weather_code: [1, 0, 2, 61, 1, 0, 3],
    temperature_2m_max: [30, 31, 29, 27, 29, 30, 28],
    temperature_2m_min: [18, 19, 18, 17, 18, 19, 18],
    precipitation_sum: [0.4, 0, 0, 4.2, 0, 0, 0],
    precipitation_probability_max: [20, 5, 10, 70, 10, 5, 15],
  },
});

describe('WeatherPage (Open-Meteo)', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('renders current weather, hourly forecast, 7-day forecast, precautions, and attribution', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify(mockForecast(26)), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    );

    render(
      <LanguageProvider>
        <WeatherPage />
      </LanguageProvider>,
    );

    expect(screen.getByText(/Loading live weather/i)).toBeInTheDocument();
    expect((await screen.findAllByText('26°C')).length).toBeGreaterThanOrEqual(2);
    expect(screen.getAllByText('27°C').length).toBeGreaterThanOrEqual(1); // feels like
    expect(screen.getByText('62%')).toBeInTheDocument(); // humidity
    expect(screen.getByText('11.5 km/h')).toBeInTheDocument(); // wind
    expect(screen.getByText(/Next 24 Hours Forecast/i)).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: '7-Day Forecast' })).toBeInTheDocument();
    expect(screen.getByText('2027-01-03')).toBeInTheDocument();
    expect(screen.getByText(/General Weather Precautions for Tomato Farming/i)).toBeInTheDocument();
    expect(screen.getAllByText(/Open-Meteo\.com/i).length).toBeGreaterThanOrEqual(1);
  });

  it('supports geocoding search, district switching, and refresh button', async () => {
    const user = userEvent.setup();
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes('geocoding-api.open-meteo.com')) {
        return new Response(
          JSON.stringify({
            results: [
              { id: 101, name: 'Guntur', admin1: 'Andhra Pradesh', country: 'India', latitude: 16.3, longitude: 80.4 },
            ],
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (url.includes('latitude=17.9689')) {
        return new Response(JSON.stringify(mockForecast(29)), { status: 200 });
      }
      if (url.includes('latitude=16.3')) {
        return new Response(JSON.stringify(mockForecast(31)), { status: 200 });
      }
      return new Response(JSON.stringify(mockForecast(24)), { status: 200 });
    });

    render(
      <LanguageProvider>
        <WeatherPage />
      </LanguageProvider>,
    );

    expect((await screen.findAllByText('24°C')).length).toBeGreaterThanOrEqual(2);

    // Quick select Telangana district: Warangal
    await user.click(screen.getByRole('button', { name: 'Warangal' }));
    expect((await screen.findAllByText('29°C')).length).toBeGreaterThanOrEqual(2);

    // Geocoding search
    await user.type(screen.getByLabelText('Search location'), 'Guntur');
    await user.click(screen.getByRole('button', { name: 'Search' }));
    const option = await screen.findByRole('button', { name: /Guntur, Andhra Pradesh/i });
    await user.click(option);
    expect((await screen.findAllByText('31°C')).length).toBeGreaterThanOrEqual(2);

    // Refresh
    const before = fetchMock.mock.calls.length;
    await user.click(screen.getByRole('button', { name: 'Refresh' }));
    await waitFor(() => expect(fetchMock.mock.calls.length).toBeGreaterThan(before));
  });

  it('shows honest error state and retry button when Open-Meteo fails', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('Offline'));

    render(
      <LanguageProvider>
        <WeatherPage />
      </LanguageProvider>,
    );

    expect(await screen.findByText('Weather Data Unavailable')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Retry' })).toBeInTheDocument();
  });

  it('switches Weather UI labels across English, Hindi, and Telugu', async () => {
    const { useLanguage } = await import('../context/LanguageContext');
    const user = userEvent.setup();
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify(mockForecast(25)), { status: 200 }),
    );

    function LangSwitchWrapper() {
      const { setLanguage } = useLanguage();
      return (
        <>
          <button type="button" onClick={() => setLanguage('hi')}>HI</button>
          <button type="button" onClick={() => setLanguage('te')}>TE</button>
          <WeatherPage />
        </>
      );
    }

    render(
      <LanguageProvider>
        <LangSwitchWrapper />
      </LanguageProvider>,
    );

    expect(await screen.findByRole('heading', { name: 'Weather & Farming Forecast' })).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'HI' }));
    expect(await screen.findByRole('heading', { name: 'मौसम और कृषि पूर्वानुमान' })).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'TE' }));
    expect(await screen.findByRole('heading', { name: 'వాతావరణం & వ్యవసాయ సూచనలు' })).toBeInTheDocument();
  });
});
