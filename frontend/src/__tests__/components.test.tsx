import { describe, expect, it, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { SeverityBadge } from '../components/common/SeverityBadge';
import { RouteMapStepper } from '../components/layout/RouteMapStepper';
import { GenomeRouteMap } from '../components/results/GenomeRouteMap';
import { PipelineConfigForm } from '../components/wizard/PipelineConfigForm';
import type { VariantRecord } from '../types/api';
import { DEFAULT_PIPELINE_PARAMETERS } from '../utils/pipelineDeps';

const sampleVariants: VariantRecord[] = [
  {
    id: 'v-3243',
    position: 3243,
    end: 3243,
    ref: 'A',
    alt: 'G',
    gene: 'MT-TL1',
    gene_group: 'tRNA',
    molecule_type: 'tRNA',
    annotation: 'tRNA',
    aa_change: '.',
    heteroplasmy: 0.312,
    vcf_filter: 'PASS',
    mitomap_disease: 'MELAS / Leigh Syndrome',
    mitomap_status: 'Cfrm',
    has_disease_record: true,
    clinvar_sig: 'Pathogenic',
    clinvar_disease: 'MELAS',
    gnomad_af_hom: '0.0',
    gnomad_af_het: '0.0001',
    helix_af_hom: '0.0',
    helix_af_het: '0.0002',
    dbsnp_id: 'rs199474657',
    pubmed_ids: ['2102678'],
    predictors: {
      pathogenicity: {
        APOGEE2: { raw: 'P', label: 'Pathogenic', severity: 'pathogenic', score: '0.94' },
      },
      meta_predictors: {},
      cancer_specific: {},
    },
  },
];

describe('Core MitoGEx UI components', () => {
  it('renders accessible non-color-only SeverityBadge with symbol and text', () => {
    render(
      <SeverityBadge
        call={{ raw: 'P', label: 'Pathogenic', severity: 'pathogenic', score: '0.94' }}
      />,
    );
    expect(screen.getByText('Pathogenic')).toBeInTheDocument();
    expect(screen.getByText('(0.94)')).toBeInTheDocument();
    expect(screen.getByText('▲')).toBeInTheDocument();
  });

  it('renders 9 stops in RouteMapStepper in vertical and horizontal modes', () => {
    const { rerender } = render(<RouteMapStepper orientation="vertical" variant="rail" />);
    expect(screen.getByText('Quality control')).toBeInTheDocument();
    expect(screen.getByText('Variant calling')).toBeInTheDocument();
    expect(screen.getByText('Contamination')).toBeInTheDocument();

    rerender(<RouteMapStepper orientation="horizontal" variant="light" />);
    expect(screen.getByRole('list', { name: /horizontal pipeline/i })).toBeInTheDocument();
  });

  it('selects variant stop on click in GenomeRouteMap', async () => {
    const user = userEvent.setup();
    const onSelect = vi.fn();
    render(
      <GenomeRouteMap
        variants={sampleVariants}
        selectedVariantId={null}
        onSelectVariant={onSelect}
      />,
    );

    const stopBtn = screen.getByRole('button', { name: /Position 3243 A to G/i });
    await user.click(stopBtn);
    expect(onSelect).toHaveBeenCalledWith(sampleVariants[0]);
  });

  it('switches between Quick Mode and Advanced Mode in PipelineConfigForm', async () => {
    const user = userEvent.setup();
    let current = { ...DEFAULT_PIPELINE_PARAMETERS };
    const handleChange = vi.fn((next) => {
      current = next;
    });

    const { rerender } = render(
      <PipelineConfigForm
        params={current}
        inputType="fastq"
        sampleCount={6}
        onChange={handleChange}
      />,
    );

    expect(screen.getByLabelText(/Quality Control Tool/i)).toBeInTheDocument();
    await user.click(screen.getByRole('tab', { name: /Advanced Mode/i }));
    expect(handleChange).toHaveBeenCalled();

    rerender(
      <PipelineConfigForm
        params={{ ...current, mode: 'advanced' }}
        inputType="fastq"
        sampleCount={6}
        onChange={handleChange}
      />,
    );
    expect(screen.getByLabelText(/Phred quality/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/GATK \/ Picard JVM memory/i)).toBeInTheDocument();
  });
});
