import { describe, expect, it } from 'vitest';
import { formatPredictorBadgeText, getSeverityDisplay } from '../utils/predictors';

describe('Accessible predictor severity mapping', () => {
  it('assigns distinct geometric symbols and text labels to every severity level', () => {
    const severities = ['pathogenic', 'likely_pathogenic', 'uncertain', 'benign', 'na'] as const;
    const symbols = new Set<string>();
    for (const sev of severities) {
      const display = getSeverityDisplay(sev);
      expect(display.shortLabel.length).toBeGreaterThan(0);
      expect(display.ariaLabel.length).toBeGreaterThan(0);
      symbols.add(display.symbol);
    }
    expect(symbols.size).toBe(5);
  });

  it('formats predictor calls with score and falls back cleanly for N/A', () => {
    const pathogenic = formatPredictorBadgeText({
      raw: 'D',
      label: 'Deleterious',
      severity: 'pathogenic',
      score: '0.98',
    });
    expect(pathogenic.display.symbol).toBe('▲');
    expect(pathogenic.text).toBe('Deleterious');
    expect(pathogenic.score).toBe('0.98');

    const missing = formatPredictorBadgeText(undefined);
    expect(missing.display.severity).toBe('na');
    expect(missing.text).toBe('N/A');
  });
});
