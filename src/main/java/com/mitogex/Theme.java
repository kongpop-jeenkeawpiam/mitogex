package com.mitogex;

import com.formdev.flatlaf.FlatClientProperties;
import com.formdev.flatlaf.FlatLightLaf;
import com.formdev.flatlaf.util.UIScale;
import java.awt.Color;
import java.awt.Component;
import java.awt.Dimension;
import java.awt.Font;
import java.awt.Insets;
import java.io.IOException;
import java.io.InputStream;
import java.util.HashMap;
import java.util.Map;
import javax.swing.BorderFactory;
import javax.swing.JButton;
import javax.swing.JComponent;
import javax.swing.JLabel;
import javax.swing.JTextArea;
import javax.swing.border.Border;

/** Colours, type and controls. The same values as scripts/Web/assets/report.css. */
final class Theme {
    static final Color BLUE = new Color(0x355BF1);
    static final Color BLUE_DEEP = new Color(0x2443C4);
    static final Color INK = new Color(0x14245C);
    static final Color INK_2 = new Color(0x465383);
    static final Color WASH = new Color(0xEDF1FD);
    static final Color RULE = new Color(0xDDE4F5);
    static final Color EDGE = new Color(0x7888B8);
    static final Color RAIL_MUTED = new Color(0xF0F3FF);
    static final Color HARM = new Color(0xB3202C);

    private static final Font[] FACES = new Font[3];

    private Theme() {
    }

    static void install() {
        FACES[0] = load("FiraSans-Regular.ttf");
        FACES[1] = load("FiraSans-Medium.ttf");
        FACES[2] = load("FiraSans-Bold.ttf");
        Map<String, String> defaults = new HashMap<>();
        defaults.put("@accentColor", "#355BF1");
        defaults.put("@background", "#FFFFFF");
        defaults.put("@foreground", "#14245C");
        // FlatLaf takes the diameter: 12 is the 6 px corner of the report pages.
        defaults.put("Component.arc", "12");
        defaults.put("Button.arc", "12");
        defaults.put("TextComponent.arc", "12");
        defaults.put("CheckBox.arc", "8");
        defaults.put("Component.focusWidth", "2");
        defaults.put("Component.innerFocusWidth", "0");
        defaults.put("Component.borderColor", "#7888B8");
        defaults.put("Component.disabledBorderColor", "#DDE4F5");
        defaults.put("Component.focusColor", "#8FA6FA");
        defaults.put("Component.focusedBorderColor", "#355BF1");
        defaults.put("Button.borderColor", "#7888B8");
        defaults.put("Button.hoverBackground", "#EDF1FD");
        defaults.put("Button.pressedBackground", "#DDE4F5");
        defaults.put("Button.default.background", "#14245C");
        defaults.put("Button.default.foreground", "#FFFFFF");
        defaults.put("Button.default.hoverBackground", "#22357C");
        defaults.put("Button.default.pressedBackground", "#0D1840");
        defaults.put("Button.default.focusedBackground", "#14245C");
        defaults.put("Button.default.borderColor", "#14245C");
        defaults.put("Button.default.hoverBorderColor", "#22357C");
        defaults.put("Button.default.focusedBorderColor", "#355BF1");
        defaults.put("Button.default.boldText", "false");
        defaults.put("Button.disabledText", "#465383");
        defaults.put("TextField.placeholderForeground", "#465383");
        defaults.put("TableHeader.background", "#EDF1FD");
        defaults.put("TableHeader.separatorColor", "#EDF1FD");
        defaults.put("TableHeader.bottomSeparatorColor", "#DDE4F5");
        defaults.put("Table.cellMargins", "2,6,2,6");
        defaults.put("TableHeader.cellMargins", "4,6,4,6");
        defaults.put("Table.gridColor", "#DDE4F5");
        defaults.put("Table.showHorizontalLines", "true");
        defaults.put("Table.selectionBackground", "#DDE4F5");
        defaults.put("Table.selectionForeground", "#14245C");
        defaults.put("ToolTip.background", "#14245C");
        defaults.put("ToolTip.foreground", "#FFFFFF");
        defaults.put("ToolTip.border", "7,10,7,10");
        defaults.put("ScrollBar.width", "12");
        defaults.put("ScrollBar.thumb", "#C3CCEB");
        defaults.put("ScrollBar.hoverThumbColor", "#7888B8");
        defaults.put("ScrollBar.track", "#FFFFFF");
        defaults.put("ScrollBar.thumbArc", "999");
        defaults.put("ScrollBar.thumbInsets", "2,2,2,2");
        defaults.put("ScrollPane.border", "1,1,1,1,#DDE4F5");
        defaults.put("Separator.foreground", "#DDE4F5");
        defaults.put("ToggleButton.tab.underlineHeight", "4");
        defaults.put("ToggleButton.tab.underlineColor", "#355BF1");
        defaults.put("ToggleButton.tab.selectedBackground", "#FFFFFF");
        defaults.put("ToggleButton.tab.hoverBackground", "#EDF1FD");
        defaults.put("ToggleButton.tab.focusBackground", "#EDF1FD");
        FlatLightLaf.setGlobalExtraDefaults(defaults);
        javax.swing.UIManager.put("defaultFont", font(0, 14));
        FlatLightLaf.setup();
    }

    private static Font load(String name) {
        try (InputStream in = Theme.class.getResourceAsStream("/fonts/" + name)) {
            return in == null ? null : Font.createFont(Font.TRUETYPE_FONT, in);
        } catch (IOException | java.awt.FontFormatException e) {
            return null;
        }
    }

    /** @param weight 0 regular, 1 medium, 2 bold */
    static Font font(int weight, float size) {
        Font face = FACES[weight];
        return face == null ? new Font(Font.SANS_SERIF, weight == 2 ? Font.BOLD : Font.PLAIN, Math.round(size)) : face.deriveFont(size);
    }

    static JLabel label(String text, int weight, float size, Color color) {
        JLabel label = new JLabel(text);
        style(label, weight, size, color);
        return label;
    }

    static void style(JComponent component, int weight, float size, Color color) {
        component.setFont(font(weight, UIScale.scale(size)));
        component.setForeground(color);
    }

    /** Wrapping text that reads as a label. */
    static JTextArea text(String text, float size, Color color) {
        JTextArea area = new JTextArea(text);
        area.setLineWrap(true);
        area.setWrapStyleWord(true);
        area.setEditable(false);
        area.setFocusable(false);
        area.setOpaque(false);
        area.setBorder(null);
        area.setMargin(new Insets(0, 0, 0, 0));
        // New text would otherwise scroll the page to this label.
        ((javax.swing.text.DefaultCaret) area.getCaret()).setUpdatePolicy(javax.swing.text.DefaultCaret.NEVER_UPDATE);
        style(area, 0, size, color);
        return area;
    }

    static JButton primary(String text) {
        JButton button = new JButton(text);
        emphasize(button, true);
        button.setFont(font(1, UIScale.scale(14f)));
        return button;
    }

    static JButton plain(String text) {
        JButton button = new JButton(text);
        emphasize(button, false);
        button.setFont(font(1, UIScale.scale(14f)));
        return button;
    }

    /** One primary action per screen. */
    static void emphasize(JButton button, boolean primary) {
        button.putClientProperty(FlatClientProperties.STYLE, primary ? "background:#14245C;foreground:#FFFFFF;borderColor:#14245C;hoverBackground:#22357C;"
                + "pressedBackground:#0D1840;focusedBackground:#14245C;hoverBorderColor:#22357C;disabledBackground:#EDF1FD;margin:8,16,8,16"
                : "margin:8,14,8,14");
    }

    static Border pad(int top, int left, int bottom, int right) {
        return BorderFactory.createEmptyBorder(UIScale.scale(top), UIScale.scale(left), UIScale.scale(bottom), UIScale.scale(right));
    }

    static Dimension size(int width, int height) {
        return new Dimension(UIScale.scale(width), UIScale.scale(height));
    }

    static Component gap(int width, int height) {
        return javax.swing.Box.createRigidArea(size(width, height));
    }
}
