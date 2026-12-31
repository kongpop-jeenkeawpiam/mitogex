package com.mitogex;

import com.formdev.flatlaf.FlatClientProperties;
import com.formdev.flatlaf.util.UIScale;
import java.awt.BorderLayout;
import java.awt.Color;
import java.awt.Component;
import java.awt.FlowLayout;
import java.awt.Window;
import java.io.File;
import java.io.IOException;
import java.net.URI;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.Comparator;
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.stream.Stream;
import javax.swing.BoxLayout;
import javax.swing.JButton;
import javax.swing.JComponent;
import javax.swing.JDialog;
import javax.swing.JPanel;
import javax.swing.JProgressBar;
import javax.swing.JTextArea;
import javax.swing.JTextField;
import javax.swing.SwingWorker;

/** Uploads the report pages and hands back a link. Each stage replaces the last in the same window. */
final class ShareDialog extends JDialog {
    private static final String SHARED_URL = "https://mitogex.com/shared/";

    private final RuntimePaths paths;
    private final JTextField name = new JTextField();

    ShareDialog(Window owner, RuntimePaths paths, String suggestedName) {
        super(owner, "Share online", ModalityType.MODELESS);
        this.paths = paths;
        name.setText(suggestedName);
        UploadConfig config = null;
        String missing = null;
        try {
            config = UploadConfig.fromSystemEnvironment();
        } catch (IllegalStateException e) {
            missing = e.getMessage();
        }
        if (missing != null) {
            showMissingConfiguration(missing);
        } else {
            showForm(config, "");
        }
        setLocationRelativeTo(owner);
    }

    private void showMissingConfiguration(String reason) {
        JButton close = Theme.primary("Close");
        close.addActionListener(e -> dispose());
        JTextArea commands = new JTextArea("export MITOGEX_UPLOAD_URL=\"https://mitogex.com/upload.php\"\nexport MITOGEX_UPLOAD_TOKEN=\"<your upload token>\"");
        commands.setEditable(false);
        commands.setFont(new java.awt.Font(java.awt.Font.MONOSPACED, java.awt.Font.PLAIN, UIScale.scale(13)));
        commands.setForeground(Theme.INK);
        commands.setBackground(Theme.WASH);
        commands.setMargin(new java.awt.Insets(UIScale.scale(10), UIScale.scale(12), UIScale.scale(10), UIScale.scale(12)));
        page("Online sharing is not set up", reason + " Set both values in the terminal, then start MitoGEx from that terminal.", commands, close);
    }

    private void showForm(UploadConfig config, String problem) {
        JButton cancel = Theme.plain("Cancel");
        cancel.addActionListener(e -> dispose());
        JButton share = Theme.primary(problem.isEmpty() ? "Upload reports" : "Try again");
        share.addActionListener(e -> {
            if (name.getText().trim().isEmpty()) {
                name.putClientProperty(FlatClientProperties.OUTLINE, FlatClientProperties.OUTLINE_ERROR);
                showForm(config, "Give the project a name. It becomes part of the link.");
                name.requestFocusInWindow();
            } else {
                upload(config, name.getText().trim().replaceAll("[^A-Za-z0-9_\\-]", "_"));
            }
        });
        JPanel form = new JPanel();
        form.setLayout(new BoxLayout(form, BoxLayout.Y_AXIS));
        form.setOpaque(false);
        if (!problem.isEmpty()) {
            JTextArea error = Theme.text(problem, 14f, Theme.HARM);
            error.setAlignmentX(Component.LEFT_ALIGNMENT);
            form.add(error);
            form.add(Theme.gap(0, 12));
        }
        javax.swing.JLabel label = Theme.label("Project name", 1, 14f, Theme.INK);
        label.setLabelFor(name);
        label.setAlignmentX(Component.LEFT_ALIGNMENT);
        name.setAlignmentX(Component.LEFT_ALIGNMENT);
        name.putClientProperty(FlatClientProperties.STYLE, "margin:7,10,7,10");
        form.add(label);
        form.add(Theme.gap(0, 6));
        form.add(name);
        page("Share these reports online", "Every report in Results is uploaded to " + config.uploadUrl().getHost()
                + ", including sample names and variants. You get a link to send to others.", form, cancel, share);
        getRootPane().setDefaultButton(share);
    }

    private void upload(UploadConfig config, String project) {
        name.putClientProperty(FlatClientProperties.OUTLINE, null);
        JProgressBar bar = new JProgressBar();
        bar.setIndeterminate(true);
        JTextArea text = Theme.text("Collecting the reports", 14f, Theme.INK_2);
        JPanel body = new JPanel(new BorderLayout(0, UIScale.scale(8)));
        body.setOpaque(false);
        body.add(bar, BorderLayout.NORTH);
        body.add(text);
        JButton cancel = Theme.plain("Cancel upload");
        page("Uploading " + project, "", body, cancel);

        SwingWorker<Integer, int[]> worker = new SwingWorker<>() {
            private final String session = Long.toHexString(System.currentTimeMillis());

            @Override
            protected Integer doInBackground() throws Exception {
                Path root = paths.appRoot();
                CommandRunner.Result result = new CommandRunner().run(List.of("/bin/bash", paths.script("Web/collect_web.sh").toString(), root.toString()),
                        root, Duration.ofHours(1), null);
                Path pages = paths.resultsDir().resolve("Web_online");
                if (!result.success() || !Files.isDirectory(pages)) {
                    throw new IOException("The reports could not be collected. Finish an analysis first, then share again.");
                }
                try {
                    List<Path> files = UploadFiles.collectUploadFiles(pages);
                    for (int i = 0; i < files.size() && !isCancelled(); i++) {
                        publish(new int[] {i + 1, files.size()});
                        HTMLUploader.uploadReport(files.get(i).toFile(), project, session, UploadFiles.relativeUploadPath(pages, files.get(i)), config);
                    }
                    return files.size();
                } finally {
                    deleteCopy(pages);
                }
            }

            @Override
            protected void process(List<int[]> steps) {
                int[] last = steps.get(steps.size() - 1);
                bar.setIndeterminate(false);
                bar.setMaximum(last[1]);
                bar.setValue(last[0]);
                text.setText("File " + last[0] + " of " + last[1]);
            }

            @Override
            protected void done() {
                if (isCancelled()) {
                    return;
                }
                try {
                    showLink(SHARED_URL + project + "_" + session, get());
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                } catch (ExecutionException e) {
                    String reason = e.getCause().getMessage();
                    showForm(config, "The upload did not finish. " + (reason == null ? "Check the connection and try again." : reason));
                }
            }
        };
        cancel.addActionListener(e -> {
            worker.cancel(false);
            dispose();
        });
        worker.execute();
    }

    private void showLink(String link, int files) {
        JTextField field = new JTextField(link);
        field.setEditable(false);
        field.putClientProperty(FlatClientProperties.STYLE, "margin:7,10,7,10");
        field.getAccessibleContext().setAccessibleName("Link to the shared reports");
        JButton open = Theme.plain("Open link");
        open.addActionListener(e -> ExternalLinks.open(this, URI.create(link)));
        JButton copy = Theme.primary("Copy link");
        copy.addActionListener(e -> {
            ExternalLinks.copy(link);
            copy.setText("Copied");
        });
        JButton close = Theme.plain("Close");
        close.addActionListener(e -> dispose());
        page("Reports are online", files < 5
                ? "Only " + files + " files were uploaded, so some reports may be missing. Check that the analysis finished."
                : files + " files were uploaded.", field, close, open, copy);
        field.selectAll();
    }

    private void page(String heading, String text, JComponent body, JButton... buttons) {
        JPanel content = new JPanel();
        content.setLayout(new BoxLayout(content, BoxLayout.Y_AXIS));
        content.setBackground(Color.WHITE);
        content.setBorder(Theme.pad(24, 28, 20, 28));
        JComponent title = Theme.label(heading, 2, 20f, Theme.INK);
        JTextArea paragraph = Theme.text(text, 15f, Theme.INK);
        JPanel row = new JPanel(new FlowLayout(FlowLayout.RIGHT, UIScale.scale(8), 0));
        row.setOpaque(false);
        for (JButton button : buttons) {
            row.add(button);
        }
        for (JComponent part : List.of(title, paragraph, body, row)) {
            part.setAlignmentX(Component.LEFT_ALIGNMENT);
        }
        content.add(title);
        content.add(Theme.gap(0, 10));
        if (!text.isEmpty()) {
            content.add(paragraph);
            content.add(Theme.gap(0, 18));
        }
        content.add(body);
        content.add(Theme.gap(0, 22));
        content.add(row);
        setContentPane(content);
        // Lay out at the final width first, so wrapped text reports its real height.
        pack();
        setSize(Theme.size(560, 400));
        validate();
        setSize(UIScale.scale(560), content.getPreferredSize().height + getInsets().top + getInsets().bottom);
        validate();
        repaint();
    }

    private static void deleteCopy(Path directory) {
        try (Stream<Path> files = Files.walk(directory)) {
            files.sorted(Comparator.reverseOrder()).map(Path::toFile).forEach(File::delete);
        } catch (IOException e) {
            System.err.println("Could not delete " + directory + ": " + e.getMessage());
        }
    }
}
