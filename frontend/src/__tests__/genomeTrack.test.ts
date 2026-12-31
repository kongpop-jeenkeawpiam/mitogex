import { describe, expect, it } from 'vitest';
import type { VariantRecord } from '../types/api';
import {
  bpToTrackX,
  getGeneGroupColor,
  layoutVariantStops,
  MT_GENOME_LENGTH,
  MT_GENOME_SEGMENTS,
  TRACK_PAD_LEFT,
  TRACK_PAD_RIGHT,
  TRACK_VIEWBOX_WIDTH,
} from '../utils/genomeTrack';

function makeVariant(position: number, hasDisease: boolean): VariantRecord {
  return {
    id: `v-${position}`,
    position,
    end: position,
    ref: 'A',
    alt: 'G',
    gene: 'MT-ND1',
    gene_group: 'ND',
    molecule_type: 'Protein-coding',
    annotation: 'nonsynonymous',
    aa_change: 'p.A52T',
    heteroplasmy: 0.99,
    vcf_filter: 'PASS',
    mitomap_disease: hasDisease ? 'MELAS' : '',
    mitomap_status: hasDisease ? 'Cfrm' : '',
    has_disease_record: hasDisease,
    clinvar_sig: '',
    clinvar_disease: '',
    gnomad_af_hom: '.',
    gnomad_af_het: '.',
    helix_af_hom: '.',
    helix_af_het: '.',
    dbsnp_id: '.',
    pubmed_ids: [],
    predictors: { pathogenicity: {}, meta_predictors: {}, cancer_specific: {} },
  };
}

describe('Mitochondrial genome track projection', () => {
  it('maps 0..16569 bp cleanly within padded viewBox coordinates', () => {
    expect(bpToTrackX(0)).toBe(TRACK_PAD_LEFT);
    expect(bpToTrackX(MT_GENOME_LENGTH)).toBe(TRACK_VIEWBOX_WIDTH - TRACK_PAD_RIGHT);
    expect(bpToTrackX(3243)).toBeGreaterThan(200);
    expect(bpToTrackX(3243)).toBeLessThan(260);
  });

  it('staggers labels for close disease stops (e.g. m.3243 and m.3460)', () => {
    const stops = layoutVariantStops([
      makeVariant(73, false),
      makeVariant(3243, true),
      makeVariant(3460, true),
      makeVariant(11778, true),
    ]);
    expect(stops[0].labelY).toBeNull();
    expect(stops[0].radius).toBe(6);
    expect(stops[1].radius).toBe(9);
    expect(stops[1].labelY).toBe(22);
    expect(stops[2].labelY).toBe(42); // staggered to avoid collision with 3243
    expect(stops[3].labelY).toBe(22);
  });

  it('provides canonical gene-group colors matching route-map.html', () => {
    expect(MT_GENOME_SEGMENTS.length).toBe(13);
    expect(getGeneGroupColor('ND')).toBe('#355BF1');
    expect(getGeneGroupColor('CO')).toBe('#0B8A6A');
    expect(getGeneGroupColor('ATP')).toBe('#E38B00');
    expect(getGeneGroupColor('CYB')).toBe('#D6336C');
    expect(getGeneGroupColor('rRNA')).toBe('#7A5AE0');
    expect(getGeneGroupColor('D-loop')).toBe('#8A94AD');
  });
});
