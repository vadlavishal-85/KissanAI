import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import { LanguageProvider, useLanguage } from '../context/LanguageContext';
import { FarmingCalendarPage } from '../pages/FarmingCalendarPage';

describe('FarmingCalendarPage (5-Stage Tomato Guide)', () => {
  it('renders all five stages in chronological order with photos, activities, outcomes, and accuracy note', () => {
    render(
      <LanguageProvider>
        <FarmingCalendarPage />
      </LanguageProvider>,
    );

    expect(screen.getByRole('heading', { name: 'Tomato Farming Calendar' })).toBeInTheDocument();
    expect(screen.getByText('Complete 5-Stage Crop Guide from Nursery to Harvest')).toBeInTheDocument();
    expect(screen.getByText('Days 1 – 25')).toBeInTheDocument();
    expect(screen.getByText('Days 25 – 30')).toBeInTheDocument();
    expect(screen.getByText('Days 30 – 60')).toBeInTheDocument();
    expect(screen.getByText('Days 60 – 90')).toBeInTheDocument();
    expect(screen.getByText('Days 90+')).toBeInTheDocument();

    expect(screen.getByText('Nursery / Seedling Care & Hygiene')).toBeInTheDocument();
    expect(screen.getByText('Transplanting & Establishment')).toBeInTheDocument();
    expect(screen.getByText('Vegetative Growth & Leaf Scouting')).toBeInTheDocument();
    expect(screen.getByText('Flowering & Fruit Set Monitoring')).toBeInTheDocument();
    expect(screen.getByText('Harvesting & Grading')).toBeInTheDocument();

    const imgs = screen.getAllByRole('img');
    expect(imgs).toHaveLength(5);
    const srcs = new Set(imgs.map((img) => img.getAttribute('src')));
    expect(srcs.size).toBe(5);

    expect(screen.getByText(/General Reference Timeline/i)).toBeInTheDocument();
    expect(screen.getByText(/No pesticide dosages/i)).toBeInTheDocument();
  });

  it('expands selected stage guidance without navigating away', async () => {
    const user = userEvent.setup();
    render(
      <LanguageProvider>
        <FarmingCalendarPage />
      </LanguageProvider>,
    );

    await user.click(screen.getByRole('button', { name: /Transplanting & Establishment/i }));
    expect(screen.getByText(/Selected Stage Focus/i)).toBeInTheDocument();
    expect(screen.getByText(/cooler morning or evening hours/i)).toBeInTheDocument();
  });

  it('translates complete calendar content across English, Hindi, and Telugu', async () => {
    const user = userEvent.setup();

    function Switcher() {
      const { setLanguage } = useLanguage();
      return (
        <>
          <button type="button" onClick={() => setLanguage('hi')}>HI</button>
          <button type="button" onClick={() => setLanguage('te')}>TE</button>
          <FarmingCalendarPage />
        </>
      );
    }

    render(
      <LanguageProvider>
        <Switcher />
      </LanguageProvider>,
    );

    await user.click(screen.getByRole('button', { name: 'HI' }));
    expect(screen.getByRole('heading', { name: 'टमाटर खेती कैलेंडर' })).toBeInTheDocument();
    expect(screen.getByText('नर्सरी / पौध देखभाल एवं स्वच्छता')).toBeInTheDocument();
    expect(screen.getByText('दिन 90+')).toBeInTheDocument();
    expect(screen.getByText(/रोपाई के लिए तैयार मजबूत और स्वस्थ पौध/i)).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'TE' }));
    expect(screen.getByRole('heading', { name: 'టమాటా సాగు క్యాలెండర్' })).toBeInTheDocument();
    expect(screen.getByText('నారుమడి / నారు సంరక్షణ & శుభ్రత')).toBeInTheDocument();
    expect(screen.getByText('రోజులు 90+')).toBeInTheDocument();
    expect(screen.getByText(/నాటడానికి సిద్ధంగా ఉన్న బలమైన, ఆరోగ్యకరమైన నారు/i)).toBeInTheDocument();
  });
});
