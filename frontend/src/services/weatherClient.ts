export interface TelanganaLocation {
  id: string;
  name: string;
  hi: string;
  te: string;
  lat: number;
  lon: number;
}

export const TELANGANA_LOCATIONS: TelanganaLocation[] = [
  { id: 'hyderabad', name: 'Hyderabad', hi: 'हैदराबाद', te: 'హైదరాబాద్', lat: 17.385, lon: 78.4867 },
  { id: 'warangal', name: 'Warangal', hi: 'वारंगल', te: 'వరంగల్', lat: 17.9689, lon: 79.5941 },
  { id: 'khammam', name: 'Khammam', hi: 'खम्मम', te: 'ఖమ్మం', lat: 17.2473, lon: 80.1514 },
  { id: 'nizamabad', name: 'Nizamabad', hi: 'निज़ामाबाद', te: 'నిజామాబాద్', lat: 18.6725, lon: 78.0941 },
  { id: 'karimnagar', name: 'Karimnagar', hi: 'करीमनगर', te: 'కరీంనగర్', lat: 18.4386, lon: 79.1288 },
  { id: 'nalgonda', name: 'Nalgonda', hi: 'नलगोंडा', te: 'నల్లగొండ', lat: 17.0575, lon: 79.2684 },
  { id: 'siddipet', name: 'Siddipet', hi: 'सिद्दिपेट', te: 'సిద్దిపేట', lat: 18.1018, lon: 78.852 },
  { id: 'adilabad', name: 'Adilabad', hi: 'आदिलाबाद', te: 'ఆదిలాబాద్', lat: 19.6641, lon: 78.532 },
];

export interface LiveWeatherData {
  currentTemp: number;
  humidity: number | null;
  weatherCode: number;
  maxTemp: number | null;
  minTemp: number | null;
  rainProbability: number | null;
  fetchedAt: string;
}

export interface GeocodedLocation {
  id: string;
  name: string;
  admin1?: string;
  country?: string;
  lat: number;
  lon: number;
}

export interface HourlyForecastItem {
  time: string;
  temp: number;
  rainProbability: number | null;
  precipitation: number | null;
  weatherCode: number;
}

export interface DailyForecastItem {
  date: string;
  weatherCode: number;
  maxTemp: number;
  minTemp: number;
  rainSum: number | null;
  rainProbability: number | null;
}

export interface FullWeatherData {
  currentTemp: number;
  feelsLike: number | null;
  humidity: number | null;
  windSpeed: number | null;
  windDirection: number | null;
  precipitation: number | null;
  rainProbability: number | null;
  weatherCode: number;
  todayMax: number | null;
  todayMin: number | null;
  updatedAt: string;
  hourly: HourlyForecastItem[];
  daily: DailyForecastItem[];
}

export async function fetchOpenMeteoWeather(
  location: TelanganaLocation,
): Promise<LiveWeatherData> {
  const url =
    `https://api.open-meteo.com/v1/forecast?latitude=${location.lat}&longitude=${location.lon}` +
    `&current=temperature_2m,relative_humidity_2m,weather_code` +
    `&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max` +
    `&timezone=Asia%2FKolkata&forecast_days=1`;

  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), 12000);
  try {
    const res = await fetch(url, { signal: controller.signal });
    if (!res.ok) {
      throw new Error(`Open-Meteo HTTP ${res.status}`);
    }
    const data = await res.json();
    const cur = data?.current;
    const daily = data?.daily;
    if (typeof cur?.temperature_2m !== 'number') {
      throw new Error('Missing current temperature from Open-Meteo.');
    }
    return {
      currentTemp: Math.round(cur.temperature_2m),
      humidity: typeof cur.relative_humidity_2m === 'number' ? Math.round(cur.relative_humidity_2m) : null,
      weatherCode: typeof cur.weather_code === 'number' ? cur.weather_code : 0,
      maxTemp: Array.isArray(daily?.temperature_2m_max) && typeof daily.temperature_2m_max[0] === 'number'
        ? Math.round(daily.temperature_2m_max[0])
        : null,
      minTemp: Array.isArray(daily?.temperature_2m_min) && typeof daily.temperature_2m_min[0] === 'number'
        ? Math.round(daily.temperature_2m_min[0])
        : null,
      rainProbability:
        Array.isArray(daily?.precipitation_probability_max) &&
        typeof daily.precipitation_probability_max[0] === 'number'
          ? Math.round(daily.precipitation_probability_max[0])
          : null,
      fetchedAt: String(cur.time || new Date().toISOString()),
    };
  } finally {
    window.clearTimeout(timer);
  }
}

export async function searchLocations(query: string): Promise<GeocodedLocation[]> {
  const cleaned = query.trim();
  if (cleaned.length < 2) return [];
  const url =
    `https://geocoding-api.open-meteo.com/v1/search?name=${encodeURIComponent(cleaned)}` +
    `&count=6&language=en&format=json`;

  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), 12000);
  try {
    const res = await fetch(url, { signal: controller.signal });
    if (!res.ok) {
      throw new Error(`Geocoding HTTP ${res.status}`);
    }
    const data = await res.json();
    const results = Array.isArray(data?.results) ? data.results : [];
    return results.map((item: Record<string, unknown>) => ({
      id: String(item.id ?? `${item.latitude},${item.longitude}`),
      name: String(item.name ?? cleaned),
      admin1: item.admin1 ? String(item.admin1) : undefined,
      country: item.country ? String(item.country) : undefined,
      lat: Number(item.latitude),
      lon: Number(item.longitude),
    }));
  } finally {
    window.clearTimeout(timer);
  }
}

export async function fetchFullOpenMeteoWeather(
  lat: number,
  lon: number,
): Promise<FullWeatherData> {
  const url =
    `https://api.open-meteo.com/v1/forecast?latitude=${encodeURIComponent(String(lat))}&longitude=${encodeURIComponent(String(lon))}` +
    `&current=temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,rain,weather_code,wind_speed_10m,wind_direction_10m` +
    `&hourly=temperature_2m,precipitation_probability,precipitation,weather_code` +
    `&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max` +
    `&timezone=Asia%2FKolkata&forecast_days=7`;

  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), 15000);
  try {
    const res = await fetch(url, { signal: controller.signal });
    if (!res.ok) {
      throw new Error(`Open-Meteo HTTP ${res.status}`);
    }
    const data = await res.json();
    const cur = data?.current;
    const hourlyRaw = data?.hourly;
    const dailyRaw = data?.daily;
    if (typeof cur?.temperature_2m !== 'number') {
      throw new Error('Missing current temperature from Open-Meteo.');
    }

    const curTimeStr = String(cur.time ?? '');
    const hourPrefix = curTimeStr.slice(0, 13);
    const hourlyTimes: string[] = Array.isArray(hourlyRaw?.time) ? hourlyRaw.time : [];
    let startIdx = hourlyTimes.findIndex((t) => t.startsWith(hourPrefix));
    if (startIdx < 0) startIdx = 0;

    const hourly: HourlyForecastItem[] = hourlyTimes
      .slice(startIdx, startIdx + 24)
      .map((timeStr, offset) => {
        const idx = startIdx + offset;
        return {
          time: timeStr,
          temp: Math.round(Number(hourlyRaw?.temperature_2m?.[idx] ?? cur.temperature_2m)),
          rainProbability:
            typeof hourlyRaw?.precipitation_probability?.[idx] === 'number'
              ? Math.round(hourlyRaw.precipitation_probability[idx])
              : null,
          precipitation:
            typeof hourlyRaw?.precipitation?.[idx] === 'number'
              ? Number(hourlyRaw.precipitation[idx])
              : null,
          weatherCode:
            typeof hourlyRaw?.weather_code?.[idx] === 'number'
              ? hourlyRaw.weather_code[idx]
              : 0,
        };
      });

    const dailyDates: string[] = Array.isArray(dailyRaw?.time) ? dailyRaw.time : [];
    const daily: DailyForecastItem[] = dailyDates.slice(0, 7).map((dateStr, idx) => ({
      date: dateStr,
      weatherCode: typeof dailyRaw?.weather_code?.[idx] === 'number' ? dailyRaw.weather_code[idx] : 0,
      maxTemp: Math.round(Number(dailyRaw?.temperature_2m_max?.[idx] ?? 0)),
      minTemp: Math.round(Number(dailyRaw?.temperature_2m_min?.[idx] ?? 0)),
      rainSum:
        typeof dailyRaw?.precipitation_sum?.[idx] === 'number'
          ? Number(dailyRaw.precipitation_sum[idx])
          : null,
      rainProbability:
        typeof dailyRaw?.precipitation_probability_max?.[idx] === 'number'
          ? Math.round(dailyRaw.precipitation_probability_max[idx])
          : null,
    }));

    return {
      currentTemp: Math.round(cur.temperature_2m),
      feelsLike:
        typeof cur.apparent_temperature === 'number' ? Math.round(cur.apparent_temperature) : null,
      humidity:
        typeof cur.relative_humidity_2m === 'number' ? Math.round(cur.relative_humidity_2m) : null,
      windSpeed:
        typeof cur.wind_speed_10m === 'number' ? Math.round(cur.wind_speed_10m * 10) / 10 : null,
      windDirection:
        typeof cur.wind_direction_10m === 'number' ? Math.round(cur.wind_direction_10m) : null,
      precipitation:
        typeof cur.precipitation === 'number'
          ? cur.precipitation
          : typeof cur.rain === 'number'
            ? cur.rain
            : null,
      rainProbability: daily[0]?.rainProbability ?? hourly[0]?.rainProbability ?? null,
      weatherCode: typeof cur.weather_code === 'number' ? cur.weather_code : 0,
      todayMax: daily[0]?.maxTemp ?? null,
      todayMin: daily[0]?.minTemp ?? null,
      updatedAt: curTimeStr || new Date().toISOString(),
      hourly,
      daily,
    };
  } finally {
    window.clearTimeout(timer);
  }
}

export function windDirectionLabel(degrees: number | null): string {
  if (degrees === null || Number.isNaN(degrees)) return '—';
  const dirs = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'];
  return dirs[Math.round((((degrees % 360) + 360) % 360) / 45) % 8];
}

export function describeWeatherCode(code: number, lang: 'en' | 'hi' | 'te'): string {
  const labels: Record<string, { en: string; hi: string; te: string }> = {
    clear: { en: 'Clear Sky', hi: 'साफ़ आसमान', te: 'నిర్మల ఆకాశం' },
    partly: { en: 'Partly Cloudy', hi: 'आंशिक बादल', te: 'సగటు మేఘావృతం' },
    cloudy: { en: 'Cloudy', hi: 'बादल छाए हुए', te: 'మేఘావృతం' },
    fog: { en: 'Foggy', hi: 'कोहरा', te: 'మంచు' },
    rain: { en: 'Rain', hi: 'वर्षा', te: 'వర్షం' },
    storm: { en: 'Thunderstorm', hi: 'गरज के साथ बारिश', te: 'ఉరుములతో వర్షం' },
  };
  let key = 'partly';
  if (code === 0) key = 'clear';
  else if (code <= 2) key = 'partly';
  else if (code === 3) key = 'cloudy';
  else if (code >= 45 && code <= 48) key = 'fog';
  else if (code >= 95) key = 'storm';
  else if (code >= 51) key = 'rain';
  return labels[key][lang];
}
