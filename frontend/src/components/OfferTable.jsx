import React from 'react';
import { TOKENS } from '../tokens';

export default function OfferTable({ candidates = [], formatRupees }) {
  return (
    <div className="space-y-3 max-h-80 overflow-y-auto pr-2 custom-scrollbar">
      {candidates.map((cand, idx) => {
        const isValid = cand.is_valid;

        return (
          <div
            key={idx}
            className={`p-4 ${TOKENS.radius.button} flex flex-col lg:flex-row lg:items-center gap-2 justify-between text-xs font-mono ${
              isValid
                ? `bg-neu-surface ${TOKENS.shadows.extrudedSmall} text-neu-primary`
                : `bg-neu-surface ${TOKENS.shadows.inset} opacity-60 text-neu-secondary`
            }`}
          >
            <div className="flex flex-wrap items-center gap-2 sm:gap-4">
              <span className={isValid ? 'font-semibold text-brand' : 'line-through text-neu-secondary'}>
                {formatRupees(cand.offer_amount)}
              </span>
              <span className="text-xs text-neu-secondary">
                {cand.discount_pct}% discount | {cand.days_to_payment}d terms
              </span>
            </div>

            <div className="flex flex-wrap items-center gap-2 sm:gap-4">
              <span>EV: {formatRupees(cand.expected_value)}</span>
              <span>Prob: {Math.round(cand.acceptance_probability * 100)}%</span>
              {isValid ? (
                <span className="text-recovered font-semibold text-xs">Valid</span>
              ) : (
                <span className="text-red-500 font-semibold text-xs flex items-center gap-1">
                  Below minimum
                </span>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}
