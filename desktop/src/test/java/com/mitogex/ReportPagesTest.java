package com.mitogex;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/** Runs the report scripts on a two-line result and reads the pages they print. */
class ReportPagesTest {
    private static final Path WEB = Path.of("../scripts/Web").toAbsolutePath().normalize();
    @TempDir
    Path root;

    @BeforeEach
    void result() throws IOException {
        String[] columns = columns();
        String[] first = row(columns);
        set(columns, first, "Start", "3243", "End", "3243", "Ref", "A", "Alt", "G", "Gene_symbol", "MT-TL1", "HeteroplasmyLevels", "0.3124",
                "MITOMAP_Disease_Clinical_info", "MELAS <b> & \"more\"", "MITOMAP_Disease_Status", "Cfrm", "VCF_Filter", "PASS",
                "MITOMAP_General_GenBank_Curated_refs", "123; 456;N/A", "SIFT", "deleterious");
        String[] second = row(columns);
        // Empty fields in the middle of a row must not pull later columns to the left.
        set(columns, second, "Start", "73", "End", "73", "Ref", "A", "Alt", "G", "Gene_symbol", "", "Molecule_type", "", "Extended_annotation", "",
                "HeteroplasmyLevels", "1.0", "VCF_Filter", "weak_evidence;strand_bias");
        Path annovar = Files.createDirectories(root.resolve("Results/ANNOVAR"));
        String table = String.join("\t", columns) + "\n" + String.join("\t", first) + "\n" + String.join("\t", second) + "\n";
        Files.writeString(annovar.resolve("S1.hg38_multianno_clean.txt"), table);
        Files.writeString(annovar.resolve("S1.hg38_multianno.txt"), table);
    }

    private static String[] columns() throws IOException {
        Matcher names = Pattern.compile("^ {8}\"(.*?) ?\"", Pattern.MULTILINE).matcher(Files.readString(WEB.resolve("variants.awk")).split("function html")[0]);
        StringBuilder all = new StringBuilder();
        while (names.find()) {
            all.append(names.group(1)).append(' ');
        }
        return all.toString().trim().split(" ");
    }

    private static String[] row(String[] columns) {
        String[] row = new String[columns.length];
        Arrays.fill(row, ".");
        return row;
    }

    private static void set(String[] columns, String[] row, String... pairs) {
        for (int i = 0; i < pairs.length; i += 2) {
            row[Arrays.asList(columns).indexOf(pairs[i])] = pairs[i + 1];
        }
    }

    private String page(String script, String... arguments) throws Exception {
        List<String> command = new java.util.ArrayList<>(List.of("bash", WEB.resolve(script).toString(), root.toString()));
        command.addAll(List.of(arguments));
        Process process = new ProcessBuilder(command).redirectError(ProcessBuilder.Redirect.INHERIT).start();
        String html = new String(process.getInputStream().readAllBytes(), java.nio.charset.StandardCharsets.UTF_8);
        assertEquals(0, process.waitFor());
        return html;
    }

    @Test
    void variantRowsKeepTheirColumnsAndEscapeText() throws Exception {
        String html = page("web_variants.sh", "S1");

        assertTrue(html.contains("MELAS &lt;b&gt; &amp; &quot;more&quot;"));
        assertTrue(html.contains("MELAS \\u003cb> & \\\"more\\\""));
        assertFalse(html.contains("MELAS <b>"));
        assertTrue(html.contains(">0.312<"));
        Matcher second = Pattern.compile("<tr data-i=\"1\" data-pass=\"0\".*").matcher(html);
        assertTrue(second.find());
        assertTrue(second.group().contains(">D-loop<"));
        assertTrue(second.group().contains(">weak evidence, strand bias<"));
        assertTrue(second.group().contains(">1.000<"));
    }

    @Test
    void longDeletionsAreShortenedInTheTableButKeptWhole() throws Exception {
        Path clean = root.resolve("Results/ANNOVAR/S1.hg38_multianno_clean.txt");
        String deleted = "ACGT".repeat(40);
        Files.writeString(clean, Files.readString(clean).replaceFirst("\t73\t73\tA\t", "\t73\t232\t" + deleted + "\t"));

        String html = page("web_variants.sh", "S1");

        assertTrue(html.contains("ACGTACGT\u2026 <span class=\"quiet\">(160 bases)</span>"));
        assertTrue(html.contains("\"" + deleted + "\""), "the detail and exports read the full sequence");
    }

    @Test
    void haplogrepMessagesWithTabsDoNotShiftTheMutations() throws Exception {
        Path haplogroup = Files.createDirectories(root.resolve("Results/Haplogroup"));
        Files.writeString(haplogroup.resolve("S1.txt"), "\"SampleID\"\t\"Haplogroup\"\t\"Rank\"\t\"Quality\"\t\"Range\"\n\"S1\"\t\"M17c\"\t\"1\"\t\"0.8878\"\t\"1-16569\"\n");
        Files.writeString(haplogroup.resolve("S1.qc.txt"), "\"SampleID\"\t\"Haplogroup\"\t\"Type\"\t\"Message\"\t\"Missing Mutations\"\t\"Global Private Mutations\"\n"
                + "\"S1\"\t\"M17c\"\t\"error\"\t\"The sample contains 2 variants according the rCRS: 290A\t310T\t (ALIGN)\"\t\"930C\"\t\"290A 310T 709A\"\n");

        String html = page("web_haplogroup.sh");

        assertTrue(html.contains("data-l=\"Missing mutations\">930C</td>"));
        assertTrue(html.contains("data-l=\"Global private mutations\">290A 310T 709A</td>"));
        assertEquals("S1\tM17c\t88.7800\t16569\t930C\t290A 310T 709A", Files.readAllLines(root.resolve("Results/exported_haplogroup_data.txt")).get(1));
    }

    @Test
    void pagesNeedNoNetwork() throws Exception {
        for (String html : List.of(page("web_variants.sh", "S1"), page("web_sample.sh", "S1"), page("web_index.sh"), page("web_tree.sh", "demo", "missing.contree"))) {
            assertFalse(Pattern.compile("(?:src|href)=\"https?://[^\"]*\\.(?:js|css)\"|url\\(https?:").matcher(html).find());
            assertTrue(html.trim().endsWith("</html>"));
        }
    }

    @Test
    void indexCountsVariantsWithoutTheHeader() throws Exception {
        String html = page("web_index.sh");

        assertTrue(html.contains("<td class=\"num\" data-l=\"Variants\">2</td>"));
        assertTrue(html.contains("<td class=\"num\" data-l=\"MITOMAP confirmed\">1</td>"));
        assertTrue(html.contains("\"S1\":[[3243,1],[73,0]]"));
    }

    @Test
    void aSampleWithoutResultsSaysWhatToDo() throws Exception {
        assertTrue(page("web_variants.sh", "S2").contains("No annotated variants for S2"));
    }

    @Test
    void haplogroupsKeepEmptyValuesInTheirColumns() throws Exception {
        Path haplogroups = Files.createDirectories(root.resolve("Results/Haplogroup"));
        Files.writeString(haplogroups.resolve("S1.txt"), "\"SampleID\"\t\"Haplogroup\"\t\"Rank\"\t\"Quality\"\t\"Range\"\n\"S1\"\t\"U5&a\"\t\"1\"\t\"0.9125\"\t\"1-16569\"\n");
        Files.writeString(haplogroups.resolve("S1.qc.txt"), "a\tb\tc\td\te\tf\n\"S1\"\t\"\"\t\"\"\t\"\"\t\"\"\t\"152C\"\n");
        Files.writeString(haplogroups.resolve("S2.txt"), "\"SampleID\"\t\"Haplogroup\"\n\"S2\"\t\"H1\"\n");

        String html = page("web_haplogroup.sh");

        assertEquals(List.of("S1\tU5&a\t91.2500\t16569\t\t152C", "S2\tH1\t0.0000\t\t\t"),
                Files.readAllLines(root.resolve("Results/exported_haplogroup_data.txt")).subList(1, 3));
        assertTrue(html.contains(">U5&amp;a<"));
        assertTrue(html.contains("\"samples\":[\"U5&a\",\"H1\"]"));
    }

    private int rebuild() throws Exception {
        Path scripts = root.resolve("Software/scripts");
        if (!Files.exists(scripts)) {
            Files.createDirectories(scripts.getParent());
            Files.createSymbolicLink(scripts, WEB.getParent());
        }
        return new ProcessBuilder("bash", scripts.resolve("webIndex_rCRS.sh").toString(), root.toString())
                .redirectOutput(ProcessBuilder.Redirect.DISCARD).redirectError(ProcessBuilder.Redirect.DISCARD).start().waitFor();
    }

    @Test
    void rebuildingWritesThePagesOfEverySample() throws Exception {
        Path annovar = root.resolve("Results/ANNOVAR");
        for (int i = 2; i <= 9; i++) {
            Files.copy(annovar.resolve("S1.hg38_multianno_clean.txt"), annovar.resolve("S" + i + ".hg38_multianno_clean.txt"));
        }

        assertEquals(0, rebuild());

        for (int i = 1; i <= 9; i++) {
            assertEquals(page("web_sample.sh", "S" + i), Files.readString(root.resolve("Results/Web/sample_S" + i + ".html")));
            assertEquals(page("web_variants.sh", "S" + i), Files.readString(root.resolve("Results/Web/variants_S" + i + ".html")));
        }
        assertTrue(Files.exists(root.resolve("Results/Web/index.html")));
    }

    @Test
    void rebuildingReportsAPageThatCouldNotBeWritten() throws Exception {
        // A folder in the place of the new page makes writing it fail.
        Files.createDirectories(root.resolve("Results/Web/variants_S1.html.new"));

        assertFalse(rebuild() == 0);
    }
}
