package net.runelite.client.externalplugins;

import java.io.IOException;
import java.io.InputStream;

public final class BrowserGpuPluginLoader {
    private static final String NAME = "info.sigterm.plugins.gpu.GpuPlugin";
    private static final String ARCHIVED_HASH = "O35jnHm8nfHVAWlFTb3kMAJJ2sQcxGKManxnO1e1KCM";

    private BrowserGpuPluginLoader() { }

    public static Class<?> find(PluginHubClassLoader loader, String name) throws ClassNotFoundException {
        PluginHubManifest.JarData jar = loader.getJarData();
        if (!NAME.equals(name) || !"gpu-experimental".equals(jar.getInternalName())
            || !ARCHIVED_HASH.equals(jar.getJarHash())) {
            return null;
        }
        // The Hub manager has already verified the original JAR against the signed manifest.
        // Define the browser entry point in the same loader so install/update/remove retain their Hub identity.
        try (InputStream input = BrowserGpuPluginLoader.class.getResourceAsStream("/browser-gpu-experimental.bin")) {
            if (input == null) {
                throw new ClassNotFoundException("Browser GPU (experimental) entry point is missing");
            }
            byte[] bytes = input.readAllBytes();
            return loader.defineClass0(name, bytes, 0, bytes.length);
        } catch (IOException error) {
            throw new ClassNotFoundException(name, error);
        }
    }
}
