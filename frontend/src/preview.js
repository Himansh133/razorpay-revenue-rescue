import sample from './sample.json';

export const visitor = window.location.pathname.replace(/\/$/, '') === '/dashboard';
export { sample };

export function sampleDetail(id) {
  const row = sample.invoices.find(item => item.invoice_id === id);
  if (!row) throw new Error('Invoice unavailable while the server reconnects.');
  return { ...row, customer_profile: { ltv: row.ltv }, recovery_score_breakdown: { tier: row.tier } };
}

export function sampleOffer(id, floor) {
  const row = sampleDetail(id);
  const terms = [0, 7, 14, 30, 45, 60, 90];
  const candidates = row.probabilities.map((probability, index) => {
    const discount = 5 * (1 + Math.floor(index / terms.length));
    const amount = row.amount * (100 - discount) / 100;
    return {
      discount_pct: discount, days_to_payment: terms[index % terms.length],
      offer_amount: amount, is_valid: amount >= floor, acceptance_probability: probability,
      expected_value: Math.round(amount * probability * 100) / 100,
    };
  });
  const best = candidates.filter(c => c.is_valid).sort((a, b) => b.expected_value - a.expected_value)[0];
  return { merchant_floor: floor, all_candidates: candidates, best_offer: best };
}
