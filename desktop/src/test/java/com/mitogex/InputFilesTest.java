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
