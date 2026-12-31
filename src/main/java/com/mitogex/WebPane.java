package com.mitogex;

import java.awt.BorderLayout;
import java.io.IOException;
import java.net.URI;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Base64;
import java.util.function.Consumer;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javafx.application.Platform;
import javafx.concurrent.Worker;
import javafx.embed.swing.JFXPanel;
import javafx.print.PrinterJob;
import javafx.scene.Scene;
import javafx.scene.web.WebEngine;
import javafx.scene.web.WebView;
import javax.swing.JFileChooser;
import javax.swing.JOptionPane;
import javax.swing.JPanel;
import javax.swing.SwingUtilities;
import netscape.javascript.JSObject;

/** Shows report pages. Links to other samples go back to the window, links to the web open a browser. */
final class WebPane extends JPanel {
    private static final Pattern SAMPLE_PAGE = Pattern.compile("^file:.*/Results/Web/sample_(.+)\\.html(?:#.*)?$");

    private static boolean fontsLoaded;

    private final Consumer<String> onSample;
    private final Runnable onFailure;
    // JavaFX only keeps a weak reference to objects handed to a page.
    private final Host host = new Host();
    private WebEngine engine;
    private String wanted;

    /** Starts JavaFX and its web engine beside the window. Built one after the other, the first report waits for both. */
    static void preload() {
        Thread thread = new Thread(() -> {
            try {
                Platform.startup(() -> {
                    loadFonts();
                    new WebView().getEngine().loadContent("<p>MitoGEx</p>");
                });
            } catch (IllegalStateException e) {
                // The window was quicker and has started JavaFX itself.
            }
        }, "mitogex-javafx");
        thread.setDaemon(true);
        thread.start();
    }

    /** Call on the JavaFX thread before any WebView is made: WebKit does not look again for a font it once missed. */
    private static void loadFonts() {
        if (!fontsLoaded) {
            for (String face : new String[] {"Regular", "Medium", "Bold"}) {
                javafx.scene.text.Font.loadFont(WebPane.class.getResourceAsStream("/fonts/FiraSans-" + face + ".ttf"), 14);
            }
            fontsLoaded = true;
        }
    }

    WebPane(Consumer<String> onSample, Runnable onFailure) {
        super(new BorderLayout());
        this.onSample = onSample;
        this.onFailure = onFailure;
        JFXPanel panel = new JFXPanel();
        add(panel);
        Platform.setImplicitExit(false);
        Platform.runLater(() -> {
            loadFonts();
            WebView view = new WebView();
            engine = view.getEngine();
            engine.locationProperty().addListener((property, old, location) -> followed(location));
            engine.setCreatePopupHandler(features -> {
                WebEngine popup = new WebEngine();
                popup.locationProperty().addListener((property, old, location) -> {
                    if (!location.isEmpty() && !location.equals("about:blank")) {
                        Platform.runLater(() -> popup.getLoadWorker().cancel());
                        browse(location);
                    }
                });
                return popup;
            });
            engine.getLoadWorker().stateProperty().addListener((property, old, state) -> {
                if (state == Worker.State.SUCCEEDED && ownPage(engine.getLocation())) {
                    ((JSObject) engine.executeScript("window")).setMember("mitogexHost", host);
                } else if (state == Worker.State.FAILED) {
                    SwingUtilities.invokeLater(this.onFailure);
                }
            });
            panel.setScene(new Scene(view));
            if (wanted != null) {
                engine.load(wanted);
            }
        });
    }

    void show(URI page) {
        Platform.runLater(() -> {
            wanted = page.toString();
            if (engine != null) {
                engine.load(wanted);
            }
        });
    }

    private void followed(String location) {
        Matcher sample = SAMPLE_PAGE.matcher(location);
        if (sample.matches()) {
            Platform.runLater(() -> engine.getLoadWorker().cancel());
            String name = URI.create(location).getPath().replaceAll("^.*/sample_(.+)\\.html$", "$1");
            SwingUtilities.invokeLater(() -> onSample.accept(name));
        } else if (location.startsWith("http") && wanted != null && wanted.startsWith("file:")) {
            Platform.runLater(() -> {
                engine.getLoadWorker().cancel();
                engine.load(wanted);
            });
            browse(location);
        }
    }

    private void browse(String location) {
        SwingUtilities.invokeLater(() -> ExternalLinks.open(this, URI.create(location)));
    }

    /** Saving and copying is offered to MitoGEx pages only, not to third-party reports or web sites. */
    private static boolean ownPage(String location) {
        return location.startsWith("file:") && (location.contains("/Results/Web/") || location.contains("/Results/Phylogenetic/"));
    }

    /** What a report page can ask the app to do, because a WebView cannot download files. */
    public final class Host {
        public void save(String name, String base64) {
            byte[] content = Base64.getDecoder().decode(base64);
            SwingUtilities.invokeLater(() -> {
                JFileChooser chooser = new JFileChooser();
                chooser.setDialogTitle("Save " + name);
                chooser.setSelectedFile(new java.io.File(Path.of(name).getFileName().toString()));
                if (chooser.showSaveDialog(WebPane.this) != JFileChooser.APPROVE_OPTION) {
                    return;
                }
                Path file = chooser.getSelectedFile().toPath();
                if (Files.exists(file) && JOptionPane.showConfirmDialog(WebPane.this, file.getFileName() + " already exists. Replace it?",
                        "Replace file", JOptionPane.OK_CANCEL_OPTION) != JOptionPane.OK_OPTION) {
                    return;
                }
                try {
                    Files.write(file, content);
                } catch (IOException e) {
                    JOptionPane.showMessageDialog(WebPane.this, "The file could not be saved. Choose another folder.\n" + e.getMessage(),
                            "File not saved", JOptionPane.ERROR_MESSAGE);
                }
            });
        }

        public void copy(String text) {
            SwingUtilities.invokeLater(() -> ExternalLinks.copy(text));
        }

        public void print() {
            Platform.runLater(() -> {
                PrinterJob job = PrinterJob.createPrinterJob();
                if (job == null) {
                    SwingUtilities.invokeLater(() -> JOptionPane.showMessageDialog(WebPane.this,
                            "No printer is set up. Choose Open in browser, then print or save as PDF there.", "No printer", JOptionPane.INFORMATION_MESSAGE));
                } else if (job.showPrintDialog(null)) {
                    engine.print(job);
                    job.endJob();
                }
            });
        }
    }
}
