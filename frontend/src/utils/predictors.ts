import type { PredictorCall, PredictorSeverity } from '../types/api';

export interface SeverityDisplay {
  severity: PredictorSeverity;
  symbol: string;
  shortLabel: string;
  ariaLabel: string;
}

const SEVERITY_MAP: Record<PredictorSeverity, SeverityDisplay> = {
  pathogenic: {
    severity: 'pathogenic',
    symbol: '▲',
    shortLabel: 'Pathogenic',
    ariaLabel: 'Pathogenic prediction',
  },
  likely_pathogenic: {
    severity: 'likely_pathogenic',
    symbol: '◆',
    shortLabel: 'Likely pathogenic',
    ariaLabel: 'Likely pathogenic prediction',
  },
  uncertain: {
    severity: 'uncertain',
    symbol: '●',
    shortLabel: 'Uncertain',
    ariaLabel: 'Uncertain or moderate significance prediction',
  },
  benign: {
    severity: 'benign',
    symbol: '✓',
    shortLabel: 'Benign',
    ariaLabel: 'Benign or tolerated prediction',
  },
  na: {
    severity: 'na',
    symbol: '—',
    shortLabel: 'N/A',
    ariaLabel: 'Not available',
  },
};

export function getSeverityDisplay(severity: PredictorSeverity | string | undefined): SeverityDisplay {
  if (severity && severity in SEVERITY_MAP) {
    return SEVERITY_MAP[severity as PredictorSeverity];
  }
  return SEVERITY_MAP.na;
}

export function formatPredictorBadgeText(call: PredictorCall | undefined): {
  display: SeverityDisplay;
  text: string;
  score: string | null;
} {
  if (!call) {
    return { display: SEVERITY_MAP.na, text: 'N/A', score: null };
  }
  const display = getSeverityDisplay(call.severity);
  const label = call.label && call.label !== '.' ? call.label : display.shortLabel;
  const score = call.score && call.score !== '.' ? call.score : null;
  return { display, text: label, score };
}
