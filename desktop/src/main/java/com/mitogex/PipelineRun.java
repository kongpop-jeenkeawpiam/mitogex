package com.mitogex;

import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.time.Instant;
import java.util.EnumMap;
import java.util.List;
import java.util.Map;

/** Runs a plan on its own thread and reports each change. Callbacks arrive on that thread. */
public final class PipelineRun {
    public enum State {
        WAITING, RUNNING, DONE, FAILED, SKIPPED
    }

    public enum Outcome {
        RUNNING, FINISHED, FAILED, STOPPED
    }

    public interface Listener {
        void changed(PipelineRun run);

        void output(String line);
    }

    private final RunPlan plan;
    private final RuntimePaths paths;
    private final Listener listener;
    private final Path log;
    private final Instant started = Instant.now();
    private final Map<AnalysisStep, State> states = new EnumMap<>(AnalysisStep.class);
    private final Map<AnalysisStep, String> notes = new EnumMap<>(AnalysisStep.class);
    private volatile Process process;
    private volatile boolean stopping;
    private volatile Instant ended;
    private Outcome outcome = Outcome.RUNNING;
    private String problem = "";

    public PipelineRun(RunPlan plan, RuntimePaths paths, Listener listener) throws IOException {
        this.plan = plan;
        this.paths = paths;
        this.listener = listener;
        plan.steps().forEach(step -> states.put(step, State.WAITING));
        Files.createDirectories(paths.logsDir());
        this.log = nextLog(paths.logsDir(), plan.recommended() ? "MitoGEx.log." : "MitoGEx_advanced.log.");
    }

    static Path nextLog(Path directory, String prefix) {
        int number = 1;
        while (Files.exists(directory.resolve(prefix + number))) {
            number++;
        }
        return directory.resolve(prefix + number);
    }

    public void start() {
        Thread thread = new Thread(this::run, "mitogex-run");
        thread.setDaemon(true);
        thread.start();
    }

    public void stop() {
        stopping = true;
        Process running = process;
        if (running != null) {
            running.descendants().forEach(ProcessHandle::destroy);
            running.destroy();
        }
    }

    public RunPlan plan() {
        return plan;
    }

    public Path log() {
        return log;
    }

    public synchronized Outcome outcome() {
        return outcome;
    }

    public synchronized String problem() {
        return problem;
    }

    public synchronized Map<AnalysisStep, State> states() {
        return new EnumMap<>(states);
    }

    public synchronized String note(AnalysisStep step) {
        return notes.getOrDefault(step, "");
    }

    public Duration elapsed() {
        return Duration.between(started, ended == null ? Instant.now() : ended);
    }

    private void run() {
        try (BufferedWriter writer = Files.newBufferedWriter(log)) {
            // The step scripts create one folder each and expect these to be there.
            Files.createDirectories(paths.resultsDir().resolve(ReportPaths.WEB_DIR));
            Files.createDirectories(paths.fileLogDir());
            if (!execute(plan.selectInput(paths), writer, null)) {
                stopRest();
                finish(stopping ? Outcome.STOPPED : Outcome.FAILED, "The input folder could not be prepared.");
                return;
            }
            copyFasta();
            if (plan.recommended()) {
                runAllInOne(writer);
            } else {
                runSteps(writer);
            }
        } catch (IOException e) {
            finish(Outcome.FAILED, e.getMessage());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            finish(Outcome.STOPPED, "");
        }
    }

    private void runAllInOne(BufferedWriter writer) throws IOException, InterruptedException {
        StageTracker tracker = new StageTracker(plan.steps());
        advanceTo(tracker.current(), 0);
        boolean success = execute(plan.commands(paths).get(0), writer, line -> {
            if (tracker.accept(line)) {
                advanceTo(tracker.current(), tracker.sample());
            }
        });
        if (success) {
            for (AnalysisStep step : plan.steps()) {
                set(step, State.DONE, "");
            }
            if (tracker.treeSkipped()) {
                set(AnalysisStep.TREE, State.SKIPPED, "Needs at least three samples");
                // The script ends at this point, before it writes the report pages.
                execute(RunPlan.rebuildPages(paths), writer, null);
            }
            finish(Outcome.FINISHED, "");
        } else {
            set(tracker.current(), State.FAILED, "");
            stopRest();
            finish(stopping ? Outcome.STOPPED : Outcome.FAILED, tracker.current().title() + " failed.");
        }
    }

    private void runSteps(BufferedWriter writer) throws IOException, InterruptedException {
        AnalysisStep failed = null;
        List<RunPlan.Command> commands = plan.commands(paths);
        for (AnalysisStep step : AnalysisStep.values()) {
            if (!plan.steps().contains(step)) {
                continue;
            }
            AnalysisStep needed = step.requires(plan.input().kind());
            State upstream = needed == null ? null : states().get(needed);
            if (upstream == State.FAILED || upstream == State.SKIPPED) {
                set(step, State.SKIPPED, "Needs " + needed.title().toLowerCase());
                continue;
            }
            set(step, State.RUNNING, "");
            boolean success = true;
            boolean treeSkipped = false;
            for (RunPlan.Command command : commands) {
                if (command.step() == step && success) {
                    Files.createDirectories(command.directory());
                    boolean[] tooFew = new boolean[1];
                    success = execute(command, writer, line -> tooFew[0] |= line.contains("At least 3 FASTA files are required"));
                    treeSkipped = tooFew[0];
                }
            }
            if (stopping) {
                set(step, State.FAILED, "");
                stopRest();
                finish(Outcome.STOPPED, "");
                return;
            }
            set(step, success ? (treeSkipped ? State.SKIPPED : State.DONE) : State.FAILED, treeSkipped ? "Needs at least three samples" : "");
            if (!success && failed == null) {
                failed = step;
            }
        }
        execute(RunPlan.rebuildPages(paths), writer, null);
        finish(failed == null ? Outcome.FINISHED : Outcome.FAILED, failed == null ? "" : failed.title() + " failed.");
    }

    private void copyFasta() throws IOException {
        Path input = plan.input().directory();
        InputDirectorySummary summary = InputDirectorySummary.scan(input);
        if (summary.containsFasta()) {
            summary.copyFastaFiles(input, paths.resultsDir().resolve("Fasta"));
        }
    }

    private boolean execute(RunPlan.Command command, BufferedWriter writer, java.util.function.Consumer<String> onLine)
            throws IOException, InterruptedException {
        if (stopping) {
            return false;
        }
        String shown = "$ " + String.join(" ", command.arguments());
        writer.write(shown);
        writer.newLine();
        writer.flush();
        listener.output(shown);
        try {
            CommandRunner.Result result = new CommandRunner().run(command.arguments(), command.directory(), Duration.ofDays(30), writer, line -> {
                listener.output(line);
                if (onLine != null) {
                    onLine.accept(line);
                }
            }, started -> {
                process = started;
                if (stopping) {
                    stop();
                }
            });
            if (!result.success() && !stopping) {
                String failure = "Command ended with code " + result.exitCode() + ".";
                writer.write(failure);
                writer.newLine();
                listener.output(failure);
            }
            return result.success();
        } catch (IOException e) {
            // Usually a tool that is not installed or a script that is missing.
            writer.write(String.valueOf(e.getMessage()));
            writer.newLine();
            listener.output(e.getMessage());
            return false;
        } finally {
            process = null;
        }
    }

    /** @param sample number of the sample being worked on, or 0 when the step covers every sample */
    private void advanceTo(AnalysisStep step, int sample) {
        synchronized (this) {
            notes.clear();
            if (sample > 0) {
                notes.put(step, "Running, sample " + sample + " of " + plan.input().complete().size());
            }
            for (AnalysisStep s : plan.steps()) {
                states.put(s, s.compareTo(step) < 0 ? State.DONE : s == step ? State.RUNNING : State.WAITING);
            }
        }
        listener.changed(this);
    }

    private void set(AnalysisStep step, State state, String note) {
        synchronized (this) {
            states.put(step, state);
            notes.put(step, note);
        }
        listener.changed(this);
    }

    private void stopRest() {
        synchronized (this) {
            states.replaceAll((step, state) -> state == State.WAITING ? State.SKIPPED : state);
        }
    }

    private void finish(Outcome result, String message) {
        ended = Instant.now();
        synchronized (this) {
            outcome = result;
            problem = message == null ? "" : message;
        }
        listener.changed(this);
    }
}
