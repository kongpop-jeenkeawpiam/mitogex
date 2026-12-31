package com.mitogex;

import com.formdev.flatlaf.util.UIScale;
import java.awt.BorderLayout;
import java.awt.Color;
import java.awt.FlowLayout;
import java.awt.Font;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;
import javax.swing.BorderFactory;
import javax.swing.JButton;
import javax.swing.JCheckBox;
import javax.swing.JLabel;
import javax.swing.JOptionPane;
import javax.swing.JPanel;
import javax.swing.JScrollPane;
import javax.swing.JTextArea;
import javax.swing.SwingUtilities;
import javax.swing.Timer;
import javax.swing.text.BadLocationException;

/** The run in full: where it is, how long it has taken, and what the tools print. */
final class RunView extends JPanel {
    private static final int MAX_LOG_CHARACTERS = 400_000;

    private final JLabel title = Theme.label("", 2, 30f, Theme.INK);
    private final JLabel status = Theme.label("", 0, 15f, Theme.INK_2);
    private final RouteView route = new RouteView(false);
    private final JTextArea log = new JTextArea();
    private final JLabel logPath = Theme.label("", 0, 13f, Theme.INK_2);
    private final JCheckBox follow = new JCheckBox("Follow output", true);
    private final JButton stop = Theme.plain("Stop analysis");
    private final JButton results = Theme.primary("View results");
    private final JButton openLog = Theme.plain("Open log");
    private final List<String> pending = new ArrayList<>();
    private PipelineRun run;

    RunView(Consumer<PipelineRun> onResults) {
        super(new BorderLayout());
        setBackground(Color.WHITE);
        setBorder(Theme.pad(24, 32, 28, 32));

        JPanel heading = new JPanel(new BorderLayout(0, UIScale.scale(4)));
        heading.setOpaque(false);
        heading.add(title, BorderLayout.NORTH);
        heading.add(status, BorderLayout.SOUTH);
        JPanel actions = new JPanel(new FlowLayout(FlowLayout.RIGHT, UIScale.scale(8), 0));
        actions.setOpaque(false);
        actions.add(stop);
        actions.add(results);
        JPanel top = new JPanel(new BorderLayout());
        top.setOpaque(false);
        top.setBorder(Theme.pad(0, 0, 20, 0));
        top.add(heading);
        top.add(actions, BorderLayout.EAST);
        add(top, BorderLayout.NORTH);

        JPanel line = new JPanel(new BorderLayout());
        line.setOpaque(false);
        line.setBorder(Theme.pad(0, 0, 0, 24));
        line.add(route, BorderLayout.NORTH);
        add(line, BorderLayout.WEST);

        log.setEditable(false);
        log.setFont(new Font(Font.MONOSPACED, Font.PLAIN, UIScale.scale(13)));
        log.setForeground(Theme.INK);
        log.setBackground(new Color(0xF7F9FF));
        log.setMargin(new java.awt.Insets(UIScale.scale(10), UIScale.scale(12), UIScale.scale(10), UIScale.scale(12)));
        log.getAccessibleContext().setAccessibleName("Tool output");
        JPanel logBar = new JPanel(new BorderLayout());
        logBar.setOpaque(false);
        logBar.setBorder(Theme.pad(0, 0, 8, 0));
        logBar.add(logPath);
        follow.setOpaque(false);
        openLog.addActionListener(e -> ExternalLinks.open(this, run.log()));
        JPanel logActions = new JPanel(new FlowLayout(FlowLayout.RIGHT, UIScale.scale(12), 0));
        logActions.setOpaque(false);
        logActions.add(follow);
        logActions.add(openLog);
        logBar.add(logActions, BorderLayout.EAST);
        JPanel output = new JPanel(new BorderLayout());
        output.setOpaque(false);
        output.add(logBar, BorderLayout.NORTH);
        JScrollPane scroll = new JScrollPane(log);
        scroll.setBorder(BorderFactory.createLineBorder(Theme.RULE));
        output.add(scroll);
        add(output);

        stop.addActionListener(e -> confirmStop());
        results.addActionListener(e -> onResults.accept(run));
        follow.addActionListener(e -> scrollToEnd());
        new Timer(1000, e -> refreshStatus()).start();
        // Tools can print thousands of lines a second, so the log is updated in batches.
        new Timer(200, e -> flush()).start();
    }

    void show(PipelineRun run) {
        this.run = run;
        title.setText(run.plan().project());
        log.setText("");
        logPath.setText("Log: " + shorten(run.log().toString(), 64));
        logPath.setToolTipText(run.log().toString());
        refresh();
    }

    void append(String line) {
        synchronized (pending) {
            pending.add(line);
        }
    }

    void refresh() {
        if (run != null) {
            route.setStops(RouteView.stopsOf(run));
            boolean running = run.outcome() == PipelineRun.Outcome.RUNNING;
            stop.setVisible(running);
            stop.setEnabled(running);
            results.setVisible(!running);
            // After a failure the log is what the reader needs next.
            boolean failed = run.outcome() == PipelineRun.Outcome.FAILED;
            Theme.emphasize(openLog, failed);
            Theme.emphasize(results, !failed);
            refreshStatus();
        }
    }

    private void refreshStatus() {
        if (run == null) {
            return;
        }
        String time = words(run.elapsed());
        status.setForeground(run.outcome() == PipelineRun.Outcome.FAILED ? Theme.HARM : Theme.INK_2);
        status.setText(switch (run.outcome()) {
            case RUNNING -> stop.isEnabled() ? "Running for " + time + ". You can open samples on the left while it runs." : "Stopping";
            case FINISHED -> "Finished in " + time + ".";
            case STOPPED -> "Stopped after " + time + ". Steps that were done keep their results.";
            case FAILED -> run.problem() + " The last lines of the output usually say why.";
        });
    }

    /** Cuts the middle out of a long path, because the file name at the end is what identifies it. */
    static String shorten(String path, int length) {
        if (path.length() <= length) {
            return path;
        }
        int tail = length * 2 / 3;
        return path.substring(0, length - tail - 1) + "\u2026" + path.substring(path.length() - tail);
    }

    static String words(Duration time) {
        long minutes = time.toMinutes();
        return minutes < 1 ? time.toSeconds() + " s" : minutes < 60 ? minutes + " min" : minutes / 60 + " h " + minutes % 60 + " min";
    }

    private void confirmStop() {
        Object[] options = {"Stop analysis", "Keep running"};
        int choice = JOptionPane.showOptionDialog(SwingUtilities.getWindowAncestor(this),
                "Stop the analysis of " + run.plan().project() + "?\nThe current step is lost. Finished steps keep their results.",
                "Stop analysis", JOptionPane.DEFAULT_OPTION, JOptionPane.WARNING_MESSAGE, null, options, options[1]);
        if (choice == 0) {
            stop.setEnabled(false);
            refreshStatus();
            run.stop();
        }
    }

    private void flush() {
        String text;
        synchronized (pending) {
            if (pending.isEmpty()) {
                return;
            }
            text = String.join("\n", pending) + "\n";
            pending.clear();
        }
        log.append(text);
        int excess = log.getDocument().getLength() - MAX_LOG_CHARACTERS;
        if (excess > 0) {
            try {
                log.getDocument().remove(0, excess);
            } catch (BadLocationException e) {
                log.setText("");
            }
        }
        scrollToEnd();
    }

    private void scrollToEnd() {
        if (follow.isSelected()) {
            log.setCaretPosition(log.getDocument().getLength());
        }
    }
}
