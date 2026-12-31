package com.mitogex;

import java.awt.Component;
import java.awt.Desktop;
import java.awt.Toolkit;
import java.awt.datatransfer.StringSelection;
import java.io.IOException;
import java.net.URI;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import javax.swing.JOptionPane;

/** Opens pages and folders outside the app. Containers and WSL often have no browser, so it falls back to copying. */
final class ExternalLinks {
    private ExternalLinks() {
    }

    static void open(Component parent, URI target) {
        try {
            if (Desktop.isDesktopSupported() && Desktop.getDesktop().isSupported(Desktop.Action.BROWSE)) {
                Desktop.getDesktop().browse(target);
                return;
            }
        } catch (IOException | UnsupportedOperationException | SecurityException e) {
            // Try the command line openers below.
        }
        if (launch(target.toString())) {
            return;
        }
        copy(target.toString());
        JOptionPane.showMessageDialog(parent, "No browser was found on this computer.\nThe address is copied, so you can paste it into a browser elsewhere:\n" + target,
                "Address copied", JOptionPane.INFORMATION_MESSAGE);
    }

    /** Opens a file or folder with whatever the desktop uses for it. */
    static void open(Component parent, Path target) {
        try {
            if (Desktop.isDesktopSupported() && Desktop.getDesktop().isSupported(Desktop.Action.OPEN)) {
                Desktop.getDesktop().open(target.toFile());
                return;
            }
        } catch (IOException | IllegalArgumentException | UnsupportedOperationException e) {
            // Try the command line openers below.
        }
        if (!launch(target.toString())) {
            copy(target.toString());
            JOptionPane.showMessageDialog(parent, "Nothing on this computer could open it. The location is copied:\n" + target,
                    "Location copied", JOptionPane.INFORMATION_MESSAGE);
        }
    }

    private static boolean launch(String target) {
        for (String opener : List.of("wslview", "xdg-open")) {
            if (onPath(opener)) {
                try {
                    new ProcessBuilder(opener, target).redirectErrorStream(true).redirectOutput(ProcessBuilder.Redirect.DISCARD).start();
                    return true;
                } catch (IOException e) {
                    // Try the next one.
                }
            }
        }
        return false;
    }

    static void copy(String text) {
        Toolkit.getDefaultToolkit().getSystemClipboard().setContents(new StringSelection(text), null);
    }

    private static boolean onPath(String command) {
        String path = System.getenv("PATH");
        return path != null && List.of(path.split(java.io.File.pathSeparator)).stream().anyMatch(d -> !d.isEmpty() && Files.isExecutable(Path.of(d, command)));
    }
}
