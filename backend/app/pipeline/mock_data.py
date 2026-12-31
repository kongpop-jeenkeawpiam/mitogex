"""Realistic human mtDNA fixture generator for Demo Cohort and mock pipeline runs."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from typing import Any

DEFAULT_DEMO_SAMPLES: list[str] = [
    "TEST65015",
    "TEST65016",
    "TEST65017",
    "TEST65018",
    "TEST65019",
    "TEST65020",
]

# Exact MitImpact 3.1.3 + extract_heteroplasmy.py output header
MITIMPACT_COLUMNS: list[str] = [
    "Chr",
    "Start",
    "End",
    "Ref",
    "Alt",
    "HeteroplasmyLevels",
    "Molecule_type",
    "Gene_symbol",
    "Extended_annotation",
    "Gene_position",
    "Gene_start",
    "Gene_end",
    "Gene_strand",
    "Codon_substitution",
    "AA_ref",
    "AA_alt",
    "AA_pos",
    "Functional_effect_general",
    "Functional_effect_detailed",
    "OMIM_id",
    "HGVS",
    "HGNC_id",
    "Respiratory_Chain_complex",
    "Ensembl_protein_id",
    "Ensembl_transcript_id",
    "Ensembl_gene_id",
    "Uniprot_id",
    "Uniprot_name",
    "NCBI_gene_id",
    "NCBI_protein_id",
    "PolyPhen2",
    "PolyPhen2_score",
    "SIFT",
    "SIFT_score",
    "SIFT4G",
    "SIFT4G_score",
    "VEST_pvalue",
    "VEST",
    "VEST_FDR",
    "Mitoclass1",
    "SNPDryad_score",
    "SNPDryad",
    "MitoTip_count",
    "MutationTaster_score",
    "MutationTaster_converted_rankscore",
    "MutationTaster",
    "MutationTaster_model",
    "MutationTaster_AAE",
    "FATHMM_score",
    "FATHMM_converted_rankscore",
    "FATHMM",
    "AlphaMissense_score",
    "AlphaMissense",
    "CADD_score",
    "CADD_phred_score",
    "CADD",
    "PROVEAN_score",
    "PROVEAN",
    "MutationAssessor",
    "MutationAssessor_score",
    "EFIN_SP_score",
    "EFIN_SP",
    "EFIN_HD_score",
    "EFIN_HD",
    "MLC",
    "MLC_score",
    "PANTHER",
    "PANTHER_score",
    "PhD_SNP",
    "PhD_SNP_score",
    "APOGEE1_score",
    "APOGEE1",
    "APOGEE2_score",
    "APOGEE2_probability",
    "APOGEE2",
    "CAROL_score",
    "CAROL",
    "Condel_score",
    "Condel",
    "COVEC_WMV_score",
    "COVEC_WMV",
    "MtoolBox_DS",
    "MtoolBox",
    "DEOGEN2_score",
    "DEOGEN2_rankscore",
    "DEOGEN2",
    "Meta_SNP",
    "Meta_SNP_score",
    "PhastCons_100V",
    "PhyloP_100V",
    "PhyloP_470Way",
    "PhastCons_470Way",
    "Clinvar_id",
    "Clinvar_ALLELEID",
    "Clinvar_CLNDISDB",
    "Clinvar_CLNDN",
    "Clinvar_CLNSIG",
    "MITOMAP_Disease_Hom_Het",
    "MITOMAP_Disease_Clinical_info",
    "MITOMAP_Disease_Status",
    "MITOMAP_General_GenBank_Freq",
    "MITOMAP_General_GenBank_Seqs",
    "MITOMAP_General_GenBank_Curated_refs",
    "MITOMAP_Variant_Class",
    "HelixMTdb_AC_hom",
    "HelixMTdb_AF_hom",
    "HelixMTdb_AC_het",
    "HelixMTdb_AF_het",
    "HelixMTdb_mean_ARF",
    "HelixMTdb_max_ARF",
    "ToMMo_54KJPN_AC",
    "ToMMo_54KJPN_AF",
    "ToMMo_54KJPN_AN",
    "Gnomad_AN",
    "Gnomad_AC_hom",
    "Gnomad_AC_het",
    "Gnomad_AF_hom",
    "Gnomad_AF_het",
    "Gnomad_filter",
    "GenBank_freq",
    "hpl_cnt_tot_frq",
    "Dloop_genbank_haplogroup_count",
    "COSMIC_90_id",
    "dbSNP_156",
    "SIFT_transf_score",
    "SIFT_transf",
    "PolyPhen2_transf_score",
    "PolyPhen2_transf",
    "MutationAssessor_transf_score",
    "MutationAssessor_transf",
    "CHASM_pvalue",
    "CHASM_FDR",
    "CHASM",
    "CPD_Frequency",
    "CPD_AA_ref",
    "CPD_AA_alt",
    "CPD_Aln_pos",
    "CPD_RefSeq_protein_id",
    "CPD_Species_name",
    "CPD_Ncbi_taxon_id",
    "EVmutation",
    "Site_A_InterP",
    "Site_B_InterP",
    "Covariation_score_InterP",
    "Site_A_IntraP",
    "Site_B_IntraP",
    "Covariation_score_IntraP",
    "DDG_intra",
    "DDG_intra_interface",
    "DDG_inter",
    "homoplasmy",
    "heteroplasmy",
    "Otherinfo1",
    "Otherinfo2",
    "Otherinfo3",
    "Otherinfo4",
    "Otherinfo5",
    "Otherinfo6",
    "VCF_Filter",
    "Otherinfo8",
    "Otherinfo9",
    "Otherinfo10",
]

# Shared human rCRS baseline polymorphisms
_BASE_POLYMORPHISMS: list[dict[str, Any]] = [
    {
        "Start": 73,
        "Ref": "A",
        "Alt": "G",
        "HeteroplasmyLevels": "0.994",
        "Molecule_type": "Control region",
        "Gene_symbol": "MT-DLOOP",
        "Extended_annotation": "Hypervariable segment II (HVS-II) polymorphism",
        "Functional_effect_general": "Non-coding",
        "MITOMAP_Disease_Clinical_info": ".",
        "MITOMAP_Disease_Status": ".",
        "Clinvar_CLNSIG": "Benign",
        "Clinvar_CLNDN": "not_specified",
        "Gnomad_AF_hom": "0.7824",
        "Gnomad_AF_het": "0.0041",
        "HelixMTdb_AF_hom": "0.7610",
        "HelixMTdb_AF_het": "0.0038",
        "dbSNP_156": "rs3087742",
        "VCF_Filter": "PASS",
        "profile": "benign_noncoding",
    },
    {
        "Start": 263,
        "Ref": "A",
        "Alt": "G",
        "HeteroplasmyLevels": "0.998",
        "Molecule_type": "Control region",
        "Gene_symbol": "MT-DLOOP",
        "Extended_annotation": "rCRS reference-specific variant in HVS-II",
        "Functional_effect_general": "Non-coding",
        "MITOMAP_Disease_Clinical_info": ".",
        "MITOMAP_Disease_Status": ".",
        "Clinvar_CLNSIG": "Benign",
        "Clinvar_CLNDN": "not_specified",
        "Gnomad_AF_hom": "0.9912",
        "Gnomad_AF_het": "0.0012",
        "HelixMTdb_AF_hom": "0.9895",
        "HelixMTdb_AF_het": "0.0015",
        "dbSNP_156": "rs2853515",
        "VCF_Filter": "PASS",
        "profile": "benign_noncoding",
    },
    {
        "Start": 750,
        "Ref": "A",
        "Alt": "G",
        "HeteroplasmyLevels": "0.996",
        "Molecule_type": "rRNA",
        "Gene_symbol": "MT-RNR1",
        "Extended_annotation": "12S ribosomal RNA common rCRS polymorphism",
        "Functional_effect_general": "rRNA variant",
        "MITOMAP_Disease_Clinical_info": ".",
        "MITOMAP_Disease_Status": ".",
        "Clinvar_CLNSIG": "Benign",
        "Clinvar_CLNDN": "not_specified",
        "Gnomad_AF_hom": "0.9894",
        "Gnomad_AF_het": "0.0011",
        "HelixMTdb_AF_hom": "0.9870",
        "HelixMTdb_AF_het": "0.0014",
        "dbSNP_156": "rs2853518",
        "VCF_Filter": "PASS",
        "profile": "benign_noncoding",
    },
    {
        "Start": 1438,
        "Ref": "A",
        "Alt": "G",
        "HeteroplasmyLevels": "0.993",
        "Molecule_type": "rRNA",
        "Gene_symbol": "MT-RNR1",
        "Extended_annotation": "12S ribosomal RNA common polymorphism",
        "Functional_effect_general": "rRNA variant",
        "MITOMAP_Disease_Clinical_info": ".",
        "MITOMAP_Disease_Status": ".",
        "Clinvar_CLNSIG": "Benign",
        "Clinvar_CLNDN": "not_specified",
        "Gnomad_AF_hom": "0.9671",
        "Gnomad_AF_het": "0.0018",
        "HelixMTdb_AF_hom": "0.9620",
        "HelixMTdb_AF_het": "0.0020",
        "dbSNP_156": "rs2001030",
        "VCF_Filter": "PASS",
        "profile": "benign_noncoding",
    },
    {
        "Start": 4769,
        "Ref": "A",
        "Alt": "G",
        "HeteroplasmyLevels": "0.995",
        "Molecule_type": "Protein-coding",
        "Gene_symbol": "MT-ND2",
        "Extended_annotation": "Synonymous variant in NADH dehydrogenase subunit 2",
        "AA_ref": "M",
        "AA_alt": "M",
        "AA_pos": "100",
        "Functional_effect_general": "Synonymous",
        "MITOMAP_Disease_Clinical_info": ".",
        "MITOMAP_Disease_Status": ".",
        "Clinvar_CLNSIG": "Benign",
        "Clinvar_CLNDN": "not_specified",
        "Gnomad_AF_hom": "0.9853",
        "Gnomad_AF_het": "0.0019",
        "HelixMTdb_AF_hom": "0.9821",
        "HelixMTdb_AF_het": "0.0021",
        "dbSNP_156": "rs3021086",
        "VCF_Filter": "PASS",
        "profile": "benign_coding",
    },
    {
        "Start": 7028,
        "Ref": "C",
        "Alt": "T",
        "HeteroplasmyLevels": "0.991",
        "Molecule_type": "Protein-coding",
        "Gene_symbol": "MT-CO1",
        "Extended_annotation": "Synonymous variant in Cytochrome c oxidase subunit I (haplogroup H marker)",
        "AA_ref": "A",
        "AA_alt": "A",
        "AA_pos": "375",
        "Functional_effect_general": "Synonymous",
        "MITOMAP_Disease_Clinical_info": ".",
        "MITOMAP_Disease_Status": ".",
        "Clinvar_CLNSIG": "Benign",
        "Clinvar_CLNDN": "not_specified",
        "Gnomad_AF_hom": "0.5831",
        "Gnomad_AF_het": "0.0033",
        "HelixMTdb_AF_hom": "0.5790",
        "HelixMTdb_AF_het": "0.0030",
        "dbSNP_156": "rs2015062",
        "VCF_Filter": "PASS",
        "profile": "benign_coding",
    },
    {
        "Start": 8860,
        "Ref": "A",
        "Alt": "G",
        "HeteroplasmyLevels": "0.997",
        "Molecule_type": "Protein-coding",
        "Gene_symbol": "MT-ATP6",
        "Extended_annotation": "Missense polymorphism p.T112A in ATP synthase F0 subunit 6",
        "AA_ref": "T",
        "AA_alt": "A",
        "AA_pos": "112",
        "Functional_effect_general": "Nonsynonymous",
        "MITOMAP_Disease_Clinical_info": ".",
        "MITOMAP_Disease_Status": ".",
        "Clinvar_CLNSIG": "Benign",
        "Clinvar_CLNDN": "not_specified",
        "Gnomad_AF_hom": "0.9941",
        "Gnomad_AF_het": "0.0010",
        "HelixMTdb_AF_hom": "0.9922",
        "HelixMTdb_AF_het": "0.0012",
        "dbSNP_156": "rs2001031",
        "VCF_Filter": "PASS",
        "profile": "benign_coding",
    },
    {
        "Start": 15326,
        "Ref": "A",
        "Alt": "G",
        "HeteroplasmyLevels": "0.996",
        "Molecule_type": "Protein-coding",
        "Gene_symbol": "MT-CYB",
        "Extended_annotation": "Missense polymorphism p.T194A in Cytochrome b",
        "AA_ref": "T",
        "AA_alt": "A",
        "AA_pos": "194",
        "Functional_effect_general": "Nonsynonymous",
        "MITOMAP_Disease_Clinical_info": ".",
        "MITOMAP_Disease_Status": ".",
        "Clinvar_CLNSIG": "Benign",
        "Clinvar_CLNDN": "not_specified",
        "Gnomad_AF_hom": "0.9925",
        "Gnomad_AF_het": "0.0011",
        "HelixMTdb_AF_hom": "0.9910",
        "HelixMTdb_AF_het": "0.0013",
        "dbSNP_156": "rs2853508",
        "VCF_Filter": "PASS",
        "profile": "benign_coding",
    },
]

# Six distinct authentic clinical & haplogroup profiles
_SAMPLE_PROFILES: list[dict[str, Any]] = [
    {
        "haplogroup": "H2a2a1",
        "quality": 0.985,
        "range": "1-16569",
        "missing_mutations": "",
        "global_private_mutations": "3243G",
        "contamination_status": "NO",
        "contamination_level": 0.002,
        "extra_variants": [
            {
                "Start": 3243,
                "Ref": "A",
                "Alt": "G",
                "HeteroplasmyLevels": "0.642",
                "Molecule_type": "tRNA",
                "Gene_symbol": "MT-TL1",
                "Extended_annotation": "Mitochondrial tRNA-Leu(UUR) D-loop stem pathogenic transition (MELAS)",
                "Functional_effect_general": "tRNA pathogenic",
                "MITOMAP_Disease_Clinical_info": "MELAS / MIDD / CPEO / Mitochondrial myopathy",
                "MITOMAP_Disease_Status": "Cfrm",
                "MITOMAP_General_GenBank_Curated_refs": "PMID:2102618;PMID:8447315;PMID:1566037",
                "Clinvar_CLNSIG": "Pathogenic",
                "Clinvar_CLNDN": "MELAS_syndrome|Maternally_inherited_diabetes_and_deafness",
                "Gnomad_AF_hom": "0.000018",
                "Gnomad_AF_het": "0.000248",
                "HelixMTdb_AF_hom": "0.000010",
                "HelixMTdb_AF_het": "0.000194",
                "dbSNP_156": "rs199474657",
                "VCF_Filter": "PASS",
                "profile": "pathogenic_trna",
            },
            {
                "Start": 11467,
                "Ref": "A",
                "Alt": "G",
                "HeteroplasmyLevels": "0.184",
                "Molecule_type": "Protein-coding",
                "Gene_symbol": "MT-ND4",
                "Extended_annotation": "Low-level heteroplasmic synonymous variant in MT-ND4",
                "AA_ref": "L",
                "AA_alt": "L",
                "AA_pos": "236",
                "Functional_effect_general": "Synonymous",
                "MITOMAP_Disease_Clinical_info": ".",
                "MITOMAP_Disease_Status": ".",
                "Clinvar_CLNSIG": "Benign",
                "Clinvar_CLNDN": "not_specified",
                "Gnomad_AF_hom": "0.1721",
                "Gnomad_AF_het": "0.0031",
                "HelixMTdb_AF_hom": "0.1695",
                "HelixMTdb_AF_het": "0.0029",
                "dbSNP_156": "rs2853493",
                "VCF_Filter": "PASS",
                "profile": "benign_coding",
            },
        ],
    },
    {
        "haplogroup": "J1c2",
        "quality": 0.962,
        "range": "1-16569",
        "missing_mutations": "295T",
        "global_private_mutations": "11778A 13708A",
        "contamination_status": "NO",
        "contamination_level": 0.004,
        "extra_variants": [
            {
                "Start": 11778,
                "Ref": "G",
                "Alt": "A",
                "HeteroplasmyLevels": "0.991",
                "Molecule_type": "Protein-coding",
                "Gene_symbol": "MT-ND4",
                "Extended_annotation": "Primary LHON missense mutation p.R340H in Complex I subunit ND4",
                "AA_ref": "R",
                "AA_alt": "H",
                "AA_pos": "340",
                "Functional_effect_general": "Nonsynonymous",
                "MITOMAP_Disease_Clinical_info": "LHON (Leber Hereditary Optic Neuropathy)",
                "MITOMAP_Disease_Status": "Cfrm",
                "MITOMAP_General_GenBank_Curated_refs": "PMID:3194753;PMID:15060109",
                "Clinvar_CLNSIG": "Pathogenic",
                "Clinvar_CLNDN": "Leber_hereditary_optic_neuropathy",
                "Gnomad_AF_hom": "0.000053",
                "Gnomad_AF_het": "0.000071",
                "HelixMTdb_AF_hom": "0.000046",
                "HelixMTdb_AF_het": "0.000062",
                "dbSNP_156": "rs199476112",
                "VCF_Filter": "PASS",
                "profile": "pathogenic_coding",
            },
            {
                "Start": 13708,
                "Ref": "G",
                "Alt": "A",
                "HeteroplasmyLevels": "0.988",
                "Molecule_type": "Protein-coding",
                "Gene_symbol": "MT-ND5",
                "Extended_annotation": "Haplogroup J defining missense variant p.A458T (LHON modifier)",
                "AA_ref": "A",
                "AA_alt": "T",
                "AA_pos": "458",
                "Functional_effect_general": "Nonsynonymous",
                "MITOMAP_Disease_Clinical_info": "LHON secondary / MS risk modifier",
                "MITOMAP_Disease_Status": "Reported",
                "MITOMAP_General_GenBank_Curated_refs": "PMID:1677313;PMID:1901598",
                "Clinvar_CLNSIG": "Benign/Likely_benign",
                "Clinvar_CLNDN": "Leber_hereditary_optic_neuropathy",
                "Gnomad_AF_hom": "0.1045",
                "Gnomad_AF_het": "0.0024",
                "HelixMTdb_AF_hom": "0.1012",
                "HelixMTdb_AF_het": "0.0021",
                "dbSNP_156": "rs28359178",
                "VCF_Filter": "PASS",
                "profile": "uncertain_coding",
            },
        ],
    },
    {
        "haplogroup": "U5a1",
        "quality": 0.974,
        "range": "1-16569",
        "missing_mutations": "",
        "global_private_mutations": "8344G 1555G",
        "contamination_status": "NO",
        "contamination_level": 0.003,
        "extra_variants": [
            {
                "Start": 8344,
                "Ref": "A",
                "Alt": "G",
                "HeteroplasmyLevels": "0.785",
                "Molecule_type": "tRNA",
                "Gene_symbol": "MT-TK",
                "Extended_annotation": "Mitochondrial tRNA-Lys T-loop pathogenic mutation (MERRF)",
                "Functional_effect_general": "tRNA pathogenic",
                "MITOMAP_Disease_Clinical_info": "MERRF (Myoclonic Epilepsy with Ragged Red Fibers)",
                "MITOMAP_Disease_Status": "Cfrm",
                "MITOMAP_General_GenBank_Curated_refs": "PMID:2111918;PMID:1845232",
                "Clinvar_CLNSIG": "Pathogenic",
                "Clinvar_CLNDN": "MERRF_syndrome",
                "Gnomad_AF_hom": "0.000000",
                "Gnomad_AF_het": "0.000035",
                "HelixMTdb_AF_hom": "0.000005",
                "HelixMTdb_AF_het": "0.000041",
                "dbSNP_156": "rs118192098",
                "VCF_Filter": "PASS",
                "profile": "pathogenic_trna",
            },
            {
                "Start": 1555,
                "Ref": "A",
                "Alt": "G",
                "HeteroplasmyLevels": "0.996",
                "Molecule_type": "rRNA",
                "Gene_symbol": "MT-RNR1",
                "Extended_annotation": "12S rRNA aminoglycoside-induced nonsyndromic deafness variant",
                "Functional_effect_general": "rRNA pathogenic",
                "MITOMAP_Disease_Clinical_info": "DEAF (Aminoglycoside-induced sensorineural hearing loss)",
                "MITOMAP_Disease_Status": "Cfrm",
                "MITOMAP_General_GenBank_Curated_refs": "PMID:8324593;PMID:15726497",
                "Clinvar_CLNSIG": "Pathogenic",
                "Clinvar_CLNDN": "Aminoglycoside-induced_deafness",
                "Gnomad_AF_hom": "0.001120",
                "Gnomad_AF_het": "0.000089",
                "HelixMTdb_AF_hom": "0.001040",
                "HelixMTdb_AF_het": "0.000077",
                "dbSNP_156": "rs267606617",
                "VCF_Filter": "PASS",
                "profile": "pathogenic_trna",
            },
        ],
    },
    {
        "haplogroup": "K1a4a1",
        "quality": 0.958,
        "range": "1-16569",
        "missing_mutations": "16224C",
        "global_private_mutations": "3460A 8993G",
        "contamination_status": "NO",
        "contamination_level": 0.006,
        "extra_variants": [
            {
                "Start": 3460,
                "Ref": "G",
                "Alt": "A",
                "HeteroplasmyLevels": "0.978",
                "Molecule_type": "Protein-coding",
                "Gene_symbol": "MT-ND1",
                "Extended_annotation": "Primary LHON missense mutation p.A52T in Complex I subunit ND1",
                "AA_ref": "A",
                "AA_alt": "T",
                "AA_pos": "52",
                "Functional_effect_general": "Nonsynonymous",
                "MITOMAP_Disease_Clinical_info": "LHON (Leber Hereditary Optic Neuropathy)",
                "MITOMAP_Disease_Status": "Cfrm",
                "MITOMAP_General_GenBank_Curated_refs": "PMID:1677313;PMID:2001598",
                "Clinvar_CLNSIG": "Pathogenic",
                "Clinvar_CLNDN": "Leber_hereditary_optic_neuropathy",
                "Gnomad_AF_hom": "0.000018",
                "Gnomad_AF_het": "0.000018",
                "HelixMTdb_AF_hom": "0.000015",
                "HelixMTdb_AF_het": "0.000020",
                "dbSNP_156": "rs199476112",
                "VCF_Filter": "PASS",
                "profile": "pathogenic_coding",
            },
            {
                "Start": 8993,
                "Ref": "T",
                "Alt": "G",
                "HeteroplasmyLevels": "0.512",
                "Molecule_type": "Protein-coding",
                "Gene_symbol": "MT-ATP6",
                "Extended_annotation": "Pathogenic missense mutation p.L156R in ATP synthase subunit 6",
                "AA_ref": "L",
                "AA_alt": "R",
                "AA_pos": "156",
                "Functional_effect_general": "Nonsynonymous",
                "MITOMAP_Disease_Clinical_info": "NARP / Maternally Inherited Leigh Syndrome",
                "MITOMAP_Disease_Status": "Cfrm",
                "MITOMAP_General_GenBank_Curated_refs": "PMID:2315457;PMID:1553872",
                "Clinvar_CLNSIG": "Pathogenic",
                "Clinvar_CLNDN": "Neuropathy_ataxia_and_retinitis_pigmentosa|Leigh_syndrome",
                "Gnomad_AF_hom": "0.000000",
                "Gnomad_AF_het": "0.000018",
                "HelixMTdb_AF_hom": "0.000000",
                "HelixMTdb_AF_het": "0.000015",
                "dbSNP_156": "rs199476133",
                "VCF_Filter": "PASS",
                "profile": "pathogenic_coding",
            },
        ],
    },
    {
        "haplogroup": "M7b1a1",
        "quality": 0.941,
        "range": "1-16569",
        "missing_mutations": "489C",
        "global_private_mutations": "14484C",
        "contamination_status": "NO",
        "contamination_level": 0.008,
        "extra_variants": [
            {
                "Start": 14484,
                "Ref": "T",
                "Alt": "C",
                "HeteroplasmyLevels": "0.864",
                "Molecule_type": "Protein-coding",
                "Gene_symbol": "MT-ND6",
                "Extended_annotation": "Primary LHON missense mutation p.M64V in Complex I subunit ND6",
                "AA_ref": "M",
                "AA_alt": "V",
                "AA_pos": "64",
                "Functional_effect_general": "Nonsynonymous",
                "MITOMAP_Disease_Clinical_info": "LHON (Leber Hereditary Optic Neuropathy)",
                "MITOMAP_Disease_Status": "Cfrm",
                "MITOMAP_General_GenBank_Curated_refs": "PMID:1350763;PMID:8447320",
                "Clinvar_CLNSIG": "Pathogenic",
                "Clinvar_CLNDN": "Leber_hereditary_optic_neuropathy",
                "Gnomad_AF_hom": "0.000071",
                "Gnomad_AF_het": "0.000035",
                "HelixMTdb_AF_hom": "0.000061",
                "HelixMTdb_AF_het": "0.000041",
                "dbSNP_156": "rs199476104",
                "VCF_Filter": "PASS",
                "profile": "pathogenic_coding",
            },
            {
                "Start": 10398,
                "Ref": "A",
                "Alt": "G",
                "HeteroplasmyLevels": "0.992",
                "Molecule_type": "Protein-coding",
                "Gene_symbol": "MT-ND3",
                "Extended_annotation": "Common missense polymorphism p.T114A in MT-ND3",
                "AA_ref": "T",
                "AA_alt": "A",
                "AA_pos": "114",
                "Functional_effect_general": "Nonsynonymous",
                "MITOMAP_Disease_Clinical_info": "Parkinson disease protective / metabolic modifier",
                "MITOMAP_Disease_Status": "Reported",
                "MITOMAP_General_GenBank_Curated_refs": "PMID:12655487",
                "Clinvar_CLNSIG": "Benign",
                "Clinvar_CLNDN": "not_specified",
                "Gnomad_AF_hom": "0.3421",
                "Gnomad_AF_het": "0.0044",
                "HelixMTdb_AF_hom": "0.3389",
                "HelixMTdb_AF_het": "0.0041",
                "dbSNP_156": "rs2853826",
                "VCF_Filter": "PASS",
                "profile": "benign_coding",
            },
        ],
    },
    {
        "haplogroup": "L3e2b",
        "quality": 0.971,
        "range": "1-16569",
        "missing_mutations": "",
        "global_private_mutations": "9176C 15059A",
        "contamination_status": "NO",
        "contamination_level": 0.005,
        "extra_variants": [
            {
                "Start": 9176,
                "Ref": "T",
                "Alt": "C",
                "HeteroplasmyLevels": "0.382",
                "Molecule_type": "Protein-coding",
                "Gene_symbol": "MT-ATP6",
                "Extended_annotation": "Pathogenic missense mutation p.L217P in MT-ATP6 (Leigh syndrome)",
                "AA_ref": "L",
                "AA_alt": "P",
                "AA_pos": "217",
                "Functional_effect_general": "Nonsynonymous",
                "MITOMAP_Disease_Clinical_info": "Familial Bilateral Striatal Necrosis / Leigh Syndrome",
                "MITOMAP_Disease_Status": "Cfrm",
                "MITOMAP_General_GenBank_Curated_refs": "PMID:7898727;PMID:10486320",
                "Clinvar_CLNSIG": "Pathogenic",
                "Clinvar_CLNDN": "Leigh_syndrome",
                "Gnomad_AF_hom": "0.000000",
                "Gnomad_AF_het": "0.000018",
                "HelixMTdb_AF_hom": "0.000000",
                "HelixMTdb_AF_het": "0.000010",
                "dbSNP_156": "rs199476137",
                "VCF_Filter": "PASS",
                "profile": "pathogenic_coding",
            },
            {
                "Start": 15059,
                "Ref": "G",
                "Alt": "A",
                "HeteroplasmyLevels": "0.146",
                "Molecule_type": "Protein-coding",
                "Gene_symbol": "MT-CYB",
                "Extended_annotation": "Low-frequency heteroplasmic variant in Cytochrome b",
                "AA_ref": "G",
                "AA_alt": "S",
                "AA_pos": "105",
                "Functional_effect_general": "Nonsynonymous",
                "MITOMAP_Disease_Clinical_info": "Mitochondrial myopathy / exercise intolerance",
                "MITOMAP_Disease_Status": "Reported",
                "MITOMAP_General_GenBank_Curated_refs": "PMID:10508508",
                "Clinvar_CLNSIG": "Uncertain_significance",
                "Clinvar_CLNDN": "Mitochondrial_complex_III_deficiency",
                "Gnomad_AF_hom": "0.000000",
                "Gnomad_AF_het": "0.000035",
                "HelixMTdb_AF_hom": "0.000000",
                "HelixMTdb_AF_het": "0.000025",
                "dbSNP_156": "rs199476141",
                "VCF_Filter": "weak_evidence",
                "profile": "uncertain_coding",
            },
        ],
    },
]

_PREDICTOR_PRESETS: dict[str, dict[str, str]] = {
    "pathogenic_coding": {
        "PolyPhen2": "probably damaging",
        "PolyPhen2_score": "0.996",
        "SIFT": "deleterious",
        "SIFT_score": "0.001",
        "SIFT4G": "deleterious",
        "SIFT4G_score": "0.002",
        "VEST": "pathogenic",
        "VEST_pvalue": "0.004",
        "Mitoclass1": "damaging",
        "SNPDryad": "deleterious",
        "SNPDryad_score": "0.94",
        "MutationTaster": "disease_causing",
        "MutationTaster_score": "0.999",
        "FATHMM": "damaging",
        "FATHMM_score": "-4.12",
        "AlphaMissense": "pathogenic",
        "AlphaMissense_score": "0.962",
        "PROVEAN": "deleterious",
        "PROVEAN_score": "-6.45",
        "MutationAssessor": "high",
        "MutationAssessor_score": "3.85",
        "MLC": "pathogenic",
        "MLC_score": "0.91",
        "PANTHER": "probably damaging",
        "PANTHER_score": "0.89",
        "PhD_SNP": "disease",
        "PhD_SNP_score": "0.88",
        "APOGEE1": "pathogenic",
        "APOGEE1_score": "0.84",
        "APOGEE2": "pathogenic",
        "APOGEE2_score": "0.92",
        "CAROL": "deleterious",
        "CAROL_score": "0.98",
        "MtoolBox": "disease",
        "MtoolBox_DS": "0.87",
        "DEOGEN2": "deleterious",
        "DEOGEN2_score": "0.86",
        "CADD": "pathogenic",
        "CADD_phred_score": "26.4",
        "Condel": "deleterious",
        "Condel_score": "0.82",
        "EFIN_SP": "damaging",
        "EFIN_SP_score": "0.91",
        "EFIN_HD": "damaging",
        "EFIN_HD_score": "0.89",
        "COVEC_WMV": "deleterious",
        "COVEC_WMV_score": "0.78",
        "Meta_SNP": "disease",
        "Meta_SNP_score": "0.83",
        "CHASM": "driver",
        "CHASM_pvalue": "0.012",
        "SIFT_transf": "deleterious",
        "SIFT_transf_score": "0.005",
        "PolyPhen2_transf": "probably damaging",
        "PolyPhen2_transf_score": "0.981",
        "MutationAssessor_transf": "high",
        "MutationAssessor_transf_score": "3.60",
    },
    "pathogenic_trna": {
        "Mitoclass1": "damaging",
        "MLC": "pathogenic",
        "MLC_score": "0.95",
        "APOGEE2": "likely pathogenic",
        "APOGEE2_score": "0.81",
        "CADD": "pathogenic",
        "CADD_phred_score": "22.8",
        "MtoolBox": "disease",
        "MtoolBox_DS": "0.79",
        "MutationTaster": "disease_causing",
        "MutationTaster_score": "0.99",
    },
    "uncertain_coding": {
        "PolyPhen2": "possibly damaging",
        "PolyPhen2_score": "0.612",
        "SIFT": "tolerated",
        "SIFT_score": "0.140",
        "SIFT4G": "tolerated",
        "SIFT4G_score": "0.190",
        "VEST": "vus",
        "VEST_pvalue": "0.240",
        "Mitoclass1": "neutral",
        "SNPDryad": "vus",
        "SNPDryad_score": "0.52",
        "MutationTaster": "polymorphism",
        "MutationTaster_score": "0.41",
        "FATHMM": "tolerated",
        "FATHMM_score": "-0.85",
        "AlphaMissense": "ambiguous",
        "AlphaMissense_score": "0.471",
        "PROVEAN": "neutral",
        "PROVEAN_score": "-1.62",
        "MutationAssessor": "medium",
        "MutationAssessor_score": "2.15",
        "MLC": "vus",
        "MLC_score": "0.48",
        "PANTHER": "possibly damaging",
        "PANTHER_score": "0.54",
        "PhD_SNP": "neutral",
        "PhD_SNP_score": "0.39",
        "APOGEE1": "neutral",
        "APOGEE1_score": "0.32",
        "APOGEE2": "vus",
        "APOGEE2_score": "0.46",
        "CAROL": "neutral",
        "CAROL_score": "0.44",
        "MtoolBox": "neutral",
        "MtoolBox_DS": "0.35",
        "DEOGEN2": "tolerated",
        "DEOGEN2_score": "0.38",
        "CADD": "vus",
        "CADD_phred_score": "15.2",
        "Condel": "neutral",
        "Condel_score": "0.41",
        "EFIN_SP": "neutral",
        "EFIN_SP_score": "0.37",
        "EFIN_HD": "neutral",
        "EFIN_HD_score": "0.35",
        "COVEC_WMV": "neutral",
        "COVEC_WMV_score": "0.29",
        "Meta_SNP": "neutral",
        "Meta_SNP_score": "0.42",
        "CHASM": "passenger",
        "CHASM_pvalue": "0.420",
        "SIFT_transf": "tolerated",
        "SIFT_transf_score": "0.21",
        "PolyPhen2_transf": "possibly damaging",
        "PolyPhen2_transf_score": "0.58",
        "MutationAssessor_transf": "low",
        "MutationAssessor_transf_score": "1.25",
    },
    "benign_coding": {
        "PolyPhen2": "benign",
        "PolyPhen2_score": "0.014",
        "SIFT": "tolerated",
        "SIFT_score": "0.680",
        "SIFT4G": "tolerated",
        "SIFT4G_score": "0.740",
        "VEST": "benign",
        "VEST_pvalue": "0.812",
        "Mitoclass1": "neutral",
        "SNPDryad": "neutral",
        "SNPDryad_score": "0.11",
        "MutationTaster": "polymorphism",
        "MutationTaster_score": "0.08",
        "FATHMM": "tolerated",
        "FATHMM_score": "1.25",
        "AlphaMissense": "benign",
        "AlphaMissense_score": "0.064",
        "PROVEAN": "neutral",
        "PROVEAN_score": "-0.34",
        "MutationAssessor": "neutral",
        "MutationAssessor_score": "0.35",
        "MLC": "benign",
        "MLC_score": "0.09",
        "PANTHER": "benign",
        "PANTHER_score": "0.12",
        "PhD_SNP": "neutral",
        "PhD_SNP_score": "0.15",
        "APOGEE1": "neutral",
        "APOGEE1_score": "0.11",
        "APOGEE2": "benign",
        "APOGEE2_score": "0.08",
        "CAROL": "neutral",
        "CAROL_score": "0.09",
        "MtoolBox": "neutral",
        "MtoolBox_DS": "0.10",
        "DEOGEN2": "tolerated",
        "DEOGEN2_score": "0.07",
        "CADD": "benign",
        "CADD_phred_score": "4.2",
        "Condel": "neutral",
        "Condel_score": "0.12",
        "EFIN_SP": "neutral",
        "EFIN_SP_score": "0.08",
        "EFIN_HD": "neutral",
        "EFIN_HD_score": "0.07",
        "COVEC_WMV": "neutral",
        "COVEC_WMV_score": "0.09",
        "Meta_SNP": "neutral",
        "Meta_SNP_score": "0.11",
        "CHASM": "passenger",
        "CHASM_pvalue": "0.890",
        "SIFT_transf": "tolerated",
        "SIFT_transf_score": "0.72",
        "PolyPhen2_transf": "benign",
        "PolyPhen2_transf_score": "0.02",
        "MutationAssessor_transf": "neutral",
        "MutationAssessor_transf_score": "0.28",
    },
    "benign_noncoding": {},
}


def _safe_filename(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", name.strip())
    return cleaned.strip("._") or "MitoGEx"


def _build_mitimpact_row(variant: dict[str, Any], sample_name: str) -> list[str]:
    row = {col: "." for col in MITIMPACT_COLUMNS}
    pos = int(variant["Start"])
    ref = str(variant["Ref"])
    alt = str(variant["Alt"])
    af = str(variant.get("HeteroplasmyLevels", "0.990"))
    vcf_filter = str(variant.get("VCF_Filter", "PASS"))

    row["Chr"] = "chrM"
    row["Start"] = str(pos)
    row["End"] = str(pos + max(0, len(ref) - 1))
    row["Ref"] = ref
    row["Alt"] = alt
    row["HeteroplasmyLevels"] = af
    row["VCF_Filter"] = vcf_filter

    preset_key = variant.get("profile", "benign_noncoding")
    for pred_col, pred_val in _PREDICTOR_PRESETS.get(preset_key, {}).items():
        if pred_col in row:
            row[pred_col] = pred_val

    for key, value in variant.items():
        if key in row and value is not None:
            row[key] = str(value)

    row["Otherinfo1"] = "chrM"
    row["Otherinfo2"] = str(pos)
    row["Otherinfo3"] = "."
    row["Otherinfo4"] = ref
    row["Otherinfo5"] = alt
    row["Otherinfo6"] = "."
    row["Otherinfo8"] = f"DP=420;AF={af}"
    row["Otherinfo9"] = "GT:AD:AF:DP"
    row["Otherinfo10"] = f"0/1:12,408:{af}:420"

    return [row[col] for col in MITIMPACT_COLUMNS]


def _render_standalone_html(title: str, subtitle: str, metrics: list[tuple[str, str]], table_headers: list[str], table_rows: list[list[str]]) -> str:
    metric_cards = "".join(
        f'<div class="card"><div class="label">{escape(label)}</div><div class="value">{escape(val)}</div></div>'
        for label, val in metrics
    )
    th_html = "".join(f"<th>{escape(h)}</th>" for h in table_headers)
    tr_html = "".join(
        "<tr>" + "".join(f"<td>{escape(cell)}</td>" for cell in row) + "</tr>"
        for row in table_rows
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{escape(title)}</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; padding: 20px 24px; font-family: 'Fira Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; color: #14245C; background: #FFFFFF; }}
  h1 {{ margin: 0 0 4px 0; font-size: 20px; font-weight: 700; color: #14245C; }}
  .subtitle {{ margin: 0 0 18px 0; font-size: 13px; color: #5A668A; }}
  .cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 12px; margin-bottom: 20px; }}
  .card {{ border: 1px solid #DDE4F5; border-radius: 8px; padding: 12px 14px; background: #F8FAFF; }}
  .label {{ font-size: 11px; text-transform: uppercase; letter-spacing: 0.04em; color: #5A668A; margin-bottom: 4px; }}
  .value {{ font-size: 18px; font-weight: 700; color: #14245C; font-variant-numeric: tabular-nums; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; font-variant-numeric: tabular-nums; }}
  th {{ text-align: left; background: #EDF1FD; color: #14245C; padding: 9px 12px; border-bottom: 1px solid #DDE4F5; font-weight: 600; }}
  td {{ padding: 8px 12px; border-bottom: 1px solid #EDF1FD; color: #3A4668; }}
  tr:hover td {{ background: #F8FAFF; }}
  .badge {{ display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 600; background: #E6F4EE; color: #0B6B4F; }}
</style>
</head>
<body>
  <h1>{escape(title)}</h1>
  <p class="subtitle">{escape(subtitle)}</p>
  <div class="cards">{metric_cards}</div>
  <table>
    <thead><tr>{th_html}</tr></thead>
    <tbody>{tr_html}</tbody>
  </table>
</body>
</html>
"""


def _build_newick_tree(sample_names: list[str]) -> str:
    """Build a deterministic, valid Newick tree with branch lengths & bootstrap supports for >=3 samples."""
    if len(sample_names) < 3:
        return ""
    if len(sample_names) == 3:
        a, b, c = sample_names
        return f"(({a}:0.00142,{b}:0.00185)96:0.00210,{c}:0.00340);"

    # Build a balanced rooted binary clade structure with authentic mtDNA branch lengths
    def build_subtree(nodes: list[str], depth: int = 0) -> str:
        if len(nodes) == 1:
            idx = sample_names.index(nodes[0])
            length = 0.00110 + (idx % 5) * 0.00037
            return f"{nodes[0]}:{length:.5f}"
        mid = len(nodes) // 2
        left = build_subtree(nodes[:mid], depth + 1)
        right = build_subtree(nodes[mid:], depth + 1)
        bootstrap = max(78, 99 - (depth * 4 + len(nodes)) % 15)
        branch = 0.00160 + (depth * 0.00045)
        if depth == 0:
            return f"({left},{right});"
        return f"({left},{right}){bootstrap}:{branch:.5f}"

    return build_subtree(list(sample_names), 0)


def _synthetic_mt_sequence(sample_idx: int) -> str:
    """Generate a compact deterministic consensus sequence snippet for mock FASTA files."""
    base_seq = "GATCACAGGTCTATCACCCTATTAACCACTCACGGGAGCTCTCCATGCATTTGGTATTTTCGTCTGGGGGGTGTGCACGCGATAGCATTGCGAGACGCTG"
    mutated = list(base_seq * 4)
    bases = "ACGT"
    for offset in (12, 48, 95, 160, 240, 310):
        pos = (offset + sample_idx * 7) % len(mutated)
        mutated[pos] = bases[(bases.index(mutated[pos]) + sample_idx + 1) % 4]
    seq = "".join(mutated)
    return "\n".join(seq[i : i + 80] for i in range(0, len(seq), 80))


def generate_demo_results(
    results_dir: Path,
    logs_dir: Path,
    project_name: str = "Demo Cohort",
    samples: list[str] | None = None,
    *,
    input_type: str = "fastq",
    enabled_steps: set[str] | None = None,
    qc_tool: str = "both",
    write_log: bool = True,
) -> None:
    """Generate a complete, realistic human mtDNA Results/ and Logs/ directory tree.

    When `enabled_steps` is None (default, used for Demo Cohort seeding), every standard
    report and analysis output is generated so all UI views work immediately.
    """
    results_dir = Path(results_dir)
    logs_dir = Path(logs_dir)
    results_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)

    sample_list = [s.strip() for s in (samples or DEFAULT_DEMO_SAMPLES) if s and s.strip()]
    if not sample_list:
        sample_list = list(DEFAULT_DEMO_SAMPLES)

    all_steps = {
        "qc",
        "alignment",
        "sort_markdup",
        "alignment_quality",
        "variant_calling",
        "annotation",
        "haplogroups",
        "phylogenetic_tree",
        "contamination",
    }
    active = all_steps if enabled_steps is None else set(enabled_steps)
    is_bam = (input_type or "fastq").strip().lower() == "bam"

    # 1. Read QC HTML reports (FASTQ only)
    if "qc" in active and not is_bam:
        generate_fastp = qc_tool in ("fastp", "both")
        generate_fastqc = qc_tool in ("fastqc", "both")
        multiqc_rows: list[list[str]] = []

        for idx, sample in enumerate(sample_list):
            total_reads = 248_000 + idx * 14_350
            q30_pct = 94.2 + (idx % 4) * 0.6
            gc_pct = 44.3 + (idx % 3) * 0.2
            dup_pct = 6.4 + (idx % 5) * 0.7
            multiqc_rows.append(
                [
                    sample,
                    f"{total_reads:,}",
                    f"{q30_pct:.1f}%",
                    f"{gc_pct:.1f}%",
                    f"{dup_pct:.1f}%",
                    "PASS",
                ]
            )

            if generate_fastp:
                fastp_sample_dir = results_dir / "Fastp" / sample
                fastp_sample_dir.mkdir(parents=True, exist_ok=True)
                fastp_html = _render_standalone_html(
                    f"fastp Quality Report — {sample}",
                    f"Project: {project_name} · Paired-end mtDNA read filtering summary",
                    [
                        ("Total Reads (Before)", f"{total_reads:,}"),
                        ("Reads Passed Filter", f"{int(total_reads * 0.978):,} (97.8%)"),
                        ("Q30 Bases", f"{q30_pct:.1f}%"),
                        ("GC Content", f"{gc_pct:.1f}%"),
                    ],
                    ["Metric", "Before Filtering", "After Filtering"],
                    [
                        ["Total Reads", f"{total_reads:,}", f"{int(total_reads * 0.978):,}"],
                        ["Total Bases", f"{total_reads * 150:,}", f"{int(total_reads * 0.978 * 148):,}"],
                        ["Q20 Rate", "97.6%", "98.9%"],
                        ["Q30 Rate", f"{q30_pct:.1f}%", f"{min(99.2, q30_pct + 1.4):.1f}%"],
                        ["Mean Read Length", "150 bp", "148 bp"],
                        ["Duplication Rate", f"{dup_pct:.1f}%", f"{max(2.1, dup_pct - 1.2):.1f}%"],
                    ],
                )
                (fastp_sample_dir / f"{sample}.html").write_text(fastp_html, encoding="utf-8")
                (fastp_sample_dir / f"{sample}.json").write_text(
                    json.dumps(
                        {
                            "summary": {
                                "before_filtering": {"total_reads": total_reads, "q30_rate": round(q30_pct / 100, 4)},
                                "after_filtering": {"total_reads": int(total_reads * 0.978), "q30_rate": round(min(0.992, (q30_pct + 1.4) / 100), 4)},
                            }
                        },
                        indent=2,
                    ),
                    encoding="utf-8",
                )

            if generate_fastqc:
                fastqc_sample_dir = results_dir / "FastQC" / sample
                fastqc_sample_dir.mkdir(parents=True, exist_ok=True)
                for strand_num, strand_label in (("1", "Forward (R1)"), ("2", "Reverse (R2)")):
                    fqc_html = _render_standalone_html(
                        f"FastQC {strand_label} — {sample}",
                        f"Project: {project_name} · File: {sample}_{strand_num}.fastq.gz",
                        [
                            ("Total Sequences", f"{total_reads // 2:,}"),
                            ("Sequence Length", "150 bp"),
                            ("%GC", f"{gc_pct:.1f}%"),
                            ("Per-Base Quality", "PASS (Mean Q36)"),
                        ],
                        ["FastQC Module", "Status", "Summary"],
                        [
                            ["Basic Statistics", "PASS", f"{total_reads // 2:,} sequences, 0 flagged poor quality"],
                            ["Per base sequence quality", "PASS", "Median Phred >= 35 across all cycles"],
                            ["Per sequence quality scores", "PASS", "Peak mean Phred quality at 36"],
                            ["Per base sequence content", "PASS", "Balanced mitochondrial AT/GC base profile"],
                            ["Sequence Length Distribution", "PASS", "Uniform 150 bp paired-end reads"],
                            ["Adapter Content", "PASS", "< 0.4% Illumina Universal Adapter detected"],
                        ],
                    )
                    (fastqc_sample_dir / f"{sample}_{strand_num}_fastqc.html").write_text(
                        fqc_html, encoding="utf-8"
                    )

        multiqc_dir = results_dir / "MultiQC"
        multiqc_dir.mkdir(parents=True, exist_ok=True)
        multiqc_html = _render_standalone_html(
            f"MultiQC Summary — {project_name}",
            f"Aggregated read quality control across {len(sample_list)} sample(s) · Reference: GRCh38 (rCRS)",
            [
                ("Samples Analyzed", str(len(sample_list))),
                ("Mean Q30 Rate", "95.1%"),
                ("Mean GC Content", "44.5%"),
                ("Overall Status", "All PASS"),
            ],
            ["Sample", "Total Reads", "Q30 Rate", "GC %", "Duplicates", "Status"],
            multiqc_rows,
        )
        (multiqc_dir / "multiqc_report.html").write_text(multiqc_html, encoding="utf-8")

    # 2. Alignment quality (Qualimap 2 + Multi-Sample BAM QC)
    if "alignment_quality" in active:
        multisample_rows: list[list[str]] = []
        for idx, sample in enumerate(sample_list):
            mean_cov = 412.5 + idx * 38.4
            mapped_pct = 99.1 + (idx % 3) * 0.2
            mean_mapq = 58.6 + (idx % 4) * 0.3
            qualimap_dir = results_dir / "AlignmentQuality" / sample
            qualimap_dir.mkdir(parents=True, exist_ok=True)
            qmap_html = _render_standalone_html(
                f"Qualimap 2 BAM QC — {sample}",
                f"Project: {project_name} · Reference: chrM (rCRS, 16,569 bp)",
                [
                    ("Mean Coverage", f"{mean_cov:.1f}x"),
                    ("Mapped Reads", f"{mapped_pct:.2f}%"),
                    ("Mean Mapping Quality", f"{mean_mapq:.1f}"),
                    ("Breadth >= 50x", "100.0%"),
                ],
                ["Chromosome", "Length (bp)", "Mapped Bases", "Mean Coverage", "Std Dev"],
                [
                    ["chrM (rCRS)", "16,569", f"{int(mean_cov * 16569):,}", f"{mean_cov:.1f}x", f"{mean_cov * 0.14:.1f}x"],
                ],
            )
            (qualimap_dir / "qualimapReport.html").write_text(qmap_html, encoding="utf-8")
            multisample_rows.append(
                [sample, f"{mean_cov:.1f}x", f"{mapped_pct:.2f}%", f"{mean_mapq:.1f}", "100.0%"]
            )

        if len(sample_list) >= 2:
            ms_dir = results_dir / "MultiSample_QC"
            ms_dir.mkdir(parents=True, exist_ok=True)
            ms_html = _render_standalone_html(
                f"Qualimap 2 Multi-Sample BAM QC — {project_name}",
                f"Comparative mitochondrial alignment metrics across {len(sample_list)} samples",
                [
                    ("Samples Compared", str(len(sample_list))),
                    ("Cohort Mean Coverage", f"{412.5 + (len(sample_list) - 1) * 19.2:.1f}x"),
                    ("Min Breadth >= 50x", "100.0%"),
                    ("Reference", "GRCh38 chrM (rCRS)"),
                ],
                ["Sample", "Mean Coverage", "Mapped %", "Mean MAPQ", "Breadth >= 50x"],
                multisample_rows,
            )
            (ms_dir / "multisampleBamQcReport.html").write_text(ms_html, encoding="utf-8")

    # 3. Variant calling (VCF) + Annotation (MitImpact 3.1.3 TSV) + Contamination + Haplogroups
    vcf_dir = results_dir / "Main_analysis_pipeline_output" / "VCF"
    stats_dir = results_dir / "Main_analysis_pipeline_output" / "Statistics"
    annovar_dir = results_dir / "ANNOVAR"
    haplo_dir = results_dir / "Haplogroup"

    if "variant_calling" in active:
        vcf_dir.mkdir(parents=True, exist_ok=True)
        stats_dir.mkdir(parents=True, exist_ok=True)
    if "annotation" in active:
        annovar_dir.mkdir(parents=True, exist_ok=True)
    if "haplogroups" in active:
        haplo_dir.mkdir(parents=True, exist_ok=True)

    for idx, sample in enumerate(sample_list):
        profile = _SAMPLE_PROFILES[idx % len(_SAMPLE_PROFILES)]
        variants = sorted(
            [*_BASE_POLYMORPHISMS, *profile["extra_variants"]],
            key=lambda item: int(item["Start"]),
        )

        if "variant_calling" in active:
            vcf_lines = [
                "##fileformat=VCFv4.2",
                "##contig=<ID=chrM,length=16569>",
                '##FORMAT=<ID=GT,Number=1,Type=String,Description="Genotype">',
                '##FORMAT=<ID=AD,Number=R,Type=Integer,Description="Allelic depths">',
                '##FORMAT=<ID=AF,Number=A,Type=Float,Description="Allele fraction">',
                '##FORMAT=<ID=DP,Number=1,Type=Integer,Description="Read depth">',
                f"#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\t{sample}",
            ]
            for v in variants:
                af = v.get("HeteroplasmyLevels", "0.990")
                flt = v.get("VCF_Filter", "PASS")
                vcf_lines.append(
                    f"chrM\t{v['Start']}\t.\t{v['Ref']}\t{v['Alt']}\t.\t{flt}\tDP=420\tGT:AD:AF:DP\t0/1:12,408:{af}:420"
                )
            (vcf_dir / f"{sample}.sort.final.split.vcf").write_text(
                "\n".join(vcf_lines) + "\n", encoding="utf-8"
            )
            (stats_dir / f"{sample}_metrics.txt").write_text(
                "GENOME_TERRITORY\tMEAN_COVERAGE\tPCT_EXC_DUPE\n16569\t435.2\t0.041\n",
                encoding="utf-8",
            )

        if "contamination" in active:
            stats_dir.mkdir(parents=True, exist_ok=True)
            contam_lines = [
                '"Sample"\t"Contamination Status"\t"Contamination Level"\t"Distance"\t"Sample Coverage"\t"Overall Contamination Status"\t"Major Haplogroup"\t"Minor Haplogroup"',
                f'"{sample}"\t"{profile["contamination_status"]}"\t"{profile["contamination_level"]:.3f}"\t"0"\t"435"\t"{profile["contamination_status"]}"\t"{profile["haplogroup"]}"\t"ND"',
            ]
            (stats_dir / f"{sample}.contamination_metrics.txt").write_text(
                "\n".join(contam_lines) + "\n", encoding="utf-8"
            )

        if "annotation" in active:
            tsv_lines = ["\t".join(MITIMPACT_COLUMNS)]
            for v in variants:
                tsv_lines.append("\t".join(_build_mitimpact_row(v, sample)))
            (annovar_dir / f"{sample}.hg38_multianno_clean.txt").write_text(
                "\n".join(tsv_lines) + "\n", encoding="utf-8"
            )

        if "haplogroups" in active:
            hg = profile["haplogroup"]
            qual = profile["quality"]
            hg_range = profile["range"]
            missing = profile["missing_mutations"]
            priv = profile["global_private_mutations"]
            found_polys = " ".join(f"{v['Start']}{v['Alt']}" for v in variants)

            hap_txt = (
                '"SampleID"\t"Haplogroup"\t"Rank"\t"Quality"\t"Range"\t"Not_Found_Polys"\t"Found_Polys"\t"Remaining_Polys"\t"AAC_In_Remainings"\t"Input_Sample"\n'
                f'"{sample}"\t"{hg}"\t"1"\t"{qual:.4f}"\t"{hg_range}"\t"{missing}"\t"{found_polys}"\t"{priv}"\t""\t"{found_polys}"\n'
            )
            (haplo_dir / f"{sample}.txt").write_text(hap_txt, encoding="utf-8")

            qc_txt = (
                '"SampleID"\t"Haplogroup"\t"Quality"\t"Coverage"\t"Missing_Mutations"\t"Global_Private_Mutations"\t"Messages"\n'
                f'"{sample}"\t"{hg}"\t"{qual:.4f}"\t"{hg_range}"\t"{missing}"\t"{priv}"\t"OK"\n'
            )
            (haplo_dir / f"{sample}.qc.txt").write_text(qc_txt, encoding="utf-8")

            fasta_content = f">{sample}\n{_synthetic_mt_sequence(idx)}\n"
            (haplo_dir / f"{sample}.fasta").write_text(fasta_content, encoding="utf-8")

    # 4. Phylogenetic tree (IQ-TREE 2, only when >=3 samples)
    if "phylogenetic_tree" in active and len(sample_list) >= 3:
        phylo_dir = results_dir / "Phylogenetic"
        phylo_dir.mkdir(parents=True, exist_ok=True)
        safe_proj = _safe_filename(project_name)
        combined_fasta = "\n".join(
            f">{sample}\n{_synthetic_mt_sequence(idx)}"
            for idx, sample in enumerate(sample_list)
        )
        (phylo_dir / f"{safe_proj}.fasta").write_text(combined_fasta + "\n", encoding="utf-8")
        newick = _build_newick_tree(sample_list)
        (phylo_dir / f"{safe_proj}.fasta.contree").write_text(newick + "\n", encoding="utf-8")

    # 5. Summary pipeline log
    if write_log:
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        log_path = logs_dir / "pipeline.log"
        log_lines = [
            f"[{now}] [INFO] MitoGEx pipeline results initialized for project '{project_name}'",
            f"[{now}] [INFO] Reference genome: GRCh38 (rCRS, 16,569 bp)",
            f"[{now}] [INFO] Samples ({len(sample_list)}): {', '.join(sample_list)}",
            f"[{now}] [INFO] Variant annotation: MitImpact 3.1.3 + MITOMAP + ClinVar + gnomAD + HelixMTdb",
            f"[{now}] [INFO] Haplogroup classification: Haplogrep 3 (phylotree-fu-rcrs@1.2)",
            f"[{now}] [INFO] Pipeline completed successfully.",
        ]
        log_path.write_text("\n".join(log_lines) + "\n", encoding="utf-8")
