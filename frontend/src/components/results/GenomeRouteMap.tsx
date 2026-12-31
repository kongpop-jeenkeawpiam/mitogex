import React, { useMemo, useState } from 'react';
import type { VariantRecord } from '../../types/api';
import {
  bpToTrackX,
  layoutVariantStops,
  MT_GENOME_LENGTH,
  MT_GENOME_SEGMENTS,
  TRACK_LINE_Y,
  TRACK_VIEWBOX_HEIGHT,
  TRACK_VIEWBOX_WIDTH,
} from '../../utils/genomeTrack';
import { formatHeteroplasmy } from '../../utils/format';

interface GenomeRouteMapProps {
  variants: readonly VariantRecord[];
  genomeLength?: number;
  selectedVariantId: string | null;
  onSelectVariant: (variant: VariantRecord) => void;
}

/**
 * Interactive 16,569 bp Mitochondrial Genome Route Map faithfully matching route-map.html:
 * - Gene-group colored segments along y=70
 * - White discs with deep navy ring (#14245C)
 * - Enlarged r=9 stops with staggered top position labels for disease-associated variants
 * - Hover tooltip + click/Enter to select & highlight row
 */
export const GenomeRouteMap: React.FC<GenomeRouteMapProps> = ({
  variants,
  genomeLength = MT_GENOME_LENGTH,
  selectedVariantId,
  onSelectVariant,
}) => {
  const [hoveredId, setHoveredId] = useState<string | null>(null);

  const stops = useMemo(
    () => layoutVariantStops(variants, genomeLength),
    [variants, genomeLength],
  );

  const hoveredStop = useMemo(
    () => stops.find((s) => s.variant.id === hoveredId) ?? null,
    [stops, hoveredId],
  );

  return (
    <div style={{ position: 'relative', marginBottom: 8 }}>
      <div style={{ width: '100%', overflowX: 'auto' }}>
        <svg
          width="100%"
          viewBox={`0 0 ${TRACK_VIEWBOX_WIDTH} ${TRACK_VIEWBOX_HEIGHT}`}
          style={{ minWidth: 720, display: 'block' }}
          role="img"
          aria-label={`Mitochondrial genome route map showing ${variants.length} variants across ${genomeLength.toLocaleString()} base pairs`}
        >
          {/* Baseline thin connector beneath gaps (tRNAs between coding blocks) */}
          <line
            x1={bpToTrackX(1, genomeLength)}
            x2={bpToTrackX(genomeLength, genomeLength)}
            y1={TRACK_LINE_Y}
            y2={TRACK_LINE_Y}
            stroke="#CBD5E1"
            strokeWidth={4}
          />

          {/* Canonical gene-group colored segments */}
          {MT_GENOME_SEGMENTS.map((seg) => {
            const x1 = bpToTrackX(seg.start, genomeLength);
            const x2 = bpToTrackX(seg.end, genomeLength);
            const midX = (x1 + x2) / 2;
            return (
              <g key={seg.id}>
                <line
                  x1={x1}
                  x2={x2}
                  y1={TRACK_LINE_Y}
                  y2={TRACK_LINE_Y}
                  stroke={seg.color}
                  strokeWidth={12}
                />
                <text
                  x={midX}
                  y={104}
                  textAnchor="middle"
                  fill="#3A4668"
                  fontSize={13}
                  fontWeight={400}
                >
                  {seg.label}
                </text>
              </g>
            );
          })}

          {/* Variant stops */}
          {stops.map((stop) => {
            const { variant, x, y, radius, strokeWidth, labelY } = stop;
            const isSelected = variant.id === selectedVariantId;
            const isHovered = variant.id === hoveredId;

            return (
              <g
                key={variant.id}
                role="button"
                tabIndex={0}
                aria-label={`Position ${variant.position} ${variant.ref} to ${variant.alt} in ${variant.gene}${variant.has_disease_record ? `, disease record: ${variant.mitomap_disease}` : ''}`}
                style={{ cursor: 'pointer', outline: 'none' }}
                onMouseEnter={() => setHoveredId(variant.id)}
                onMouseLeave={() => setHoveredId((prev) => (prev === variant.id ? null : prev))}
                onFocus={() => setHoveredId(variant.id)}
                onBlur={() => setHoveredId((prev) => (prev === variant.id ? null : prev))}
                onClick={() => onSelectVariant(variant)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    onSelectVariant(variant);
                  }
                }}
              >
                {labelY !== null && (
                  <>
                    <line
                      x1={x}
                      x2={x}
                      y1={labelY + 5}
                      y2={y - radius}
                      stroke="#14245C"
                      strokeOpacity={0.25}
                      strokeWidth={1.25}
                    />
                    <text
                      x={x}
                      y={labelY}
                      textAnchor="middle"
                      fontSize={15}
                      fontWeight={700}
                      fill={isSelected ? '#355BF1' : '#14245C'}
                    >
                      {variant.position}
                    </text>
                  </>
                )}

                {(isSelected || isHovered) && (
                  <circle
                    cx={x}
                    cy={y}
                    r={radius + 4}
                    fill="none"
                    stroke="#355BF1"
                    strokeWidth={2}
                  />
                )}

                <circle
                  cx={x}
                  cy={y}
                  r={radius}
                  fill={isSelected ? '#355BF1' : '#FFFFFF'}
                  stroke="#14245C"
                  strokeWidth={strokeWidth}
                />
              </g>
            );
          })}
        </svg>
      </div>

      {/* Flat crisp hover/focus readout bar */}
      <div
        aria-live="polite"
        style={{
          minHeight: 28,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 12,
          flexWrap: 'wrap',
          fontSize: 13,
          color: 'var(--ink-muted)',
          padding: '2px 4px',
        }}
      >
        {hoveredStop ? (
          <div className="tabular" style={{ color: 'var(--ink-primary)' }}>
            <strong>
              m.{hoveredStop.variant.position} {hoveredStop.variant.ref}&thinsp;&rsaquo;&thinsp;
              {hoveredStop.variant.alt}
            </strong>{' '}
            · {hoveredStop.variant.gene} · Heteroplasmy{' '}
            <strong>{formatHeteroplasmy(hoveredStop.variant.heteroplasmy)}</strong> · Filter{' '}
            {hoveredStop.variant.vcf_filter}
            {hoveredStop.variant.has_disease_record && (
              <>
                {' '}
                ·{' '}
                <strong style={{ color: 'var(--sev-pathogenic-ink)' }}>
                  {hoveredStop.variant.mitomap_disease}
                </strong>
              </>
            )}
          </div>
        ) : (
          <span>
            16,569 bp GRCh38 (rCRS) · Enlarged stops mark variants with MITOMAP disease records.
            Click any stop to highlight and inspect.
          </span>
        )}
      </div>
    </div>
  );
};
