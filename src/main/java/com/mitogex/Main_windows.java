package com.mitogex;

import com.formdev.flatlaf.FlatClientProperties;
import com.formdev.flatlaf.util.UIScale;
import java.awt.BasicStroke;
import java.awt.BorderLayout;
import java.awt.CardLayout;
import java.awt.Color;
import java.awt.Component;
import java.awt.Cursor;
import java.awt.Dimension;
import java.awt.FlowLayout;
import java.awt.Graphics;
import java.awt.Graphics2D;
import java.awt.GridBagConstraints;
import java.awt.GridBagLayout;
import java.awt.Rectangle;
import java.awt.RenderingHints;
import java.awt.Toolkit;
import java.awt.event.KeyEvent;
import java.awt.event.MouseAdapter;
import java.awt.event.MouseEvent;
import java.awt.event.WindowAdapter;
import java.awt.event.WindowEvent;
import java.io.IOException;
import java.net.URI;
import java.nio.file.Files;
import java.time.Duration;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.List;
import java.util.concurrent.ExecutionException;
import javax.swing.BoxLayout;
import javax.swing.ButtonGroup;
import javax.swing.DefaultListModel;
import javax.swing.ImageIcon;
import javax.swing.JButton;
import javax.swing.JComponent;
import javax.swing.JFrame;
import javax.swing.JLabel;
import javax.swing.JList;
import javax.swing.JMenu;
import javax.swing.JMenuBar;
import javax.swing.JMenuItem;
import javax.swing.JOptionPane;
import javax.swing.JPanel;
import javax.swing.JScrollPane;
import javax.swing.JTextArea;
import javax.swing.JTextField;
import javax.swing.JToggleButton;
import javax.swing.KeyStroke;
import javax.swing.ListCellRenderer;
import javax.swing.ListSelectionModel;
import javax.swing.SwingUtilities;
import javax.swing.SwingWorker;
import javax.swing.Timer;
import javax.swing.event.DocumentEvent;
import javax.swing.event.DocumentListener;

/** The main window: samples and the running analysis on the rail, reports in the work area. */
public class Main_windows extends JFrame {
    private static final String ALL_SAMPLES = "All samples";
    private static final URI GUIDE = URI.create("https://mitogex.com/welcome.html");
    private static final int SEARCH_FROM = 10;
    private static final String NEW_PLAIN = "background:#14245C;foreground:#FFFFFF;borderColor:#14245C;hoverBackground:#22357C;pressedBackground:#0D1840;"
            + "focusedBackground:#14245C;hoverBorderColor:#22357C;disabledBackground:#2443C4;disabledText:#DFE6FF;disabledBorderColor:#2443C4;margin:8,16,8,16";
    private static final String NEW_CURRENT = "background:#FFFFFF;foreground:#14245C;borderColor:#FFFFFF;hoverBackground:#EDF1FD;pressedBackground:#DDE4F5;"
            + "focusedBackground:#FFFFFF;hoverBorderColor:#FFFFFF;margin:8,16,8,16";

    private final RuntimePaths paths = RuntimePaths.fromCurrentWorkingDirectory();
    private final ReportCatalog catalog = new ReportCatalog(paths.resultsDir());

    private final DefaultListModel<String> model = new DefaultListModel<>();
    private final JList<String> samples = new JList<>(model);
    private final JTextField search = new JTextField();
    private final JButton newAnalysis = Theme.primary("New analysis");
    private final JMenuItem newItem = new JMenuItem("New analysis");
    private final RailRun railRun = new RailRun();

    private final CardLayout cards = new CardLayout();
    private final JPanel work = new JPanel(cards);
    private final CardLayout reportCards = new CardLayout();
    private final JPanel reportBody = new JPanel(reportCards);
    private final JLabel title = Theme.label("", 2, 30f, Theme.INK);
    private final JPanel tabs = new JPanel(new FlowLayout(FlowLayout.LEFT, 0, 0));
    private final JButton browser = Theme.plain("Open in browser");
    private final Message message = new Message();
    private final WebPane web = new WebPane(this::selectSample, this::pageFailed);
    private final RunView runView = new RunView(this::openResults);
    private final NewAnalysisView newView = new NewAnalysisView(paths, this::start, this::showReports);

    private List<String> names = List.of();
    private URI page;
    private String lastTab = "";
    /** The rail entry whose reports are open, or an empty string for the guide. */
    private String shown = ALL_SAMPLES;
    private boolean refilling;
    private String current = "reports";
    private PipelineRun run;

    public Main_windows() {
        super("MitoGEx");
        setIconImage(new ImageIcon(Main_windows.class.getResource("/images/mitogex.png")).getImage());
        setJMenuBar(menuBar());
        add(rail(), BorderLayout.WEST);
        work.add(reports(), "reports");
        work.add(newView, "new");
        work.add(runView, "run");
        work.add(welcome(), "welcome");
        add(work);

        Rectangle screen = java.awt.GraphicsEnvironment.getLocalGraphicsEnvironment().getMaximumWindowBounds();
        setMinimumSize(new Dimension(Math.min(screen.width, UIScale.scale(1000)), Math.min(screen.height, UIScale.scale(640))));
        setSize(Math.min(screen.width, UIScale.scale(1440)), Math.min(screen.height, UIScale.scale(900)));
        setLocationRelativeTo(null);
        setDefaultCloseOperation(DO_NOTHING_ON_CLOSE);
        addWindowListener(new WindowAdapter() {
            @Override
            public void windowClosing(WindowEvent e) {
                exit();
            }
        });
        reload();
        addWindowListener(new WindowAdapter() {
            @Override
            public void windowOpened(WindowEvent e) {
                (names.isEmpty() ? newAnalysis : samples).requestFocusInWindow();
            }
        });
    }

    /* ---------- rail ---------- */

    private JComponent rail() {
        JPanel rail = new JPanel(new BorderLayout());
        rail.setBackground(Theme.BLUE);
        rail.setPreferredSize(Theme.size(270, 600));
        rail.setBorder(Theme.pad(22, 20, 20, 20));

        JPanel top = new JPanel();
        top.setLayout(new BoxLayout(top, BoxLayout.Y_AXIS));
        top.setOpaque(false);
        JLabel wordmark = Theme.label("MitoGEx", 2, 26f, Color.WHITE);
        newAnalysis.addActionListener(e -> showNewAnalysis());
        newAnalysis.setMaximumSize(new Dimension(Integer.MAX_VALUE, UIScale.scale(42)));
        JLabel heading = Theme.label("Samples", 1, 15f, Theme.RAIL_MUTED);
        heading.setLabelFor(samples);
        search.putClientProperty(FlatClientProperties.PLACEHOLDER_TEXT, "Find a sample");
        search.putClientProperty(FlatClientProperties.TEXT_FIELD_SHOW_CLEAR_BUTTON, true);
        search.setPreferredSize(Theme.size(220, 36));
        search.setMaximumSize(new Dimension(Integer.MAX_VALUE, UIScale.scale(36)));
        search.getAccessibleContext().setAccessibleName("Find a sample");
        search.getDocument().addDocumentListener(new DocumentListener() {
            @Override
            public void insertUpdate(DocumentEvent e) {
                filterSamples();
            }

            @Override
            public void removeUpdate(DocumentEvent e) {
                filterSamples();
            }

            @Override
            public void changedUpdate(DocumentEvent e) {
                filterSamples();
            }
        });
        for (JComponent part : List.of(wordmark, newAnalysis, heading, search)) {
            part.setAlignmentX(Component.LEFT_ALIGNMENT);
        }
        top.add(wordmark);
        top.add(Theme.gap(0, 18));
        top.add(newAnalysis);
        top.add(Theme.gap(0, 24));
        top.add(heading);
        top.add(Theme.gap(0, 6));
        top.add(search);
        top.add(Theme.gap(0, 6));
        rail.add(top, BorderLayout.NORTH);

        samples.setOpaque(false);
        samples.setSelectionMode(ListSelectionModel.SINGLE_SELECTION);
        samples.setCellRenderer(new SampleCell());
        samples.setFixedCellHeight(UIScale.scale(38));
        samples.getAccessibleContext().setAccessibleName("Samples");
        samples.addListSelectionListener(e -> {
            if (!refilling && !e.getValueIsAdjusting() && samples.getSelectedValue() != null) {
                openSelection();
            }
        });
        // Choosing the current sample again leaves the new-analysis or run page.
        samples.addMouseListener(new MouseAdapter() {
            @Override
            public void mouseClicked(MouseEvent e) {
                if (samples.getSelectedValue() != null) {
                    showReports();
                }
            }
        });
        JScrollPane scroll = new JScrollPane(samples, JScrollPane.VERTICAL_SCROLLBAR_AS_NEEDED, JScrollPane.HORIZONTAL_SCROLLBAR_NEVER);
        scroll.setBorder(null);
        scroll.setOpaque(false);
        scroll.getViewport().setOpaque(false);
        scroll.getVerticalScrollBar().putClientProperty(FlatClientProperties.STYLE, "track:#355BF1;thumb:#8CA3F8;hoverThumbColor:#FFFFFF;hoverTrackColor:#355BF1");
        rail.add(scroll);
        rail.add(railRun, BorderLayout.SOUTH);
        return rail;
    }

    private void loadSamples() {
        names = catalog.samples();
        search.setVisible(names.size() > SEARCH_FROM);
        filterSamples();
    }

    /** Refills the list without opening anything: a finished run or a search must not move the reader. */
    private void filterSamples() {
        String words = search.isVisible() ? search.getText().trim().toLowerCase() : "";
        refilling = true;
        model.clear();
        if (!names.isEmpty()) {
            model.addElement(ALL_SAMPLES);
            names.stream().filter(n -> n.toLowerCase().contains(words)).forEach(model::addElement);
        }
        if (model.contains(shown)) {
            samples.setSelectedValue(shown, true);
        }
        refilling = false;
    }

    private void selectSample(String name) {
        if (!model.contains(name)) {
            search.setText("");
        }
        if (name.equals(samples.getSelectedValue())) {
            openSelection();
        } else {
            samples.setSelectedValue(name, true);
        }
    }

    /** Changes the page and marks it on the rail: a sample, New analysis, or the run. */
    private void go(String card) {
        current = card;
        cards.show(work, card);
        newAnalysis.putClientProperty(FlatClientProperties.STYLE, card.equals("new") ? NEW_CURRENT : NEW_PLAIN);
        samples.repaint();
        railRun.refresh();
    }

    /* ---------- reports ---------- */

    private JComponent reports() {
        JPanel panel = new JPanel(new BorderLayout());
        panel.setBackground(Color.WHITE);
        JPanel head = new JPanel(new BorderLayout());
        head.setOpaque(false);
        head.setBorder(Theme.pad(20, 32, 10, 24));
        JPanel actions = new JPanel(new FlowLayout(FlowLayout.RIGHT, UIScale.scale(8), 0));
        actions.setOpaque(false);
        JButton share = Theme.plain("Share online");
        share.addActionListener(e -> share());
        browser.addActionListener(e -> ExternalLinks.open(this, page.getScheme().equals("file") ? ReportCatalog.standalone(java.nio.file.Path.of(page)).toUri() : page));
        actions.add(browser);
        actions.add(share);
        head.add(title);
        head.add(actions, BorderLayout.EAST);
        tabs.setOpaque(false);
        tabs.setBorder(Theme.pad(0, 18, 0, 0));
        JPanel top = new JPanel(new BorderLayout());
        top.setOpaque(false);
        top.add(head, BorderLayout.NORTH);
        top.add(tabs);
        panel.add(top, BorderLayout.NORTH);
        reportBody.setOpaque(false);
        reportBody.add(web, "web");
        reportBody.add(message, "message");
        panel.add(reportBody);
        return panel;
    }

    private void openSelection() {
        loadReports(samples.getSelectedValue());
        showReports();
    }

    private void loadReports(String name) {
        shown = name;
        List<ReportCatalog.Report> reports = name.equals(ALL_SAMPLES) ? catalog.forAllSamples() : catalog.forSample(name);
        title.setText(name);
        tabs.removeAll();
        ButtonGroup group = new ButtonGroup();
        // Stay on the same report when moving between samples.
        ReportCatalog.Report open = reports.stream().filter(r -> r.title().equals(lastTab)).findFirst().orElse(reports.get(0));
        for (ReportCatalog.Report report : reports) {
            JToggleButton tab = new JToggleButton(report.title(), report == open);
            tab.putClientProperty(FlatClientProperties.BUTTON_TYPE, FlatClientProperties.BUTTON_TYPE_TAB);
            tab.putClientProperty(FlatClientProperties.STYLE, "margin:8,14,10,14");
            tab.setFont(Theme.font(1, UIScale.scale(16f)));
            tab.setForeground(report.exists() ? Theme.INK : Theme.INK_2);
            tab.addActionListener(e -> openReport(report));
            group.add(tab);
            tabs.add(tab);
        }
        tabs.revalidate();
        tabs.repaint();
        openReport(open);
    }

    private void openReport(ReportCatalog.Report report) {
        lastTab = report.title();
        page = report.file().toUri();
        browser.setEnabled(report.exists());
        if (report.exists()) {
            web.show(page);
            reportCards.show(reportBody, "web");
        } else {
            message.set("There is no " + report.title().toLowerCase() + " report yet", report.missing(), null, null);
            reportCards.show(reportBody, "message");
        }
    }

    private void pageFailed() {
        boolean guide = GUIDE.equals(page);
        message.set(guide ? "The guide could not be loaded" : "This report could not be opened",
                guide ? "It is on mitogex.com, so this computer needs an internet connection to show it." : "The file may be damaged. Choose File > Rebuild report pages, or run the step again.", null, null);
        reportCards.show(reportBody, "message");
    }

    private void showReports() {
        go(names.isEmpty() && !GUIDE.equals(page) ? "welcome" : "reports");
    }

    private void showGuide() {
        page = GUIDE;
        title.setText("Getting started");
        tabs.removeAll();
        tabs.revalidate();
        browser.setEnabled(true);
        shown = "";
        samples.clearSelection();
        web.show(GUIDE);
        reportCards.show(reportBody, "web");
        go("reports");
    }

    private JComponent welcome() {
        Message welcome = new Message();
        welcome.set("Start with a folder of sequencing files",
                "Choose a folder with paired FASTQ or BAM files. Every sample travels the line below, then appears on the left with its reports.",
                "New analysis", this::showNewAnalysis);
        RouteView route = new RouteView(false);
        route.setStops(java.util.Arrays.stream(AnalysisStep.values()).map(s -> new RouteView.Stop(s.title(), s.tool() + ". " + s.description(), null)).toList());
        welcome.addBelow(route);
        return welcome;
    }

    /* ---------- runs ---------- */

    private void showNewAnalysis() {
        if (run != null && run.outcome() == PipelineRun.Outcome.RUNNING) {
            showRun();
            return;
        }
        newView.prepare(names.size());
        go("new");
    }

    private void showRun() {
        railRun.seen();
        go("run");
    }

    private void start(RunPlan plan) {
        try {
            run = new PipelineRun(plan, paths, new PipelineRun.Listener() {
                @Override
                public void changed(PipelineRun changed) {
                    SwingUtilities.invokeLater(() -> runChanged(changed));
                }

                @Override
                public void output(String line) {
                    runView.append(line);
                }
            });
        } catch (IOException e) {
            JOptionPane.showMessageDialog(this, "The log file could not be created in " + paths.logsDir() + ".\nCheck that you can write to that folder, then start again.\n" + e.getMessage(),
                    "Analysis not started", JOptionPane.ERROR_MESSAGE);
            return;
        }
        runView.show(run);
        railRun.show(run);
        setRunning(true);
        showRun();
        run.start();
    }

    private void runChanged(PipelineRun changed) {
        runView.refresh();
        railRun.refresh();
        if (changed.outcome() != PipelineRun.Outcome.RUNNING) {
            setRunning(false);
            loadSamples();
            if (!reportBody.isShowing() && !names.isEmpty()) {
                // Have the new results ready behind the page that is open now.
                loadReports(model.contains(shown) ? shown : ALL_SAMPLES);
                filterSamples();
            }
            if (!runView.isShowing()) {
                railRun.callAttention();
                Toolkit.getDefaultToolkit().beep();
            }
        }
    }

    private void setRunning(boolean running) {
        for (JComponent control : List.of(newAnalysis, newItem)) {
            control.setEnabled(!running);
            control.setToolTipText(running ? "One analysis runs at a time. Stop or finish the current one first." : null);
        }
    }

    private void openResults(PipelineRun finished) {
        railRun.show(null);
        reload();
    }

    /* ---------- menu ---------- */

    private JMenuBar menuBar() {
        int ctrl = Toolkit.getDefaultToolkit().getMenuShortcutKeyMaskEx();
        JMenu file = new JMenu("File");
        file.setMnemonic('F');
        newItem.addActionListener(e -> showNewAnalysis());
        newItem.setAccelerator(KeyStroke.getKeyStroke(KeyEvent.VK_N, ctrl));
        file.add(newItem);
        file.add(item("Share online", this::share, null));
        file.addSeparator();
        file.add(item("Reload samples", this::reload, KeyStroke.getKeyStroke(KeyEvent.VK_F5, 0)));
        file.add(item("Rebuild report pages", this::rebuildPages, null));
        file.add(item("Open results folder", () -> ExternalLinks.open(this, paths.resultsDir()), null));
        file.addSeparator();
        file.add(item("Exit", this::exit, KeyStroke.getKeyStroke(KeyEvent.VK_Q, ctrl)));
        JMenu help = new JMenu("Help");
        help.setMnemonic('H');
        help.add(item("Getting started guide", this::showGuide, KeyStroke.getKeyStroke(KeyEvent.VK_F1, 0)));
        JMenuBar bar = new JMenuBar();
        bar.add(file);
        bar.add(help);
        return bar;
    }

    private static JMenuItem item(String text, Runnable action, KeyStroke key) {
        JMenuItem item = new JMenuItem(text);
        item.addActionListener(e -> action.run());
        item.setAccelerator(key);
        return item;
    }

    private void reload() {
        loadSamples();
        if (!names.isEmpty() && !shown.isEmpty()) {
            loadReports(names.contains(shown) ? shown : ALL_SAMPLES);
        }
        showReports();
    }

    private void share() {
        if (names.isEmpty()) {
            JOptionPane.showMessageDialog(this, "There are no reports to share yet. Finish an analysis first.", "Nothing to share", JOptionPane.INFORMATION_MESSAGE);
            return;
        }
        new ShareDialog(this, paths, run == null ? "" : run.plan().project()).setVisible(true);
    }

    private void rebuildPages() {
        RunPlan.Command command = RunPlan.rebuildPages(paths);
        if (!Files.isRegularFile(paths.script("Web/report_lib.sh"))) {
            JOptionPane.showMessageDialog(this, "The report scripts in " + paths.scriptsDir() + " are older than this version of MitoGEx.\nInstall the current scripts, then rebuild the pages.",
                    "Report scripts are out of date", JOptionPane.WARNING_MESSAGE);
            return;
        }
        setCursor(Cursor.getPredefinedCursor(Cursor.WAIT_CURSOR));
        new SwingWorker<String, Void>() {
            @Override
            protected String doInBackground() throws Exception {
                Deque<String> last = new ArrayDeque<>();
                boolean success = new CommandRunner().run(command.arguments(), command.directory(), Duration.ofHours(1), null, line -> {
                    last.add(line);
                    if (last.size() > 5) {
                        last.remove();
                    }
                }, process -> { }).success();
                return success ? null : String.join("\n", last);
            }

            @Override
            protected void done() {
                setCursor(Cursor.getDefaultCursor());
                try {
                    String problem = get();
                    reload();
                    if (problem != null) {
                        JOptionPane.showMessageDialog(Main_windows.this, "Some report pages could not be written.\n" + problem, "Pages not rebuilt", JOptionPane.ERROR_MESSAGE);
                    }
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                } catch (ExecutionException e) {
                    JOptionPane.showMessageDialog(Main_windows.this, "The report pages could not be written.\n" + e.getCause().getMessage(), "Pages not rebuilt", JOptionPane.ERROR_MESSAGE);
                }
            }
        }.execute();
    }

    private void exit() {
        if (run != null && run.outcome() == PipelineRun.Outcome.RUNNING) {
            Object[] options = {"Stop and exit", "Keep running"};
            int choice = JOptionPane.showOptionDialog(this, "The analysis of " + run.plan().project() + " is still running.\nClosing MitoGEx stops it.",
                    "Analysis is running", JOptionPane.DEFAULT_OPTION, JOptionPane.WARNING_MESSAGE, null, options, options[1]);
            if (choice != 0) {
                return;
            }
            run.stop();
        }
        dispose();
        System.exit(0);
    }

    /* ---------- parts ---------- */

    /** Rail entry: white pill for the current one, as in the report pages. */
    private final class SampleCell extends JLabel implements ListCellRenderer<String> {
        private boolean selected;
        private boolean focused;

        SampleCell() {
            setBorder(Theme.pad(0, 12, 0, 12));
        }

        @Override
        public Component getListCellRendererComponent(JList<? extends String> list, String value, int index, boolean selected, boolean focused) {
            // The pill says "you are here", so it leaves when another page is open.
            selected &= current.equals("reports");
            this.selected = selected;
            this.focused = focused;
            setText(value);
            Theme.style(this, selected ? 2 : 0, 15f, selected ? Theme.INK : Color.WHITE);
            setToolTipText(value.length() > 24 ? value : null);
            return this;
        }

        @Override
        protected void paintComponent(Graphics graphics) {
            Graphics2D g = (Graphics2D) graphics.create();
            g.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
            int arc = UIScale.scale(12);
            if (selected) {
                g.setColor(Color.WHITE);
                g.fillRoundRect(0, 0, getWidth(), getHeight(), arc, arc);
            }
            if (focused) {
                g.setColor(selected ? Theme.INK : Color.WHITE);
                g.setStroke(new BasicStroke(UIScale.scale(2f)));
                int inset = UIScale.scale(2);
                g.drawRoundRect(inset, inset, getWidth() - 2 * inset - 1, getHeight() - 2 * inset - 1, arc - inset, arc - inset);
            }
            g.dispose();
            super.paintComponent(graphics);
        }
    }

    /** The run on the rail. A finished run stays outlined until someone looks at it. */
    private final class RailRun extends JPanel {
        private final JButton open = new JButton();
        private final RouteView route = new RouteView(true);
        private PipelineRun shown;
        private boolean attention;

        RailRun() {
            super(new BorderLayout());
            setOpaque(false);
            setVisible(false);
            setBorder(Theme.pad(12, 10, 10, 6));
            open.setHorizontalAlignment(JButton.LEFT);
            open.setFont(Theme.font(2, UIScale.scale(15f)));
            open.addActionListener(e -> showRun());
            add(open, BorderLayout.NORTH);
            add(route);
            route.setCursor(Cursor.getPredefinedCursor(Cursor.HAND_CURSOR));
            route.addMouseListener(new MouseAdapter() {
                @Override
                public void mouseClicked(MouseEvent e) {
                    showRun();
                }
            });
            new Timer(30_000, e -> refresh()).start();
        }

        void show(PipelineRun run) {
            shown = run;
            attention = false;
            setVisible(run != null);
            refresh();
        }

        void refresh() {
            if (shown == null) {
                return;
            }
            String word = switch (shown.outcome()) {
                case RUNNING -> "Running: ";
                case FINISHED -> "Finished: ";
                case FAILED -> "Failed: ";
                case STOPPED -> "Stopped: ";
            };
            open.setText(word + shown.plan().project());
            open.setToolTipText("Show the run and its output");
            open.putClientProperty(FlatClientProperties.STYLE, "background:" + (current.equals("run") ? "#2443C4" : "#355BF1")
                    + ";foreground:#FFFFFF;borderWidth:0;hoverBackground:#2443C4;pressedBackground:#2443C4;focusedBackground:#2443C4;margin:4,4,4,4");
            route.setStops(RouteView.stopsOf(shown));
            repaint();
        }

        void callAttention() {
            attention = true;
            repaint();
        }

        void seen() {
            attention = false;
            repaint();
        }

        @Override
        protected void paintComponent(Graphics graphics) {
            super.paintComponent(graphics);
            if (current.equals("run") && shown != null) {
                Graphics2D g = (Graphics2D) graphics.create();
                g.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
                g.setColor(Theme.BLUE_DEEP);
                g.fillRoundRect(0, 0, getWidth(), getHeight(), UIScale.scale(12), UIScale.scale(12));
                g.dispose();
            }
            if (attention) {
                Graphics2D g = (Graphics2D) graphics.create();
                g.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
                g.setColor(Color.WHITE);
                g.setStroke(new BasicStroke(UIScale.scale(3f)));
                int inset = UIScale.scale(2);
                g.drawRoundRect(inset, inset, getWidth() - 2 * inset, getHeight() - 2 * inset, UIScale.scale(12), UIScale.scale(12));
                g.dispose();
            }
        }
    }

    /** A page that says what is missing and what to do about it. */
    private static final class Message extends JPanel {
        private final JLabel heading = Theme.label("", 2, 24f, Theme.INK);
        private final JTextArea text = Theme.text("", 16f, Theme.INK);
        private final JButton action = Theme.primary("");
        private Runnable onAction = () -> { };
        private final JPanel rest = new JPanel(new BorderLayout());

        Message() {
            super(new GridBagLayout());
            setBackground(Color.WHITE);
            setBorder(Theme.pad(40, 32, 32, 32));
            text.setColumns(48);
            action.addActionListener(e -> onAction.run());
            GridBagConstraints c = new GridBagConstraints();
            c.gridx = 0;
            c.anchor = GridBagConstraints.WEST;
            c.insets = Theme.pad(0, 0, 12, 0).getBorderInsets(null);
            add(heading, c);
            add(text, c);
            c.insets = Theme.pad(10, 0, 0, 0).getBorderInsets(null);
            add(action, c);
            c.weightx = 1;
            c.weighty = 1;
            c.fill = GridBagConstraints.BOTH;
            c.insets = Theme.pad(32, 0, 0, 0).getBorderInsets(null);
            rest.setOpaque(false);
            add(rest, c);
        }

        void addBelow(JComponent component) {
            rest.add(component, BorderLayout.NORTH);
        }

        void set(String title, String body, String button, Runnable onAction) {
            heading.setText(title);
            text.setText(body);
            action.setVisible(button != null);
            action.setText(button);
            this.onAction = onAction == null ? () -> { } : onAction;
            revalidate();
        }
    }
}
