import { useState } from 'react';
import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { AppLayout, type DashboardToolModal } from './components/AppLayout';
import { DemoAuthProvider, useDemoAuth } from './context/DemoAuthContext';
import { LanguageProvider } from './context/LanguageContext';
import { AboutPage } from './pages/AboutPage';
import { AskPage } from './pages/AskPage';
import { DetectPage } from './pages/DetectPage';
import { FarmingCalendarPage } from './pages/FarmingCalendarPage';
import { HomePage } from './pages/HomePage';
import { LoginPage } from './pages/LoginPage';
import { MarketPricesPage } from './pages/MarketPricesPage';
import { ResultsPage } from './pages/ResultsPage';
import { SchemesPage } from './pages/SchemesPage';
import { WeatherPage } from './pages/WeatherPage';

function AppShell() {
  const { demoUser } = useDemoAuth();
  const { pathname } = useLocation();
  const [activeModal, setActiveModal] = useState<DashboardToolModal>(null);

  if (pathname === '/login') {
    return <LoginPage />;
  }

  // Protected local demo routes redirect to /login when there is no active demo session.
  if (!demoUser) {
    return <Navigate to="/login" replace />;
  }

  // Persistent global left-sidebar layout across ALL authenticated pages.
  return (
    <AppLayout activeModal={activeModal} onOpenModal={setActiveModal}>
      <Routes>
        <Route path="/" element={<Navigate to="/dashboard" replace />} />
        <Route path="/dashboard" element={<HomePage onOpenModal={setActiveModal} />} />
        <Route path="/detect" element={<DetectPage />} />
        <Route path="/results" element={<ResultsPage />} />
        <Route path="/ask" element={<AskPage />} />
        <Route path="/schemes" element={<SchemesPage />} />
        <Route path="/market-prices" element={<MarketPricesPage />} />
        <Route path="/weather" element={<WeatherPage />} />
        <Route path="/farming-calendar" element={<FarmingCalendarPage />} />
        <Route path="/about" element={<AboutPage />} />
        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Routes>
    </AppLayout>
  );
}

export function App() {
  return (
    <LanguageProvider>
      <DemoAuthProvider>
        <BrowserRouter>
          <AppShell />
        </BrowserRouter>
      </DemoAuthProvider>
    </LanguageProvider>
  );
}

export default App;
