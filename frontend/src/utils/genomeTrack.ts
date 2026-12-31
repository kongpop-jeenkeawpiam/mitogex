import type { GeneGroup, VariantRecord } from '../types/api';

export const MT_GENOME_LENGTH = 16569;

export interface GenomeSegment {
  id: string;
  label: string;
  start: number;
  end: number;
  group: GeneGroup;
  color: string;
}

export const GENE_GROUP_COLORS: Record<GeneGroup, string> = {
  'D-loop': '#8A94AD',
  tRNA: '#8A94AD',
  rRNA: '#7A5AE0',
  ND: '#355BF1',
  CO: '#0B8A6A',
  ATP: '#E38B00',
  CYB: '#D6336C',
};

/**
 * Canonical 16,569 bp human rCRS mitochondrial genome segments matching route-map.html.
 */
export const MT_GENOME_SEGMENTS: readonly GenomeSegment[] = [
  { id: 'dloop-1', label: 'D-loop', start: 1, end: 576, group: 'D-loop', color: '#8A94AD' },
  { id: 'rrna', label: 'rRNA', start: 577, end: 3229, group: 'rRNA', color: '#7A5AE0' },
  { id: 'nd1', label: 'ND1', start: 3307, end: 4262, group: 'ND', color: '#355BF1' },
  { id: 'nd2', label: 'ND2', start: 4470, end: 5511, group: 'ND', color: '#355BF1' },
  { id: 'co1', label: 'CO1', start: 5904, end: 7445, group: 'CO', color: '#0B8A6A' },
  { id: 'co2', label: 'CO2', start: 7586, end: 8269, group: 'CO', color: '#0B8A6A' },
  { id: 'atp', label: 'ATP', start: 8366, end: 9207, group: 'ATP', color: '#E38B00' },
  { id: 'co3', label: 'CO3', start: 9207, end: 9990, group: 'CO', color: '#0B8A6A' },
  { id: 'nd3-4', label: 'ND3–4', start: 10059, end: 12137, group: 'ND', color: '#355BF1' },
  { id: 'nd5', label: 'ND5', start: 12337, end: 14148, group: 'ND', color: '#355BF1' },
  { id: 'nd6', label: 'ND6', start: 14149, end: 14673, group: 'ND', color: '#355BF1' },
  { id: 'cyb', label: 'CYB', start: 14747, end: 15887, group: 'CYB', color: '#D6336C' },
  { id: 'dloop-2', label: 'D-loop', start: 16024, end: 16569, group: 'D-loop', color: '#8A94AD' },
];

export const TRACK_VIEWBOX_WIDTH = 1130;
export const TRACK_VIEWBOX_HEIGHT = 118;
export const TRACK_PAD_LEFT = 20;
export const TRACK_PAD_RIGHT = 20;
export const TRACK_LINE_Y = 70;

export function bpToTrackX(
  position: number,
  genomeLength = MT_GENOME_LENGTH,
  width = TRACK_VIEWBOX_WIDTH,
  padLeft = TRACK_PAD_LEFT,
  padRight = TRACK_PAD_RIGHT,
): number {
  const clamped = Math.max(0, Math.min(genomeLength, position));
  const usableWidth = width - padLeft - padRight;
  return padLeft + (clamped / genomeLength) * usableWidth;
}

export interface PositionedVariantStop {
  variant: VariantRecord;
  x: number;
  y: number;
  radius: number;
  strokeWidth: number;
  labelY: number | null;
}

/**
 * Computes SVG stop coordinates and staggers labels for disease-associated variants
 * so adjacent stops (e.g. m.3243 and m.3460) do not overlap horizontally.
 */
export function layoutVariantStops(
  variants: readonly VariantRecord[],
  genomeLength = MT_GENOME_LENGTH,
): PositionedVariantStop[] {
  const sorted = [...variants].sort((a, b) => a.position - b.position);
  let lastTopLabelX = -Infinity;
  let lastMidLabelX = -Infinity;
  const MIN_LABEL_GAP = 54;

  return sorted.map((variant) => {
    const x = bpToTrackX(variant.position, genomeLength);
    const isDisease = variant.has_disease_record;

    let labelY: number | null = null;
    if (isDisease) {
      if (x - lastTopLabelX >= MIN_LABEL_GAP) {
        labelY = 22;
        lastTopLabelX = x;
      } else if (x - lastMidLabelX >= MIN_LABEL_GAP) {
        labelY = 42;
        lastMidLabelX = x;
      } else {
        labelY = 22;
        lastTopLabelX = x;
      }
    }

    return {
      variant,
      x,
      y: TRACK_LINE_Y,
      radius: isDisease ? 9 : 6,
      strokeWidth: isDisease ? 4 : 2.5,
      labelY,
    };
  });
}

export function getGeneGroupColor(group: GeneGroup | string): string {
  if (group in GENE_GROUP_COLORS) {
    return GENE_GROUP_COLORS[group as GeneGroup];
  }
  return GENE_GROUP_COLORS['D-loop'];
}
