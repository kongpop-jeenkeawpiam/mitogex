package com.mitogex;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class InputFilesTest {
    @TempDir
    Path folder;

    private void touch(String... names) throws IOException {
        for (String name : names) {
            Files.createFile(folder.resolve(name));
        }
    }

    @Test
    void pairsReadsAndNamesWhatIsLeftOut() throws IOException {
        touch("S_A_1.fastq.gz", "S_A_2.fastq.gz", "B_1.fastq.gz", "loose.fastq.gz", "readme.txt");

        InputFiles input = InputFiles.scan(folder);

        assertEquals(InputFiles.Kind.FASTQ, input.kind());
        assertEquals("S_A", input.complete().get(0).name());
        assertEquals(1, input.complete().size());
        assertEquals("B", input.missingPair().get(0).name());
        assertEquals(java.util.List.of("loose.fastq.gz"), input.unrecognised());
    }

    /** The page must promise exactly the samples that the scripts will analyse. */
    @Test
    void findsTheSameSamplesAsTheScripts(@TempDir Path root) throws Exception {
        touch("patient_01_1.fastq.gz", "patient_01_2.fastq.gz", "patient_02_R1_001.fastq.gz", "patient_02_R2_001.fastq.gz", "C_R1.fq", "C_R2.fq",
                "run_1_x_1.fastq", "run_1_x_2.fastq", "D_1.fastq.gz", "D_R2.fastq.gz", "E_1.fastq.gz", "E_2.fq.gz", "F_1_001.fastq.gz", "loose.fastq.gz");
        String scripts = Path.of("../scripts").toAbsolutePath().normalize().toString();
        Process process = new ProcessBuilder("bash", "-c",
                "bash \"$1/select_dir.sh\" \"$2\" 1 \"$3\" >/dev/null && source \"$1/samples.sh\" && load_samples \"$2\" fastq >/dev/null 2>&1 && printf '%s\\n' \"${SAMPLES[@]}\" | sort",
                "bash", scripts, root.toString(), folder.toString()).redirectError(ProcessBuilder.Redirect.INHERIT).start();
        java.util.List<String> fromScripts = new String(process.getInputStream().readAllBytes()).lines().toList();

        assertEquals(0, process.waitFor());
        assertEquals(java.util.List.of("C", "patient_01", "patient_02", "run_1_x"), InputFiles.scan(folder).complete().stream().map(InputFiles.Sample::name).sorted(java.util.Comparator.comparing(String::toLowerCase)).toList());
        assertEquals(new java.util.TreeSet<>(fromScripts), new java.util.TreeSet<>(InputFiles.scan(folder).complete().stream().map(InputFiles.Sample::name).toList()));
    }

    @Test
    void anyBamFileMakesTheFolderBamInput() throws IOException {
        touch("A.bam", "B_1.fastq.gz", "B_2.fastq.gz");

        InputFiles input = InputFiles.scan(folder);

        assertEquals(InputFiles.Kind.BAM, input.kind());
        assertEquals("A", input.complete().get(0).name());
    }

    @Test
    void folderWithoutReadsIsReported() throws IOException {
        touch("notes.txt");

        assertEquals(InputFiles.Kind.NONE, InputFiles.scan(folder).kind());
        assertTrue(RunPlan.problems("demo", InputFiles.scan(folder), true, java.util.Set.of(), java.util.Set.of()).get(0).contains("no paired FASTQ"));
    }
}
