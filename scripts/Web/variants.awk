# Reads <sample>.hg38_multianno_clean.txt and writes, by mode:
#   rows  the variant table rows
#   json  the same variants with every predictor call, for the detail view
#   index <variants> <variants MITOMAP marks as confirmed> <[position, has disease record] pairs>
# Works with gawk and mawk. Splitting on single tabs keeps empty fields in place.

function names_list() {
    return \
        "Chr Start End Ref Alt HeteroplasmyLevels Molecule_type Gene_symbol Extended_annotation Gene_position " \
        "Gene_start Gene_end Gene_strand Codon_substitution AA_ref AA_alt AA_pos Functional_effect_general " \
        "Functional_effect_detailed OMIM_id HGVS HGNC_id Respiratory_Chain_complex Ensembl_protein_id " \
        "Ensembl_transcript_id Ensembl_gene_id Uniprot_id Uniprot_name NCBI_gene_id NCBI_protein_id PolyPhen2 " \
        "PolyPhen2_score SIFT SIFT_score SIFT4G SIFT4G_score VEST_pvalue VEST VEST_FDR Mitoclass1 SNPDryad_score " \
        "SNPDryad MitoTip_count MutationTaster_score MutationTaster_converted_rankscore MutationTaster " \
        "MutationTaster_model MutationTaster_AAE FATHMM_score FATHMM_converted_rankscore FATHMM AlphaMissense_score " \
        "AlphaMissense CADD_score CADD_phred_score CADD PROVEAN_score PROVEAN MutationAssessor MutationAssessor_score " \
        "EFIN_SP_score EFIN_SP EFIN_HD_score EFIN_HD MLC MLC_score PANTHER PANTHER_score PhD_SNP PhD_SNP_score " \
        "APOGEE1_score APOGEE1 APOGEE2_score APOGEE2_probability APOGEE2 CAROL_score CAROL Condel_score Condel " \
        "COVEC_WMV_score COVEC_WMV MtoolBox_DS MtoolBox DEOGEN2_score DEOGEN2_rankscore DEOGEN2 Meta_SNP " \
        "Meta_SNP_score PhastCons_100V PhyloP_100V PhyloP_470Way PhastCons_470Way Clinvar_id Clinvar_ALLELEID " \
        "Clinvar_CLNDISDB Clinvar_CLNDN Clinvar_CLNSIG MITOMAP_Disease_Hom_Het MITOMAP_Disease_Clinical_info " \
        "MITOMAP_Disease_Status MITOMAP_General_GenBank_Freq MITOMAP_General_GenBank_Seqs " \
        "MITOMAP_General_GenBank_Curated_refs MITOMAP_Variant_Class HelixMTdb_AC_hom HelixMTdb_AF_hom " \
        "HelixMTdb_AC_het HelixMTdb_AF_het HelixMTdb_mean_ARF HelixMTdb_max_ARF ToMMo_54KJPN_AC ToMMo_54KJPN_AF " \
        "ToMMo_54KJPN_AN Gnomad_AN Gnomad_AC_hom Gnomad_AC_het Gnomad_AF_hom Gnomad_AF_het Gnomad_filter GenBank_freq " \
        "hpl_cnt_tot_frq Dloop_genbank_haplogroup_count COSMIC_90_id dbSNP_156 SIFT_transf_score SIFT_transf " \
        "PolyPhen2_transf_score PolyPhen2_transf MutationAssessor_transf_score MutationAssessor_transf CHASM_pvalue " \
        "CHASM_FDR CHASM CPD_Frequency CPD_AA_ref CPD_AA_alt CPD_Aln_pos CPD_RefSeq_protein_id CPD_Species_name " \
        "CPD_Ncbi_taxon_id EVmutation Site_A_InterP Site_B_InterP Covariation_score_InterP Site_A_IntraP " \
        "Site_B_IntraP Covariation_score_IntraP DDG_intra DDG_intra_interface DDG_inter homoplasmy heteroplasmy " \
        "Otherinfo1 Otherinfo2 Otherinfo3 Otherinfo4 Otherinfo5 Otherinfo6 VCF_Filter Otherinfo8 Otherinfo9 " \
        "Otherinfo10 "
}
function html(s) { gsub(/&/, "\\&amp;", s); gsub(/</, "\\&lt;", s); gsub(/>/, "\\&gt;", s); gsub(/"/, "\\&quot;", s); return s }
function json(s,   out, i, c) {
    if (s !~ /[\\"<\001-\037]/) return "\"" s "\""
    out = ""
    for (i = 1; i <= length(s); i++) {
        c = substr(s, i, 1)
        if (c == "\\" || c == "\"") out = out "\\" c
        else if (c == "<") out = out "\\u003c"
        else if (c < " ") out = out " "
        else out = out c
    }
    return "\"" out "\""
}
function blank(s) { return s == "" || s == "." || s == "N/A" }
function f(name) { return $(at[name]) }
function cell(s) { return blank(s) ? "<span class=\"none\">\342\200\223</span>" : html(s) }
function is_number(s) { return s ~ /^[0-9]*\.?[0-9]+([eE][-+]?[0-9]+)?$/ }
function level(s) { return is_number(s) ? sprintf("%.3f", s) : s }
# Long insertions and deletions show their start and length. The detail and the exports have every base.
function bases(s) { return length(s) > 12 ? html(substr(s, 1, 8)) "\342\200\246 <span class=\"quiet\">(" length(s) " bases)</span>" : html(s) }
function ref_count(s,   parts, n, i, c) {
    n = split(s, parts, ";"); c = 0
    for (i = 1; i <= n; i++) { gsub(/^[ \t]+|[ \t]+$/, "", parts[i]); if (parts[i] ~ /^[0-9]+$/) c++ }
    return c
}

BEGIN {
    FS = "\t"
    n = split(names_list(), names, " ")
    for (i = 1; i <= n; i++) at[names[i]] = i
    m = split("Start End Ref Alt Gene_symbol Molecule_type Extended_annotation HeteroplasmyLevels MITOMAP_Disease_Clinical_info MITOMAP_Disease_Status VCF_Filter MITOMAP_General_GenBank_Curated_refs Functional_effect_general" \
        " PolyPhen2 SIFT SIFT4G VEST Mitoclass1 SNPDryad MutationTaster FATHMM AlphaMissense PROVEAN MutationAssessor MLC PANTHER PhD_SNP APOGEE1 APOGEE2 CAROL MtoolBox DEOGEN2 PolyPhen2_transf SIFT_transf MutationAssessor_transf" \
        " CADD Condel EFIN_SP EFIN_HD COVEC_WMV Meta_SNP CHASM", fields, " ")
}
{ sub(/\r$/, "") }
# extract_heteroplasmy.py names these two columns, so trust the header over the fixed order.
NR == 1 { for (i = 1; i <= NF; i++) if ($i == "VCF_Filter" || $i == "HeteroplasmyLevels") at[$i] = i; next }
NF == 0 { next }
{
    row++
    flag = !blank(f("MITOMAP_Disease_Clinical_info"))
}
mode == "index" {
    if (f("MITOMAP_Disease_Status") ~ /^Cfrm/) confirmed++
    pairs = pairs sprintf("%s[%d,%d]", (row > 1 ? "," : ""), f("Start"), flag)
}
mode == "json" {
    printf "%s[", (row > 1 ? ",\n" : "")
    for (i = 1; i <= m; i++) printf "%s%s", (i > 1 ? "," : ""), json(fields[i] == "HeteroplasmyLevels" ? level(f(fields[i])) : f(fields[i]))
    printf "]"
}
mode == "rows" {
    pos = f("Start"); gene = f("Gene_symbol"); het = level(f("HeteroplasmyLevels")); filter = f("VCF_Filter"); refs = ref_count(f("MITOMAP_General_GenBank_Curated_refs"))
    shown_gene = cell(gene)
    if (blank(gene) && (pos <= 576 || pos >= 16024)) shown_gene = "<span class=\"none\">D-loop</span>"
    shown_filter = filter; gsub(/_/, " ", shown_filter); gsub(/;/, ", ", shown_filter)
    printf "<tr data-i=\"%d\" data-pass=\"%d\"%s data-find=\"%s\">", row - 1, filter == "PASS", (flag ? " class=\"flag\"" : ""), \
        html(pos " " f("Ref") ">" f("Alt") " " gene " " (blank(gene) && (pos <= 576 || pos >= 16024) ? "D-loop" : "") " " f("MITOMAP_Disease_Clinical_info") " " f("MITOMAP_Disease_Status") " " shown_filter " " f("Molecule_type"))
    printf "<td><button type=\"button\" class=\"expand\" aria-expanded=\"false\" aria-label=\"Details for position %s\"><svg class=\"icon\" aria-hidden=\"true\"><use href=\"#i-down\"/></svg></button></td>", html(pos)
    printf "<th scope=\"row\" class=\"num\" data-l=\"Position\" data-v=\"%s\">%s</th>", html(pos), html(pos)
    printf "<td data-l=\"Change\" class=\"base\" data-v=\"%s&gt;%s\"><span class=\"sr\">%s to %s</span><span aria-hidden=\"true\">%s<svg class=\"icon\"><use href=\"#i-to\"/></svg>%s</span></td>", html(f("Ref")), html(f("Alt")), bases(f("Ref")), bases(f("Alt")), bases(f("Ref")), bases(f("Alt"))
    printf "<td data-l=\"Gene\" class=\"nowrap\">%s</td>", shown_gene
    if (is_number(het)) printf "<td data-l=\"Heteroplasmy\" data-v=\"%s\"><span class=\"level num\"><i style=\"--v:%s\"></i>%s</span></td>", het, (het > 1 ? 1 : het), het
    else printf "<td data-l=\"Heteroplasmy\" data-v=\"\">%s</td>", cell(het)
    printf "<td data-l=\"MITOMAP disease\" class=\"wide\">%s</td>", cell(f("MITOMAP_Disease_Clinical_info"))
    printf "<td data-l=\"MITOMAP status\">%s</td>", cell(f("MITOMAP_Disease_Status"))
    printf "<td data-l=\"Filter\" class=\"filter\">%s</td>", cell(shown_filter)
    printf "<td data-l=\"References\" class=\"num\" data-v=\"%s\">%s</td></tr>\n", (refs ? refs : ""), (refs ? refs : "<span class=\"none\">\342\200\223</span>")
}
END { if (mode == "index") print row + 0, confirmed + 0, "[" pairs "]" }
