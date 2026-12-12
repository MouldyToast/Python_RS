import java.io.DataInputStream;
import java.io.IOException;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.Enumeration;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import net.runelite.client.ui.SplashScreen;

public final class BrowserCache {
    private static byte[] data;
    private static final byte[][] indices = new byte[256][];
    private static final Map<Long, byte[]> updated = new ConcurrentHashMap<>();

    public static void load(Path cache) throws IOException {
        try (ZipFile archive = new ZipFile(cache.toFile())) {
            Enumeration<? extends ZipEntry> entries = archive.entries();
            while (entries.hasMoreElements()) {
                ZipEntry entry = entries.nextElement();
                String name = entry.getName();
                name = name.substring(name.lastIndexOf('/') + 1);
                if (name.equals("main_file_cache.dat2")) {
                    data = readData(archive, entry);
                } else if (name.matches("main_file_cache\\.idx[0-9]{1,3}")) {
                    int index = Integer.parseInt(name.substring("main_file_cache.idx".length()));
                    if (index < indices.length) {
                        indices[index] = readEntry(archive, entry);
                    }
                }
            }
        }
        if (data == null || indices[255] == null) {
            throw new IOException("OpenRS2 cache ZIP must contain dat2 and idx255");
        }
        System.out.println("Loaded disk-cache sectors into Java memory: " + data.length);
    }

    private static byte[] readEntry(ZipFile archive, ZipEntry entry) throws IOException {
        byte[] bytes = new byte[Math.toIntExact(entry.getSize())];
        try (DataInputStream input = new DataInputStream(archive.getInputStream(entry))) {
            input.readFully(bytes);
        }
        return bytes;
    }

    private static byte[] readData(ZipFile archive, ZipEntry entry) throws IOException {
        int mib = 1024 * 1024;
        int chunkSize = 8 * mib;
        byte[] bytes = new byte[Math.toIntExact(entry.getSize())];
        long totalMib = ((long) bytes.length + mib - 1) / mib;
        try (DataInputStream input = new DataInputStream(archive.getInputStream(entry))) {
            for (int offset = 0; offset < bytes.length; ) {
                SplashScreen.browserStage("Reading the revision 239 cache (" + offset / mib
                    + " of " + totalMib + " MiB)", false);
                int length = Math.min(chunkSize, bytes.length - offset);
                input.readFully(bytes, offset, length);
                offset += length;
            }
        }
        return bytes;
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
        if (archive < 0 || archive >= indices.length) return null;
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
