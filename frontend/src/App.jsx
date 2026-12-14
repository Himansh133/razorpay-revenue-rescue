import React, { useState, useEffect } from 'react';
import Dashboard from './components/Dashboard';
import OpportunitiesList from './components/OpportunitiesList';
import RecoveryCase from './pages/RecoveryCase';
import { visitor } from './preview';
import { getHealth } from './api';
import { TOKENS } from './tokens';
import {
  LayoutDashboard,
  Target,
  FileSearch,
  CheckCircle2,
  Sun,
  Moon
} from 'lucide-react';

export default function App() {
  const [currentView, setCurrentView] = useState('dashboard'); // 'dashboard' | 'opportunities' | 'recovery_case'
  const [selectedInvoiceId, setSelectedInvoiceId] = useState('INV001184');
  const [apiConnected, setApiConnected] = useState(null);
  const [theme, setTheme] = useState(() => {
    return localStorage.getItem('theme') || 'light';
  });

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem('theme', theme);
  }, [theme]);

  useEffect(() => {
    let stopped = false;
    let retry;
    async function checkBackend() {
      try {
        const res = await getHealth();
        if (!stopped) setApiConnected(res?.status === 'ok');
      } catch (err) {
        console.error("Backend health check failed:", err);
        if (stopped) return;
        setApiConnected(false);
        if (visitor) retry = setTimeout(checkBackend, 15000);
      }
    }
    checkBackend();
    return () => { stopped = true; clearTimeout(retry); };
  }, []);

  if (!visitor && !apiConnected) {
    return (
      <main className="min-h-screen grid place-content-center text-center gap-4 p-6">
        <h1 className="text-2xl font-semibold">Revenue Rescue</h1>
        <p role="status" className="text-neu-secondary max-w-md">
          {apiConnected === null
            ? 'Connecting to the private dashboard. The server may take a minute to wake up.'
            : 'Couldn’t open the dashboard. Retry to sign in or check the server connection.'}
        </p>
        {apiConnected === false && <button className="bg-brand text-on-brand rounded-lg p-3 cursor-pointer" onClick={() => window.location.reload()}>Retry</button>}
        <a className="underline py-3" href="/">Back to home</a>
      </main>
    );
  }

  const toggleTheme = () => {
    setTheme(prev => (prev === 'dark' ? 'light' : 'dark'));
  };

  const handleSelectInvoice = (invId) => {
    window.scrollTo(0, 0);
    setSelectedInvoiceId(invId);
    setCurrentView('recovery_case');
  };

  return (
    <div className="min-h-screen bg-neu-base text-neu-primary font-sans antialiased p-4 md:p-8 selection:bg-brand selection:text-on-brand transition-colors duration-300">
      <div className="max-w-7xl mx-auto space-y-8">
        {/* TOP HEADER NAVIGATION */}
        <header className={`pb-5 border-b border-neu flex flex-col lg:flex-row lg:items-center justify-between gap-6 transition-neumorphic`}>
          <div className="flex items-center gap-4">
            <a href="/" aria-label="Revenue Rescue home"><img src="/favicon.svg?v=2" width="44" alt=""/></a>
            <div>
              <div className="flex flex-wrap items-center gap-3">
                <h1 className="text-xl font-semibold font-display text-neu-primary tracking-tight">
                  Revenue Rescue
                </h1>
                <span className="text-xs font-medium text-recovered flex items-center gap-1">
                  {apiConnected ? <><CheckCircle2 size={16} /> Connected</> : 'Sample snapshot · Reconnecting…'}
                </span>
              </div>
              <p className="text-xs text-neu-secondary font-medium mt-0.5">
                {visitor ? 'Public dashboard · Sample invoices' : 'Merchant dashboard'}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-4 self-start md:self-auto flex-wrap">
            {/* Theme Toggle Button */}
            <button
              onClick={toggleTheme}
              aria-label="Toggle Theme"
              title={theme === 'dark' ? 'Switch to Light Mode' : 'Switch to Dark Mode'}
              className={`p-3 ${TOKENS.radius.button} bg-neu-surface ${TOKENS.shadows.extrudedSmall} hover:${TOKENS.shadows.extrudedHover} text-neu-primary font-medium transition-neumorphic flex items-center gap-2 ${TOKENS.focus}`}
            >
              {theme === 'dark' ? (
                <>
                  <Sun size={16} className="text-neu-secondary" />
                  <span className="text-xs font-display hidden sm:inline">Light</span>
                </>
              ) : (
                <>
                  <Moon size={16} className="text-brand" />
                  <span className="text-xs font-display hidden sm:inline">Dark</span>
                </>
              )}
            </button>

            {/* Navigation Buttons */}
            <nav className={`p-1 ${TOKENS.radius.button} ${TOKENS.shadows.insetSmall} bg-neu-surface flex flex-wrap gap-2`}>
              <button
                onClick={() => setCurrentView('dashboard')}
                className={`px-2 sm:px-5 py-2 text-sm font-medium font-display ${TOKENS.radius.inner} transition-neumorphic flex items-center gap-2 ${
                  currentView === 'dashboard'
                    ? `bg-neu-surface ${TOKENS.shadows.extrudedSmall} text-brand`
                    : 'text-neu-secondary hover:text-neu-primary'
                } ${TOKENS.focus}`}
              >
                <LayoutDashboard size={16} /> Dashboard
              </button>

              <button
                onClick={() => setCurrentView('opportunities')}
                className={`px-2 sm:px-5 py-2 text-sm font-medium font-display ${TOKENS.radius.inner} transition-neumorphic flex items-center gap-2 ${
                  currentView === 'opportunities'
                    ? `bg-neu-surface ${TOKENS.shadows.extrudedSmall} text-brand`
                    : 'text-neu-secondary hover:text-neu-primary'
                } ${TOKENS.focus}`}
              >
                <Target size={16} /> Opportunities
              </button>

              {currentView === 'recovery_case' && (
                <button
                  onClick={() => setCurrentView('recovery_case')}
                  className={`px-2 sm:px-5 py-2 text-sm font-medium font-display ${TOKENS.radius.inner} transition-neumorphic flex items-center gap-2 bg-neu-surface ${TOKENS.shadows.extrudedSmall} text-brand ${TOKENS.focus}`}
                >
                  <FileSearch size={16} /> Case: {selectedInvoiceId}
                </button>
              )}
            </nav>
          </div>
        </header>

        {/* MAIN VIEW CONTENT AREA */}
        <main className="transition-all duration-300">
          {currentView === 'dashboard' && (
            <Dashboard key={!!apiConnected} offline={!apiConnected}
              onSelectInvoice={handleSelectInvoice}
              onNavigateOpportunities={() => setCurrentView('opportunities')}
            />
          )}

          {currentView === 'opportunities' && (
            <OpportunitiesList offline={!apiConnected} onSelectInvoice={handleSelectInvoice} />
          )}

          {currentView === 'recovery_case' && (
            <RecoveryCase offline={!apiConnected}
              invoiceId={selectedInvoiceId}
              onBack={() => setCurrentView('opportunities')}
            />
          )}
        </main>

        {/* FOOTER NARRATIVE BRANDING */}
        <footer className="text-center pt-8 pb-4 text-xs text-neu-secondary font-medium flex flex-col sm:flex-row justify-between items-center gap-4">
          <span>Revenue Rescue</span>
          <span>Payment links powered by Razorpay</span>
        </footer>
      </div>
    </div>
  );
}
