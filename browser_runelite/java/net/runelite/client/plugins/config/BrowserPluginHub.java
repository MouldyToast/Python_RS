package net.runelite.client.plugins.config;

import java.awt.Dimension;
import java.awt.Rectangle;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Comparator;
import java.util.IdentityHashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ExecutionException;
import java.util.regex.Pattern;
import java.util.stream.Collectors;
import javax.swing.JLabel;
import javax.swing.JPanel;
import javax.swing.JScrollPane;
import javax.swing.JViewport;
import javax.swing.SwingUtilities;
import javax.swing.SwingWorker;
import javax.swing.Timer;
import javax.swing.event.ChangeListener;
import javax.swing.event.DocumentEvent;
import javax.swing.event.DocumentListener;
import net.runelite.client.externalplugins.ExternalPluginManager;
import net.runelite.client.externalplugins.PluginHubManifest;
import net.runelite.client.plugins.Plugin;
import net.runelite.client.plugins.PluginManager;
import net.runelite.client.ui.components.IconTextField;
import org.slf4j.LoggerFactory;

public final class BrowserPluginHub {
    private static final Pattern SPACES = Pattern.compile(" +");
    private static final Object CATALOG = new Object();
    private static final int SEARCH_DELAY_MS = 120;
    private static final Comparator<Entry> DEFAULT_ORDER = Comparator
        .comparing((Entry entry) -> entry.jar == null)
        .thenComparing(entry -> entry.installed)
        .thenComparingInt(Entry::installs)
        .reversed()
        .thenComparing(Entry::getSearchableName);

    private BrowserPluginHub() { }

    public interface RowFactory {
        JPanel createBrowserRow(PluginHubManifest.DisplayData display, PluginHubManifest.JarData jar,
            Collection<Plugin> loaded, int count, boolean installed);
    }

    public static void reload(RowFactory factory, JPanel panel, JLabel refreshing, IconTextField search,
        PluginManager plugins, ExternalPluginManager external, PluginHubManifest.ManifestFull manifest,
        Map<String, Integer> counts) {
        Map<String, PluginHubManifest.DisplayData> display = new LinkedHashMap<>();
        Map<String, PluginHubManifest.JarData> jars = new LinkedHashMap<>();
        Map<String, List<Plugin>> loaded = new LinkedHashMap<>();
        manifest.getDisplay().forEach(item -> display.put(item.getInternalName(), item));
        manifest.getJars().forEach(item -> jars.put(item.getInternalName(), item));
        for (Plugin plugin : plugins.getPlugins()) {
            String id = ExternalPluginManager.getInternalName(plugin.getClass());
            if (id != null) {
                loaded.computeIfAbsent(id, key -> new ArrayList<>()).add(plugin);
                display.putIfAbsent(id, ExternalPluginManager.getDisplayData(plugin.getClass()));
            }
        }

        Set<String> installed = Set.copyOf(external.getInstalledExternalPlugins());
        List<Entry> entries = new ArrayList<>(display.size());
        display.forEach((id, item) -> entries.add(new Entry(item, jars.get(id),
            loaded.getOrDefault(id, List.of()), counts.getOrDefault(id, -1), installed.contains(id))));
        Catalog catalog = new Catalog(entries);
        SwingUtilities.invokeLater(() -> {
            if (!refreshing.isVisible()) {
                return;
            }
            clear(panel);
            panel.putClientProperty(CATALOG, catalog);
            refreshing.setVisible(false);
            catalog.rows = new VisibleRows(factory);
            panel.removeAll();
            panel.add(catalog.rows);
            catalog.schedule(panel, refreshing, search);
        });
    }

    public static void bindSearch(JPanel panel, JLabel refreshing, IconTextField search) {
        search.getDocument().addDocumentListener(new DocumentListener() {
            @Override public void insertUpdate(DocumentEvent event) { changedUpdate(event); }
            @Override public void removeUpdate(DocumentEvent event) { changedUpdate(event); }

            @Override public void changedUpdate(DocumentEvent event) {
                if (!refreshing.isVisible() && panel.getClientProperty(CATALOG) instanceof Catalog) {
                    ((Catalog) panel.getClientProperty(CATALOG)).schedule(panel, refreshing, search);
                }
            }
        });
    }

    public static void clear(JPanel panel) {
        if (panel.getClientProperty(CATALOG) instanceof Catalog) {
            ((Catalog) panel.getClientProperty(CATALOG)).cancelSearch();
        }
        panel.putClientProperty(CATALOG, null);
    }

    private static final class Catalog {
        final BrowserPluginSearch<Entry> index;
        final List<Entry> browse;
        String query;
        VisibleRows rows;
        Timer timer;
        SwingWorker<List<Entry>, Void> worker;

        Catalog(List<Entry> entries) {
            index = new BrowserPluginSearch<>(entries);
            browse = entries.stream().filter(entry -> entry.installed || entry.jar != null)
                .sorted(DEFAULT_ORDER).collect(Collectors.toList());
        }

        void schedule(JPanel panel, JLabel refreshing, IconTextField search) {
            String requested = search.getText().trim();
            if (requested.equals(query)) {
                return;
            }
            boolean first = query == null;
            query = requested;
            cancelSearch();
            if (first && requested.isEmpty()) {
                show(panel, browse);
                return;
            }
            timer = new Timer(SEARCH_DELAY_MS, event -> {
                if (requested.isEmpty()) {
                    show(panel, browse);
                    return;
                }
                worker = new SwingWorker<List<Entry>, Void>() {
                    @Override protected List<Entry> doInBackground() {
                        return index.search(requested, this::isCancelled);
                    }

                    @Override protected void done() {
                        if (isCancelled() || panel.getClientProperty(CATALOG) != Catalog.this
                            || refreshing.isVisible() || !requested.equals(search.getText().trim())) {
                            return;
                        }
                        try {
                            show(panel, get());
                        } catch (InterruptedException error) {
                            Thread.currentThread().interrupt();
                        } catch (ExecutionException error) {
                            LoggerFactory.getLogger(BrowserPluginHub.class).warn("Plugin Hub search failed", error.getCause());
                        }
                    }
                };
                worker.execute();
            });
            timer.setRepeats(false);
            timer.start();
        }

        void cancelSearch() {
            if (timer != null) {
                timer.stop();
            }
            if (worker != null) {
                worker.cancel(true);
            }
        }

        private void show(JPanel panel, List<Entry> entries) {
            rows.setEntries(entries);
            panel.revalidate();
            panel.repaint();
        }
    }

    private static final class Entry implements SearchablePlugin {
        final PluginHubManifest.DisplayData display;
        final PluginHubManifest.JarData jar;
        final List<Plugin> loaded;
        final int count;
        final boolean installed;
        final List<String> keywords = new ArrayList<>();

        Entry(PluginHubManifest.DisplayData display, PluginHubManifest.JarData jar,
            List<Plugin> loaded, int count, boolean installed) {
            this.display = display;
            this.jar = jar;
            this.loaded = loaded;
            this.count = count;
            this.installed = installed;
            addKeywords(display.getDisplayName());
            addKeywords(display.getDescription());
            addKeywords(display.getAuthor());
            if (display.getTags() != null) {
                keywords.addAll(List.of(display.getTags()));
            }
        }

        private void addKeywords(String value) {
            if (value != null) {
                keywords.addAll(List.of(SPACES.split(value.toLowerCase())));
            }
        }

        @Override public String getSearchableName() { return display.getDisplayName(); }
        @Override public List<String> getKeywords() { return keywords; }
        @Override public int installs() { return count; }
    }

    private static final class VisibleRows extends JPanel {
        private static final long serialVersionUID = 1L;
        private static final int ROW_HEIGHT = 96;
        private static final int ROW_GAP = 5;
        private static final int STRIDE = ROW_HEIGHT + ROW_GAP;

        private final RowFactory factory;
        private final Map<Entry, JPanel> rendered = new IdentityHashMap<>();
        private final ChangeListener scrollListener = event -> refreshLater();
        private List<Entry> entries = List.of();
        private JViewport viewport;
        private boolean refreshQueued;

        VisibleRows(RowFactory factory) {
            super(null);
            this.factory = factory;
            setOpaque(false);
        }

        void setEntries(List<Entry> entries) {
            this.entries = entries;
            JScrollPane pane = (JScrollPane) SwingUtilities.getAncestorOfClass(JScrollPane.class, this);
            if (pane != null) {
                pane.getVerticalScrollBar().setValue(0);
            }
            revalidate();
            refreshLater();
        }

        @Override public Dimension getPreferredSize() {
            return new Dimension(220, entries.size() * STRIDE);
        }

        @Override public void addNotify() {
            super.addNotify();
            viewport = (JViewport) SwingUtilities.getAncestorOfClass(JViewport.class, this);
            if (viewport != null) {
                viewport.addChangeListener(scrollListener);
            }
            refreshLater();
        }

        @Override public void removeNotify() {
            if (viewport != null) {
                viewport.removeChangeListener(scrollListener);
                viewport = null;
            }
            super.removeNotify();
        }

        @Override public void doLayout() {
            refreshLater();
        }

        private void refreshLater() {
            if (!refreshQueued) {
                refreshQueued = true;
                SwingUtilities.invokeLater(() -> {
                    refreshQueued = false;
                    renderVisible();
                });
            }
        }

        private void renderVisible() {
            Rectangle visible = getVisibleRect();
            int start = Math.min(entries.size(), visible.y / STRIDE);
            int end = visible.isEmpty() ? start
                : Math.min(entries.size(), (visible.y + visible.height + STRIDE - 1) / STRIDE);
            List<Entry> visibleEntries = entries.subList(start, end);
            rendered.entrySet().removeIf(entry -> {
                if (visibleEntries.contains(entry.getKey())) {
                    return false;
                }
                remove(entry.getValue());
                return true;
            });
            for (int index = start; index < end; index++) {
                Entry entry = entries.get(index);
                JPanel row = rendered.get(entry);
                if (row == null) {
                    row = factory.createBrowserRow(entry.display, entry.jar, entry.loaded, entry.count, entry.installed);
                    rendered.put(entry, row);
                    add(row);
                }
                row.setBounds(0, index * STRIDE, getWidth(), ROW_HEIGHT);
                row.doLayout();
            }
            repaint();
        }
    }
}
