package com.mitogex;

import com.formdev.flatlaf.util.UIScale;
import java.awt.BasicStroke;
import java.awt.Color;
import java.awt.Dimension;
import java.awt.FontMetrics;
import java.awt.Graphics;
import java.awt.Graphics2D;
import java.awt.RenderingHints;
import java.awt.geom.Ellipse2D;
import java.awt.geom.Line2D;
import java.awt.geom.Path2D;
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;
import javax.accessibility.AccessibleContext;
import javax.accessibility.AccessibleRole;
import javax.swing.JComponent;

/** A run drawn as a line with one stop per step. Filled stops are done, the ring is where the run is now, small ones were not run. */
final class RouteView extends JComponent {
    /** @param state null for a plan that has not started */
    record Stop(String name, String note, PipelineRun.State state) {
    }

    private final boolean onRail;
    private List<Stop> stops = List.of();

    RouteView(boolean onRail) {
        this.onRail = onRail;
        setFont(Theme.font(0, UIScale.scale(onRail ? 14f : 16f)));
    }

    static List<Stop> stopsOf(PipelineRun run) {
        List<Stop> stops = new ArrayList<>();
        run.states().forEach((step, state) -> stops.add(new Stop(step.title(), run.note(step), state)));
        return stops;
    }

    void setStops(List<Stop> stops) {
        this.stops = List.copyOf(stops);
        getAccessibleContext().setAccessibleDescription(stops.stream()
                .map(s -> s.state() == null ? s.name() : s.name() + ", " + word(s.state())).collect(Collectors.joining(". ")));
        revalidate();
        repaint();
    }

    static String word(PipelineRun.State state) {
        return switch (state) {
            case WAITING -> "waiting";
            case RUNNING -> "running";
            case DONE -> "done";
            case FAILED -> "failed";
            case SKIPPED -> "not run";
        };
    }

    private int pitch() {
        return UIScale.scale(onRail ? 27 : 58);
    }

    @Override
    public Dimension getPreferredSize() {
        return new Dimension(UIScale.scale(onRail ? 220 : 300), stops.size() * pitch() + UIScale.scale(4));
    }

    @Override
    protected void paintComponent(Graphics graphics) {
        Graphics2D g = (Graphics2D) graphics.create();
        g.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
        g.setRenderingHint(RenderingHints.KEY_TEXT_ANTIALIASING, RenderingHints.VALUE_TEXT_ANTIALIAS_ON);
        g.setRenderingHint(RenderingHints.KEY_STROKE_CONTROL, RenderingHints.VALUE_STROKE_PURE);
        Color line = onRail ? Color.WHITE : Theme.BLUE;
        Color ahead = onRail ? new Color(0x8CA3F8) : new Color(0xC3CFF5);
        Color ground = onRail ? Theme.BLUE : Color.WHITE;
        double r = UIScale.scale(onRail ? 6.5f : 10f);
        double x = r + UIScale.scale(3f);
        float width = UIScale.scale(onRail ? 4f : 7f);
        int first = pitch() / 2;

        for (int i = 1; i < stops.size(); i++) {
            boolean reached = stops.get(i).state() != PipelineRun.State.WAITING && stops.get(i).state() != PipelineRun.State.SKIPPED;
            g.setColor(reached ? line : ahead);
            g.setStroke(new BasicStroke(width, BasicStroke.CAP_BUTT, BasicStroke.JOIN_ROUND));
            g.draw(new Line2D.Double(x, first + (i - 1) * pitch(), x, first + i * pitch()));
        }
        for (int i = 0; i < stops.size(); i++) {
            Stop stop = stops.get(i);
            double y = first + i * pitch();
            boolean active = stop.state() == PipelineRun.State.RUNNING || stop.state() == PipelineRun.State.FAILED;
            double radius = active ? r * 1.25 : stop.state() == PipelineRun.State.SKIPPED ? r * .55 : r;
            Ellipse2D disc = new Ellipse2D.Double(x - radius, y - radius, radius * 2, radius * 2);
            boolean failed = stop.state() == PipelineRun.State.FAILED;
            g.setColor(failed ? (onRail ? Color.WHITE : Theme.HARM) : stop.state() == PipelineRun.State.DONE ? line : ground);
            g.fill(disc);
            g.setColor(failed ? (onRail ? Color.WHITE : Theme.HARM) : stop.state() == PipelineRun.State.WAITING || stop.state() == PipelineRun.State.SKIPPED ? ahead : line);
            g.setStroke(new BasicStroke(UIScale.scale(onRail ? 2.5f : 4f)));
            g.draw(disc);
            mark(g, stop.state(), x, y, radius, ground);

            int textX = (int) (x + r + UIScale.scale(onRail ? 12 : 18));
            boolean quiet = stop.state() == PipelineRun.State.WAITING || stop.state() == PipelineRun.State.SKIPPED;
            g.setFont(Theme.font(active ? 2 : onRail ? 0 : 1, getFont().getSize2D()));
            g.setColor(onRail ? (quiet ? Theme.RAIL_MUTED : Color.WHITE) : quiet ? Theme.INK_2 : failed ? Theme.HARM : Theme.INK);
            FontMetrics metrics = g.getFontMetrics();
            if (onRail) {
                g.drawString(stop.name() + (failed ? ", failed" : ""), textX, (int) y + (metrics.getAscent() - metrics.getDescent()) / 2);
            } else {
                g.drawString(stop.name(), textX, (int) y - UIScale.scale(1));
                g.setFont(Theme.font(0, UIScale.scale(13f)));
                g.setColor(failed ? Theme.HARM : Theme.INK_2);
                String word = stop.state() == null ? " " : word(stop.state());
                g.drawString(stop.note().isEmpty() ? Character.toUpperCase(word.charAt(0)) + word.substring(1) : stop.note(), textX, (int) y + UIScale.scale(16));
            }
        }
        g.dispose();
    }

    private void mark(Graphics2D g, PipelineRun.State state, double x, double y, double r, Color ground) {
        if (state == PipelineRun.State.DONE) {
            Path2D tick = new Path2D.Double();
            tick.moveTo(x - r * .45, y + r * .02);
            tick.lineTo(x - r * .1, y + r * .4);
            tick.lineTo(x + r * .5, y - r * .38);
            g.setColor(ground);
            g.setStroke(new BasicStroke(UIScale.scale(onRail ? 1.8f : 2.6f), BasicStroke.CAP_ROUND, BasicStroke.JOIN_ROUND));
            g.draw(tick);
        } else if (state == PipelineRun.State.FAILED) {
            double d = r * .38;
            g.setColor(onRail ? Theme.HARM : Color.WHITE);
            g.setStroke(new BasicStroke(UIScale.scale(onRail ? 2f : 2.8f), BasicStroke.CAP_ROUND, BasicStroke.JOIN_ROUND));
            g.draw(new Line2D.Double(x - d, y - d, x + d, y + d));
            g.draw(new Line2D.Double(x - d, y + d, x + d, y - d));
        } else if (state == PipelineRun.State.RUNNING) {
            g.setColor(onRail ? Color.WHITE : Theme.BLUE);
            double d = r * .38;
            g.fill(new Ellipse2D.Double(x - d, y - d, d * 2, d * 2));
        }
    }

    @Override
    public AccessibleContext getAccessibleContext() {
        if (accessibleContext == null) {
            accessibleContext = new AccessibleJComponent() {
                @Override
                public AccessibleRole getAccessibleRole() {
                    return AccessibleRole.PROGRESS_BAR;
                }
            };
            accessibleContext.setAccessibleName("Analysis steps");
        }
        return accessibleContext;
    }
}
