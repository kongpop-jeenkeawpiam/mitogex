import React from 'react';
import type { PredictorCall, PredictorSeverity } from '../../types/api';
import { formatPredictorBadgeText, getSeverityDisplay } from '../../utils/predictors';

interface SeverityBadgeProps {
  call?: PredictorCall;
  severity?: PredictorSeverity;
  label?: string;
  showScore?: boolean;
}

/**
 * WCAG 2.2 AA badge that NEVER relies on color alone:
 * always pairs a geometric symbol (▲, ◆, ●, ✓, —) with explicit text.
 */
export const SeverityBadge: React.FC<SeverityBadgeProps> = ({
  call,
  severity,
  label,
  showScore = true,
}) => {
  if (call) {
    const formatted = formatPredictorBadgeText(call);
    return (
      <span
        className="sev-badge"
        data-severity={formatted.display.severity}
        aria-label={`${formatted.display.ariaLabel}: ${formatted.text}${formatted.score ? ` (${formatted.score})` : ''}`}
      >
        <span aria-hidden="true">{formatted.display.symbol}</span>
        <span>{formatted.text}</span>
        {showScore && formatted.score && (
          <span className="tabular" style={{ fontWeight: 500, opacity: 0.88 }}>
            ({formatted.score})
          </span>
        )}
      </span>
    );
  }

  const display = getSeverityDisplay(severity);
  const text = label ?? display.shortLabel;
  return (
    <span className="sev-badge" data-severity={display.severity} aria-label={`${display.ariaLabel}: ${text}`}>
      <span aria-hidden="true">{display.symbol}</span>
      <span>{text}</span>
    </span>
  );
};
