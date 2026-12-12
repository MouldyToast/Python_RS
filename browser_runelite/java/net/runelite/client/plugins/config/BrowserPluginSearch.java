package net.runelite.client.plugins.config;

import com.google.common.base.Splitter;
import com.google.common.cache.Cache;
import com.google.common.cache.CacheBuilder;
import java.util.ArrayList;
import java.util.BitSet;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.function.BooleanSupplier;
import java.util.stream.Collectors;
import org.apache.commons.lang3.StringUtils;
import org.apache.commons.text.similarity.JaroWinklerDistance;

final class BrowserPluginSearch<T extends SearchablePlugin> {
    private static final Splitter WORDS = Splitter.on(' ').trimResults().omitEmptyStrings();
    private static final JaroWinklerDistance DISTANCE = new JaroWinklerDistance();
    private static final double MATCH_THRESHOLD = 0.9;

    private final List<T> entries;
    private final List<List<String>> names = new ArrayList<>();
    private final Map<String, BitSet> postings = new HashMap<>();
    private final Cache<String, BitSet> termCache = CacheBuilder.newBuilder().maximumSize(32).build();

    BrowserPluginSearch(List<T> entries) {
        this.entries = entries;
        for (int i = 0; i < entries.size(); i++) {
            T entry = entries.get(i);
            names.add(WORDS.splitToList(entry.getSearchableName().toLowerCase()));
            for (String keyword : entry.getKeywords()) {
                postings.computeIfAbsent(keyword, key -> new BitSet()).set(i);
            }
        }
    }

    List<T> search(String query, BooleanSupplier cancelled) {
        List<String> terms = WORDS.splitToList(query.toLowerCase());
        BitSet candidates = new BitSet(entries.size());
        candidates.set(0, entries.size());
        for (String term : terms) {
            BitSet matches = termCache.getIfPresent(term);
            if (matches == null) {
                matches = new BitSet(entries.size());
                for (Map.Entry<String, BitSet> posting : postings.entrySet()) {
                    if (cancelled.getAsBoolean()) {
                        return List.of();
                    }
                    if (matchesKeyword(posting.getKey(), term)) {
                        matches.or(posting.getValue());
                    }
                }
                termCache.put(term, matches);
            }
            candidates.and(matches);
            if (candidates.isEmpty()) {
                return List.of();
            }
        }

        List<Match<T>> ranked = new ArrayList<>(candidates.cardinality());
        for (int i = candidates.nextSetBit(0); i >= 0; i = candidates.nextSetBit(i + 1)) {
            if (cancelled.getAsBoolean()) {
                return List.of();
            }
            T plugin = entries.get(i);
            // RuneLite ranks pinned, exact name, any prefix, all name terms, then installs.
            int rank = (plugin.isPinned() ? 8 : 0) | (query.equalsIgnoreCase(plugin.getSearchableName()) ? 4 : 0);
            boolean prefix = false;
            boolean allInName = !terms.isEmpty();
            for (String term : terms) {
                boolean inName = false;
                for (String word : names.get(i)) {
                    prefix |= word.startsWith(term);
                    inName |= word.contains(term);
                }
                allInName &= inName;
            }
            rank |= (prefix ? 2 : 0) | (allInName ? 1 : 0);
            ranked.add(new Match<>(plugin, rank));
        }
        Comparator<Match<T>> byName = Comparator.comparing(match -> match.plugin.getSearchableName());
        ranked.sort(StringUtils.isBlank(query)
            ? Comparator.<Match<T>, Boolean>comparing(match -> match.plugin.isPinned()).reversed().thenComparing(byName)
            : Comparator.<Match<T>>comparingInt(match -> match.rank)
                .thenComparingInt(match -> match.plugin.installs()).reversed().thenComparing(byName));
        return ranked.stream().map(match -> match.plugin).collect(Collectors.toList());
    }

    private static boolean matchesKeyword(String keyword, String term) {
        if (keyword.contains(term)) {
            return true;
        }
        int shorter = Math.min(keyword.length(), term.length());
        if (shorter == 0 || term.length() == 1) {
            return false;
        }
        int longer = Math.max(keyword.length(), term.length());
        // Upper bound for Commons Text 1.2 with every possible character matched
        // and no transpositions. Only skip comparisons that cannot reach RuneLite's threshold.
        double maxJaro = (2.0 + (double) shorter / longer) / 3.0;
        if (maxJaro < MATCH_THRESHOLD) {
            int prefix = 0;
            while (prefix < shorter && keyword.charAt(prefix) == term.charAt(prefix)) {
                prefix++;
            }
            double maxWinkler = maxJaro + Math.min(0.1, 1.0 / longer) * prefix * (1 - maxJaro);
            if (maxWinkler < MATCH_THRESHOLD - 1e-12) {
                return false;
            }
        }
        return DISTANCE.apply(keyword, term) > MATCH_THRESHOLD;
    }

    private static final class Match<T> {
        final T plugin;
        final int rank;

        Match(T plugin, int rank) {
            this.plugin = plugin;
            this.rank = rank;
        }
    }
}
