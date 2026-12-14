import { useEffect, useState } from 'react';
import { ArrowRight, ChevronRight } from 'lucide-react';
import { getDashboardSummary, getInvoices } from '../api';
import { sample, visitor } from '../preview';
import AgentPanel from './AgentPanel';
import { TOKENS } from '../tokens';

const currency = new Intl.NumberFormat('en-IN', {
  style: 'currency', currency: 'INR', maximumFractionDigits: 0,
});

export default function Dashboard({ offline, onSelectInvoice, onNavigateOpportunities }) {
  const [summary, setSummary] = useState(visitor ? sample.summary : null);
  const [invoices, setInvoices] = useState(visitor ? sample.invoices.slice(0, 5) : null);

  useEffect(() => {
    if (offline) return;
    let active = true;
    getDashboardSummary().then(data => {
      if (active) setSummary(data);
    }).catch(() => { if (active && !visitor) setSummary(false); });
    getInvoices().then(data => {
      if (active) setInvoices(data.invoices.filter(row => row.tier !== 'do_not_contact').slice(0, 5));
    }).catch(() => { if (active && !visitor) setInvoices(false); });
    return () => { active = false; };
  }, [offline]);

  const metrics = summary && [
    ['Revenue at risk', summary.total_revenue_at_risk, 'Overdue balances and checkout losses'],
    ['Estimated recovery', summary.total_recoverable, 'Based on 78% of overdue balances'],
    ['Recovered', summary.total_actually_recovered, 'Confirmed payments'],
  ];

  return (
    <div className="space-y-8 tabular-nums">
      <section>
        <h2 className="text-4xl font-medium tracking-tight mb-5" style={{fontFamily: '"Source Serif 4", Georgia, serif'}}>Recovery overview</h2>
        {metrics ? (
          <dl className="grid md:grid-cols-3 rounded-2xl border border-neu bg-neu-surface">
            {metrics.map(([label, value, note]) => (
              <div key={label} className="p-5 lg:p-7 border-neu border-b md:border-b-0 md:border-r last:border-0">
                <dt className="text-sm text-neu-secondary">{label}</dt>
                <dd className="text-2xl lg:text-3xl xl:text-4xl tracking-tight font-medium my-2">{currency.format(value)}</dd>
                <dd className="text-sm text-neu-secondary">{note}</dd>
              </div>
            ))}
          </dl>
        ) : <p role="status">{summary === null ? 'Loading balances…' : 'Could not load balances. Refresh to try again.'}</p>}
      </section>

      {visitor && <AgentPanel offline={offline} />}
      <section className="bg-neu-surface border border-neu rounded-2xl">
        <div className="flex flex-wrap justify-between items-center gap-4 p-5 md:p-6">
          <div>
            <h2 className="text-xl font-semibold">Invoices to review</h2>
            <p className="text-sm text-neu-secondary mt-1">
              {summary && summary.overdue_invoices_count.toLocaleString('en-IN') + ' overdue invoices · '}
              Highest recovery scores first
            </p>
          </div>
          <button onClick={onNavigateOpportunities} className={`flex items-center gap-2 px-4 py-3 rounded-lg bg-brand text-on-brand hover:bg-brand-hover text-sm font-medium ${TOKENS.focus}`}>
            Review opportunities <ArrowRight size={16}/>
          </button>
        </div>
        {invoices?.length ? (
          <table className="w-full text-sm text-right">
            <thead className="bg-neu-base text-neu-secondary">
              <tr>
                <th className="font-medium text-left pl-4 md:pl-6 py-3">Invoice</th>
                <th className="hidden sm:table-cell font-medium text-left">Customer</th>
                <th className="font-medium">Overdue</th>
                <th className="hidden sm:table-cell font-medium">Recovery score</th>
                <th className="font-medium">Balance</th>
                <th aria-label="Open invoice" className="w-8 md:w-16"/>
              </tr>
            </thead>
            <tbody>
              {invoices.map(row => {
                const score = Math.round(row.recovery_score * 100);
                return (
                  <tr key={row.invoice_id} className="relative border-t border-neu hover:bg-neu-base focus-within:bg-neu-base">
                    <td className="pl-4 md:pl-6 py-4 text-left">
                      <button onClick={() => onSelectInvoice(row.invoice_id)} className="cursor-pointer font-mono text-brand after:absolute after:inset-0 focus-visible:underline">
                        {row.invoice_id}
                      </button>
                    </td>
                    <td className="hidden sm:table-cell text-left text-neu-secondary">{row.customer_id}</td>
                    <td>{row.days_overdue} days</td>
                    <td className="hidden sm:table-cell">
                      <div className="flex items-center justify-end gap-3">
                        <div className="w-20 lg:w-32 h-1.5 rounded bg-neu-base overflow-hidden" aria-hidden="true">
                          <div className="h-full bg-brand" style={{width: score + '%'}}/>
                        </div>
                        <span className="w-10">{score}%</span>
                      </div>
                    </td>
                    <td className="font-medium">{currency.format(row.amount)}</td>
                    <td><ChevronRight size={16} className="mx-auto text-neu-secondary"/></td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        ) : (
          <p role="status" className="px-6 pb-6">{invoices === null ? 'Loading invoices…' : invoices === false ? 'Could not load invoices. Refresh to try again.' : 'No eligible invoices to review'}</p>
        )}
        {summary && <p className="text-sm text-neu-secondary p-5 md:px-6 border-t border-neu">
          {summary.leaks_detected_count === 0 ? 'No checkout issues detected' :
            `${summary.leaks_detected_count} checkout ${summary.leaks_detected_count === 1 ? 'issue' : 'issues'} detected`}
        </p>}
      </section>
    </div>
  );
}
