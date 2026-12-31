package com.mitogex;

import com.formdev.flatlaf.FlatClientProperties;
import com.formdev.flatlaf.util.UIScale;
import java.awt.BasicStroke;
import java.awt.BorderLayout;
import java.awt.Color;
import java.awt.Component;
import java.awt.Dimension;
import java.awt.FlowLayout;
import java.awt.Graphics;
import java.awt.Graphics2D;
import java.awt.GridBagConstraints;
import java.awt.GridBagLayout;
import java.awt.GridLayout;
import java.awt.Insets;
import java.awt.RenderingHints;
import java.awt.datatransfer.DataFlavor;
import java.awt.geom.Ellipse2D;
import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.text.ParseException;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.EnumSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.Consumer;
import javax.swing.AbstractAction;
import javax.swing.BorderFactory;
import javax.swing.Box;
import javax.swing.BoxLayout;
import javax.swing.ButtonGroup;
import javax.swing.JButton;
import javax.swing.JCheckBox;
import javax.swing.JComponent;
import javax.swing.JFileChooser;
import javax.swing.JLabel;
import javax.swing.JPanel;
import javax.swing.JRadioButton;
import javax.swing.JScrollPane;
import javax.swing.JSpinner;
import javax.swing.JTable;
import javax.swing.JTextArea;
import javax.swing.JTextField;
import javax.swing.JToggleButton;
import javax.swing.KeyStroke;
import javax.swing.Scrollable;
import javax.swing.SpinnerNumberModel;
import javax.swing.TransferHandler;
import javax.swing.event.DocumentEvent;
import javax.swing.event.DocumentListener;
import javax.swing.table.DefaultTableModel;

/** Choose files, see what will run, change it if needed, start. All on one page. */
final class NewAnalysisView extends JPanel {
    private final RuntimePaths paths;
    private final Consumer<RunPlan> onStart;
    private final JTextField folder = new JTextField();
    private final JTextField project = new JTextField();
    private final JTextArea folderMessage = Theme.text("", 14f, Theme.INK_2);
    private final JTextArea projectMessage = Theme.text("", 14f, Theme.INK_2);
    private final JTextArea resultsMessage = Theme.text("", 14f, Theme.INK_2);
    private final JTextArea summary = Theme.text("", 14f, Theme.INK_2);
    private final DefaultTableModel sampleModel = new DefaultTableModel(new Object[] {"Sample", "Files"}, 0) {
        @Override
        public boolean isCellEditable(int row, int column) {
            return false;
        }
    };
    private final JScrollPane sampleTable = new JScrollPane();
    private final JToggleButton recommended = new JToggleButton("Recommended settings", true);
    private final JToggleButton chosen = new JToggleButton("Choose steps and settings");
    private final JRadioButton useFastp = new JRadioButton("fastp, checks and trims", true);
    private final JRadioButton useFastqc = new JRadioButton("FastQC, checks only");
    private final JCheckBox runFastp = new JCheckBox("fastp", true);
    private final JCheckBox runFastqc = new JCheckBox("FastQC");
    private final JSpinner threads = spinner(Math.max(1, Runtime.getRuntime().availableProcessors() / 2), 1, 256, "Threads");
    private final Map<Setting, JSpinner> settings = new EnumMap<>(Setting.class);
    private final Map<AnalysisStep, StepRow> rows = new EnumMap<>(AnalysisStep.class);
    private final JPanel body = new Body();
    private final JComponent files;
    private final JComponent steps;
    private final JPanel quickOptions = new JPanel(new GridBagLayout());
    private Set<AnalysisStep> selected = EnumSet.allOf(AnalysisStep.class);
    private Set<AnalysisStep> done = Set.of();
    private int existingSamples;
    private InputFiles input;
    private boolean attempted;
    private boolean projectNamedByUser;

    NewAnalysisView(RuntimePaths paths, Consumer<RunPlan> onStart, Runnable onCancel) {
        super(new BorderLayout());
        this.paths = paths;
        this.onStart = onStart;
        setBackground(Color.WHITE);
        for (Setting setting : Setting.values()) {
            settings.put(setting, spinner(setting.defaultValue(), setting.min(), setting.max(), setting.label()));
        }

        body.setBackground(Color.WHITE);
        body.setBorder(Theme.pad(24, 32, 28, 32));
        GridBagConstraints c = new GridBagConstraints();
        c.gridwidth = 2;
        c.anchor = GridBagConstraints.WEST;
        c.insets = Theme.pad(0, 0, 20, 0).getBorderInsets(null);
        body.add(Theme.label("New analysis", 2, 30f, Theme.INK), c);
        files = filesColumn();
        steps = stepsColumn();
        arrange(false);
        JScrollPane scroll = new JScrollPane(body);
        scroll.setBorder(null);
        scroll.getVerticalScrollBar().setUnitIncrement(UIScale.scale(18));
        add(scroll);
        add(footer(onCancel), BorderLayout.SOUTH);

        addComponentListener(new java.awt.event.ComponentAdapter() {
            @Override
            public void componentResized(java.awt.event.ComponentEvent e) {
                arrange(getWidth() < UIScale.scale(1040));
                refresh();
            }
        });
        setTransferHandler(new FolderDrop());
        getInputMap(WHEN_ANCESTOR_OF_FOCUSED_COMPONENT).put(KeyStroke.getKeyStroke("ESCAPE"), "cancel");
        getActionMap().put("cancel", new AbstractAction() {
            @Override
            public void actionPerformed(java.awt.event.ActionEvent e) {
                onCancel.run();
            }
        });
        refresh();
    }

    /** Call each time the page is shown: results may have changed since. */
    void prepare(int existingSamples) {
        attempted = false;
        done = AnalysisStep.alreadyDone(paths.resultsDir());
        this.existingSamples = existingSamples;
        refresh();
    }

    private String resultsNote(boolean quick) {
        if (existingSamples == 0) {
            return "";
        }
        String text = "Results already has reports for " + count(existingSamples, "sample") + ". This run adds to them and replaces samples with the same name.";
        boolean trims = quick ? useFastp.isSelected() : selected.contains(AnalysisStep.QUALITY) && runFastp.isSelected();
        List<String> again = RunPlan.processedAgain(input, trims, !quick && selected.contains(AnalysisStep.SORTING), paths.resultsDir());
        if (!again.isEmpty()) {
            text += " Files of " + again.get(0) + (again.size() > 1 ? " and " + (again.size() - 1) + " more" : "")
                    + " from earlier runs are still there, so the scripts process " + (again.size() > 1 ? "those samples" : "that sample") + " again too, under this project name.";
        }
        return text;
    }

    private List<String> problems(boolean quick, Set<AnalysisStep> running) {
        List<String> problems = new ArrayList<>(RunPlan.problems(project.getText().trim(), input, quick, running, tools()));
        String stale = RunPlan.staleReads(input, quick, running, tools(), paths.resultsDir());
        if (!stale.isEmpty()) {
            problems.add(0, stale);
        }
        return problems;
    }

    /* ---------- page ---------- */

    /** Files beside the steps, or above them when the window is too narrow for both. */
    private void arrange(boolean narrow) {
        body.remove(files);
        body.remove(steps);
        GridBagConstraints c = new GridBagConstraints();
        c.gridy = 1;
        c.anchor = GridBagConstraints.NORTHWEST;
        c.fill = GridBagConstraints.HORIZONTAL;
        c.weightx = narrow ? 1 : 0;
        c.weighty = narrow ? 0 : 1;
        c.insets = Theme.pad(0, 0, narrow ? 32 : 0, narrow ? 0 : 48).getBorderInsets(null);
        body.add(files, c);
        c.gridx = narrow ? 0 : 1;
        c.gridy = narrow ? 2 : 1;
        c.weightx = 1;
        c.weighty = 1;
        c.insets = new Insets(0, 0, 0, 0);
        body.add(steps, c);
    }

    private JComponent filesColumn() {
        JPanel column = new JPanel() {
            // Keep the column at one width. Its wrapped text would otherwise ask for a single long line.
            @Override
            public Dimension getPreferredSize() {
                return new Dimension(UIScale.scale(380), super.getPreferredSize().height);
            }

            @Override
            public Dimension getMinimumSize() {
                return getPreferredSize();
            }
        };
        column.setLayout(new BoxLayout(column, BoxLayout.Y_AXIS));
        column.setOpaque(false);
        column.add(heading("Sequencing files"));
        folder.setEditable(false);
        folder.putClientProperty(FlatClientProperties.PLACEHOLDER_TEXT, "No folder chosen");
        folder.getAccessibleContext().setAccessibleName("Folder of sequencing files");
        JButton choose = Theme.plain("Choose folder");
        choose.addActionListener(e -> chooseFolder());
        JPanel row = new JPanel(new BorderLayout(UIScale.scale(8), 0));
        row.setOpaque(false);
        row.add(folder);
        row.add(choose, BorderLayout.EAST);
        column.add(left(row));
        column.add(Theme.gap(0, 6));
        column.add(left(folderMessage));
        folderMessage.setBorder(Theme.pad(0, 0, 10, 0));
        JTable table = new JTable(sampleModel);
        table.setRowHeight(UIScale.scale(30));
        table.setFillsViewportHeight(true);
        table.setFocusable(false);
        table.setRowSelectionAllowed(false);
        ((javax.swing.table.DefaultTableCellRenderer) table.getTableHeader().getDefaultRenderer()).setHorizontalAlignment(JLabel.LEFT);
        table.getTableHeader().setReorderingAllowed(false);
        table.getAccessibleContext().setAccessibleName("Samples found in the folder");
        sampleTable.setViewportView(table);
        sampleTable.setPreferredSize(Theme.size(320, 218));
        sampleTable.setMinimumSize(Theme.size(200, 218));
        sampleTable.setMaximumSize(new Dimension(Integer.MAX_VALUE, UIScale.scale(218)));
        sampleTable.setBorder(BorderFactory.createEmptyBorder());
        sampleTable.setVisible(false);
        column.add(left(sampleTable));
        column.add(Theme.gap(0, 24));

        JLabel name = heading("Project name");
        name.setLabelFor(project);
        column.add(name);
        project.getDocument().addDocumentListener(new DocumentListener() {
            @Override
            public void insertUpdate(DocumentEvent e) {
                refresh();
            }

            @Override
            public void removeUpdate(DocumentEvent e) {
                refresh();
            }

            @Override
            public void changedUpdate(DocumentEvent e) {
                refresh();
            }
        });
        project.addKeyListener(new java.awt.event.KeyAdapter() {
            @Override
            public void keyTyped(java.awt.event.KeyEvent e) {
                projectNamedByUser = true;
            }
        });
        for (JTextField field : List.of(folder, project)) {
            field.putClientProperty(FlatClientProperties.STYLE, "margin:7,10,7,10");
        }
        column.add(left(project));
        column.add(Theme.gap(0, 6));
        column.add(left(projectMessage));
        column.add(Theme.gap(0, 24));
        column.add(heading("Reference genome"));
        column.add(left(Theme.label("GRCh38", 0, 15f, Theme.INK)));
        column.add(Theme.gap(0, 24));
        column.add(left(resultsMessage));
        return column;
    }

    private JComponent stepsColumn() {
        JPanel column = column();
        column.add(heading("What runs"));
        JPanel modes = new JPanel(new FlowLayout(FlowLayout.LEFT, 0, 0));
        modes.setOpaque(false);
        ButtonGroup group = new ButtonGroup();
        for (JToggleButton mode : List.of(recommended, chosen)) {
            mode.putClientProperty(FlatClientProperties.STYLE, "margin:7,16,7,16;selectedBackground:#14245C;selectedForeground:#FFFFFF");
            mode.setFont(Theme.font(1, UIScale.scale(14f)));
            mode.addActionListener(e -> refresh());
            group.add(mode);
            modes.add(mode);
        }
        column.add(left(modes));
        column.add(Theme.gap(0, 16));

        ButtonGroup tools = new ButtonGroup();
        tools.add(useFastp);
        tools.add(useFastqc);
        quickOptions.setOpaque(false);
        GridBagConstraints c = new GridBagConstraints();
        c.anchor = GridBagConstraints.WEST;
        c.insets = Theme.pad(0, 0, 8, 16).getBorderInsets(null);
        quickOptions.add(Theme.label("Quality control", 1, 14f, Theme.INK), c);
        JPanel radios = new JPanel(new FlowLayout(FlowLayout.LEFT, UIScale.scale(16), 0));
        radios.setOpaque(false);
        for (JRadioButton radio : List.of(useFastp, useFastqc)) {
            radio.setOpaque(false);
            radio.addActionListener(e -> refresh());
            radios.add(radio);
        }
        c.gridx = 1;
        c.weightx = 1;
        c.insets = Theme.pad(0, -16, 8, 0).getBorderInsets(null);
        quickOptions.add(radios, c);
        c.gridx = 0;
        c.gridy = 1;
        c.weightx = 0;
        c.insets = Theme.pad(0, 0, 0, 16).getBorderInsets(null);
        JLabel threadLabel = Theme.label("Threads", 1, 14f, Theme.INK);
        threadLabel.setLabelFor(threads);
        quickOptions.add(threadLabel, c);
        JPanel threadRow = new JPanel(new FlowLayout(FlowLayout.LEFT, 0, 0));
        threadRow.setOpaque(false);
        threadRow.add(threads);
        threadRow.add(Theme.gap(10, 0));
        threadRow.add(Theme.label("This computer has " + Runtime.getRuntime().availableProcessors() + ".", 0, 14f, Theme.INK_2));
        c.gridx = 1;
        c.insets = new Insets(0, 0, 0, 0);
        quickOptions.add(threadRow, c);
        quickOptions.setMinimumSize(quickOptions.getPreferredSize());
        column.add(left(quickOptions));
        column.add(Theme.gap(0, 12));

        for (AnalysisStep step : AnalysisStep.values()) {
            StepRow row = new StepRow(step);
            rows.put(step, row);
            column.add(left(row));
        }
        for (JCheckBox tool : List.of(runFastp, runFastqc)) {
            tool.addActionListener(e -> refresh());
        }
        return column;
    }

    private JComponent footer(Runnable onCancel) {
        JButton cancel = Theme.plain("Cancel");
        cancel.addActionListener(e -> onCancel.run());
        JButton start = Theme.primary("Start analysis");
        start.addActionListener(e -> start());
        JPanel buttons = new JPanel(new FlowLayout(FlowLayout.RIGHT, UIScale.scale(8), 0));
        buttons.setOpaque(false);
        buttons.add(cancel);
        buttons.add(start);
        JPanel footer = new JPanel(new GridBagLayout());
        footer.setBackground(Color.WHITE);
        footer.setBorder(BorderFactory.createCompoundBorder(BorderFactory.createMatteBorder(1, 0, 0, 0, Theme.RULE), Theme.pad(14, 32, 14, 32)));
        GridBagConstraints c = new GridBagConstraints();
        c.weightx = 1;
        c.fill = GridBagConstraints.HORIZONTAL;
        footer.add(summary, c);
        footer.add(buttons, new GridBagConstraints());
        return footer;
    }

    /* ---------- behaviour ---------- */

    private void chooseFolder() {
        JFileChooser chooser = new JFileChooser(input == null ? null : input.directory().getParent().toFile());
        chooser.setDialogTitle("Choose the folder with your sequencing files");
        chooser.setFileSelectionMode(JFileChooser.DIRECTORIES_ONLY);
        chooser.setApproveButtonText("Use this folder");
        if (chooser.showOpenDialog(this) == JFileChooser.APPROVE_OPTION) {
            setFolder(chooser.getSelectedFile().toPath());
        }
    }

    void setFolder(Path directory) {
        try {
            input = InputFiles.scan(directory.toAbsolutePath().normalize());
        } catch (IOException e) {
            input = null;
            folder.setText(directory.toString());
            message(folderMessage, "This folder could not be read. Check that you have permission to open it.", true);
            return;
        }
        folder.setText(input.directory().toString());
        folder.setCaretPosition(folder.getText().length());
        if (!projectNamedByUser && input.directory().getFileName() != null) {
            project.setText(input.directory().getFileName().toString().replaceAll("[^A-Za-z0-9._-]+", "_"));
        }
        sampleModel.setRowCount(0);
        for (InputFiles.Sample sample : input.samples()) {
            sampleModel.addRow(new Object[] {sample.name(), input.kind() == InputFiles.Kind.BAM ? "BAM"
                    : sample.read1() == null ? "Read 1 is missing, not used" : sample.read2() == null ? "Read 2 is missing, not used" : "Read 1 and read 2"});
        }
        selected = EnumSet.copyOf(AnalysisStep.choosableFor(input.kind()));
        refresh();
    }

    private InputFiles.Kind kind() {
        return input == null ? InputFiles.Kind.FASTQ : input.kind();
    }

    private void toggle(AnalysisStep step, boolean on) {
        selected = on ? AnalysisStep.select(selected, step, kind(), done) : AnalysisStep.deselect(selected, step, kind(), done);
        refresh();
    }

    private Set<RunPlan.QcTool> tools() {
        Set<RunPlan.QcTool> tools = EnumSet.noneOf(RunPlan.QcTool.class);
        if (runFastp.isSelected()) {
            tools.add(RunPlan.QcTool.FASTP);
        }
        if (runFastqc.isSelected()) {
            tools.add(RunPlan.QcTool.FASTQC);
        }
        return tools;
    }

    private void refresh() {
        boolean quick = recommended.isSelected();
        boolean bam = kind() == InputFiles.Kind.BAM;
        Set<AnalysisStep> running = quick ? AnalysisStep.availableFor(kind()) : selected;
        List<String> problems = problems(quick, running);
        message(resultsMessage, resultsNote(quick), false);

        useFastp.setEnabled(!bam);
        useFastqc.setEnabled(!bam);
        quickOptions.setVisible(quick);
        rows.forEach((step, row) -> row.update(quick, running));

        if (input == null) {
            message(folderMessage, attempted ? "Choose the folder that holds your sequencing files." : "Paired FASTQ files named sample_1.fastq.gz and sample_2.fastq.gz, or BAM files. You can also drop a folder here.", attempted);
        } else {
            String blocking = problems.stream().filter(p -> !p.contains("project") && !p.startsWith("Choose")).findFirst().orElse("");
            message(folderMessage, blocking.isEmpty() ? found() : blocking, !blocking.isEmpty());
        }
        String name = project.getText().trim();
        String nameProblem = problems.stream().filter(p -> p.contains("project")).findFirst().orElse("");
        boolean showNameProblem = !nameProblem.isEmpty() && (attempted || !name.isEmpty());
        message(projectMessage, showNameProblem ? nameProblem : "Labels the BAM files and names the tree.", showNameProblem);
        project.putClientProperty(FlatClientProperties.OUTLINE, showNameProblem ? FlatClientProperties.OUTLINE_ERROR : null);
        sampleTable.setVisible(input != null && !input.samples().isEmpty());

        if (attempted && !problems.isEmpty()) {
            message(summary, problems.get(0), true);
        } else if (input != null && !input.complete().isEmpty()) {
            message(summary, count(input.complete().size(), "sample") + ", " + count(running.size(), "step") + ". Results go to " + paths.resultsDir(), false);
        } else {
            message(summary, "Results go to " + paths.resultsDir(), false);
        }
        revalidate();
        repaint();
        // Wrapped text knows its height only after it has a width, so lay out once more.
        javax.swing.SwingUtilities.invokeLater(this::revalidate);
    }

    private String found() {
        String text = count(input.complete().size(), "sample") + (input.kind() == InputFiles.Kind.BAM ? " in BAM files. Quality control and alignment are skipped." : " with both read files.");
        if (!input.missingPair().isEmpty()) {
            text += " " + input.missingPair().size() + " without a pair will not be used.";
        }
        if (!input.unrecognised().isEmpty()) {
            text += " " + count(input.unrecognised().size(), "read file") + " ignored because the name does not end in _1 or _2, such as " + input.unrecognised().get(0) + ".";
        }
        if (input.complete().size() < 3) {
            text += " A phylogenetic tree needs at least three samples.";
        }
        return text;
    }

    private static String count(int number, String noun) {
        return number + " " + noun + (number == 1 ? "" : "s");
    }

    private static void message(JTextArea area, String text, boolean problem) {
        area.setText(text);
        area.setForeground(problem ? Theme.HARM : Theme.INK_2);
        area.setFont(Theme.font(problem ? 1 : 0, area.getFont().getSize2D()));
        area.setVisible(!text.isEmpty());
    }

    private void start() {
        attempted = true;
        boolean quick = recommended.isSelected();
        String name = project.getText().trim();
        Map<Setting, Integer> values = new EnumMap<>(Setting.class);
        settings.forEach((setting, spinner) -> values.put(setting, read(spinner)));
        int threadCount = read(threads);
        refresh();
        if (!problems(quick, quick ? AnalysisStep.availableFor(kind()) : selected).isEmpty()) {
            (input == null ? folder : project).requestFocusInWindow();
            return;
        }
        onStart.accept(quick
                ? RunPlan.recommended(name, input, useFastqc.isSelected() ? RunPlan.QcTool.FASTQC : RunPlan.QcTool.FASTP, threadCount)
                : RunPlan.chosen(name, input, selected, tools(), values));
    }

    /** Takes a value that was typed but not confirmed with Enter. */
    private static int read(JSpinner spinner) {
        try {
            spinner.commitEdit();
        } catch (ParseException e) {
            ((JSpinner.DefaultEditor) spinner.getEditor()).getTextField().setValue(spinner.getValue());
        }
        return (Integer) spinner.getValue();
    }

    /* ---------- parts ---------- */

    private static JSpinner spinner(int value, int min, int max, String name) {
        JSpinner spinner = new JSpinner(new SpinnerNumberModel(value, min, max, 1));
        spinner.setPreferredSize(Theme.size(84, 32));
        spinner.getAccessibleContext().setAccessibleName(name);
        ((JSpinner.DefaultEditor) spinner.getEditor()).getTextField().getAccessibleContext().setAccessibleName(name);
        return spinner;
    }

    private static JPanel column() {
        JPanel column = new JPanel();
        column.setLayout(new BoxLayout(column, BoxLayout.Y_AXIS));
        column.setOpaque(false);
        return column;
    }

    private static JLabel heading(String text) {
        JLabel label = Theme.label(text, 2, 17f, Theme.INK);
        label.setBorder(Theme.pad(0, 0, 8, 0));
        label.setAlignmentX(Component.LEFT_ALIGNMENT);
        return label;
    }

    private static <T extends JComponent> T left(T component) {
        component.setAlignmentX(Component.LEFT_ALIGNMENT);
        return component;
    }

    /** One stop: the line is drawn on the left, the step and its settings sit beside it. */
    private final class StepRow extends JPanel {
        private final AnalysisStep step;
        private final JLabel title;
        private final JCheckBox box;
        private final JTextArea detail;
        private final JPanel options = new JPanel();
        private boolean on = true;

        StepRow(AnalysisStep step) {
            this.step = step;
            setLayout(new BoxLayout(this, BoxLayout.Y_AXIS));
            setOpaque(false);
            setBorder(Theme.pad(4, 42, 14, 0));
            title = Theme.label(step.title(), 1, 16f, Theme.INK);
            box = new JCheckBox(step.title());
            box.setOpaque(false);
            box.setMargin(new Insets(0, 0, 0, 0));
            box.setBorder(null);
            box.setIconTextGap(UIScale.scale(8));
            Theme.style(box, 1, 16f, Theme.INK);
            box.addActionListener(e -> toggle(step, box.isSelected()));
            detail = Theme.text("", 14f, Theme.INK_2);
            options.setLayout(new BoxLayout(options, BoxLayout.Y_AXIS));
            options.setOpaque(false);
            options.setBorder(Theme.pad(8, 0, 0, 0));
            if (step == AnalysisStep.QUALITY) {
                for (JCheckBox tool : List.of(runFastp, runFastqc)) {
                    tool.setOpaque(false);
                }
                options.add(left(runFastp));
                options.add(left(grid(Setting.FASTP_QUALITY, Setting.FASTP_UNQUALIFIED, Setting.FASTP_LENGTH, Setting.FASTP_THREADS)));
                options.add(left(runFastqc));
                options.add(left(grid(Setting.FASTQC_THREADS)));
            } else {
                Setting[] own = java.util.Arrays.stream(Setting.values()).filter(s -> s.step() == step).toArray(Setting[]::new);
                if (own.length > 0) {
                    options.add(left(grid(own)));
                }
            }
            add(left(title));
            add(left(box));
            add(left(detail));
            add(left(options));
        }

        private JPanel grid(Setting... own) {
            JPanel grid = new JPanel(new GridLayout(0, 2, UIScale.scale(24), UIScale.scale(6)));
            grid.setOpaque(false);
            grid.setBorder(Theme.pad(2, step == AnalysisStep.QUALITY ? 26 : 0, 8, 0));
            for (Setting setting : own) {
                JSpinner spinner = settings.get(setting);
                JLabel label = Theme.label(setting.label() + (setting.unit().isEmpty() ? "" : " (" + setting.unit() + ")"), 0, 14f, Theme.INK);
                label.setLabelFor(spinner);
                String help = setting.help() + " Default " + setting.defaultValue() + ".";
                label.setToolTipText(help);
                spinner.setToolTipText(help);
                ((JSpinner.DefaultEditor) spinner.getEditor()).getTextField().setToolTipText(help);
                spinner.getAccessibleContext().setAccessibleDescription(help);
                JPanel cell = new JPanel(new BorderLayout(UIScale.scale(8), 0));
                cell.setOpaque(false);
                cell.add(label);
                cell.add(spinner, BorderLayout.EAST);
                grid.add(cell);
            }
            return grid;
        }

        void update(boolean quick, Set<AnalysisStep> running) {
            on = running.contains(step);
            boolean available = (quick ? AnalysisStep.availableFor(kind()) : AnalysisStep.choosableFor(kind())).contains(step);
            title.setVisible(quick);
            title.setForeground(on ? Theme.INK : Theme.INK_2);
            box.setVisible(!quick);
            box.setSelected(on);
            box.setEnabled(available);
            options.setVisible(!quick && on && options.getComponentCount() > 0);
            if (step == AnalysisStep.QUALITY) {
                enable(runFastp.isSelected(), Setting.FASTP_QUALITY, Setting.FASTP_UNQUALIFIED, Setting.FASTP_LENGTH, Setting.FASTP_THREADS);
                enable(runFastqc.isSelected(), Setting.FASTQC_THREADS);
            }
            AnalysisStep needed = step.requires(kind());
            String text;
            if (!available) {
                text = AnalysisStep.availableFor(kind()).contains(step) ? "With BAM files, this step runs only with recommended settings." : "Not needed for BAM files.";
            } else if (!quick && on && needed != null && !running.contains(needed)) {
                text = step.tool() + ". Starts from the " + needed.title().toLowerCase() + " output already in Results.";
            } else {
                text = (step == AnalysisStep.QUALITY ? qualityTools(quick) : step.tool()) + ". " + step.description() + (quick ? defaults() : "");
            }
            detail.setText(text);
        }

        private String qualityTools(boolean quick) {
            boolean fastp = quick ? useFastp.isSelected() : runFastp.isSelected();
            boolean fastqc = quick ? useFastqc.isSelected() : runFastqc.isSelected();
            return fastp && fastqc ? "fastp and FastQC" : fastp ? "fastp" : fastqc ? "FastQC" : "No tool chosen";
        }

        private String defaults() {
            return switch (step) {
                case QUALITY -> useFastqc.isSelected() ? "" : " Keeps reads of 15 bases or more with at most 40% of bases below Phred 15.";
                case ALIGNMENT -> " Minimum score 30.";
                case SORTING -> " Uses up to 8 GB of memory.";
                default -> "";
            };
        }

        private void enable(boolean enabled, Setting... own) {
            for (Setting setting : own) {
                settings.get(setting).setEnabled(enabled);
            }
        }

        @Override
        public Dimension getMaximumSize() {
            return new Dimension(Integer.MAX_VALUE, getPreferredSize().height);
        }

        @Override
        protected void paintComponent(Graphics graphics) {
            super.paintComponent(graphics);
            Graphics2D g = (Graphics2D) graphics.create();
            g.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
            Color away = new Color(0xC3CFF5);
            int x = UIScale.scale(14);
            int y = UIScale.scale(15);
            int width = UIScale.scale(7);
            g.setColor(on ? Theme.BLUE : away);
            int top = step.ordinal() == 0 ? y : 0;
            int bottom = step.ordinal() == AnalysisStep.values().length - 1 ? y : getHeight();
            g.fillRect(x - width / 2, top, width, bottom - top);
            double r = UIScale.scale(on ? 9f : 6f);
            Ellipse2D disc = new Ellipse2D.Double(x - r, y - r, r * 2, r * 2);
            g.setColor(Color.WHITE);
            g.fill(disc);
            g.setColor(on ? Theme.INK : away);
            g.setStroke(new BasicStroke(UIScale.scale(on ? 4f : 3f)));
            g.draw(disc);
            g.dispose();
        }
    }

    /** Fills the width of its scroll pane, so text wraps instead of scrolling sideways. */
    private static final class Body extends JPanel implements Scrollable {
        Body() {
            super(new GridBagLayout());
        }

        @Override
        public Dimension getPreferredScrollableViewportSize() {
            return getPreferredSize();
        }

        @Override
        public int getScrollableUnitIncrement(java.awt.Rectangle visible, int orientation, int direction) {
            return UIScale.scale(18);
        }

        @Override
        public int getScrollableBlockIncrement(java.awt.Rectangle visible, int orientation, int direction) {
            return visible.height - UIScale.scale(40);
        }

        @Override
        public boolean getScrollableTracksViewportWidth() {
            return true;
        }

        @Override
        public boolean getScrollableTracksViewportHeight() {
            return false;
        }
    }

    private final class FolderDrop extends TransferHandler {
        @Override
        public boolean canImport(TransferSupport support) {
            return support.isDataFlavorSupported(DataFlavor.javaFileListFlavor);
        }

        @Override
        public boolean importData(TransferSupport support) {
            try {
                List<?> files = new ArrayList<>((List<?>) support.getTransferable().getTransferData(DataFlavor.javaFileListFlavor));
                if (files.isEmpty()) {
                    return false;
                }
                Path dropped = ((File) files.get(0)).toPath();
                setFolder(Files.isDirectory(dropped) ? dropped : dropped.getParent());
                return true;
            } catch (IOException | java.awt.datatransfer.UnsupportedFlavorException e) {
                return false;
            }
        }
    }
}
