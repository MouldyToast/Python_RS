import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

public final class BrowserCache {
    private static byte[] data;
    private static final byte[][] indices = new byte[256][];
    private static final Map<Long, byte[]> updated = new ConcurrentHashMap<>();

    public static void load(Path cache) throws Exception {
        data = Files.readAllBytes(cache.resolve("main_file_cache.dat2"));
        for (int archive = 0; archive < indices.length; archive++) {
            Path index = cache.resolve("main_file_cache.idx" + archive);
            if (Files.exists(index)) indices[archive] = Files.readAllBytes(index);
        }
        System.out.println("Loaded disk-cache sectors into Java memory: " + data.length);
    }

    private static int unsigned(byte[] bytes, int offset, int length) {
        int value = 0;
        for (int i = 0; i < length; i++) value = (value << 8) | (bytes[offset + i] & 255);
        return value;
    }

    private static long key(int archive, int group) { return ((long) archive << 32) | (group & 0xffffffffL); }

    public static boolean write(int archive, int group, byte[] bytes, int length) {
        updated.put(key(archive, group), Arrays.copyOf(bytes, length));
        return true;
    }

    public static byte[] read(int archive, int group) {
        byte[] replacement = updated.get(key(archive, group));
        if (replacement != null) return replacement.clone();
        byte[] index = indices[archive];
        if (index == null || group < 0 || group >= index.length / 6) return null;
        int size = unsigned(index, group * 6, 3);
        int sector = unsigned(index, group * 6 + 3, 3);
        if (size == 0 || sector == 0) return null;
        boolean wide = group > 65535;
        int groupBytes = wide ? 4 : 2;
        int header = groupBytes + 6;
        byte[] bytes = new byte[size];
        for (int copied = 0, chunk = 0; copied < size; chunk++) {
            long offset = sector * 520L;
            int count = Math.min(size - copied, 520 - header);
            if (sector <= 0 || offset + header + count > data.length) return null;
            int start = (int) offset;
            if (unsigned(data, start, groupBytes) != group || unsigned(data, start + groupBytes, 2) != chunk
                || unsigned(data, start + groupBytes + 5, 1) != archive) return null;
            System.arraycopy(data, start + header, bytes, copied, count);
            copied += count;
            sector = unsigned(data, start + groupBytes + 2, 3);
        }
        return bytes;
    }
}
