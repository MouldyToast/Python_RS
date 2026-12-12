import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.zip.ZipFile;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassVisitor;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.MethodVisitor;
import org.objectweb.asm.Opcodes;

public final class PatchPluginHub implements Opcodes {
    private static final String PANEL = "net/runelite/client/plugins/config/PluginHubPanel";
    private static final String ITEM = PANEL + "$PluginItem";
    private static final String HUB = "net/runelite/client/plugins/config/BrowserPluginHub";
    private static final String FACTORY = HUB + "$RowFactory";
    private static final String PLUGINS = "Lnet/runelite/client/plugins/PluginManager;";
    private static final String EXTERNAL = "Lnet/runelite/client/externalplugins/ExternalPluginManager;";
    private static final String MANIFEST = "Lnet/runelite/client/externalplugins/PluginHubManifest$";
    private static final String FULL = MANIFEST + "ManifestFull;";
    private static final String MAP = "Ljava/util/Map;";
    private static final String JPANEL = "Ljavax/swing/JPanel;";
    private static final String JLABEL = "Ljavax/swing/JLabel;";
    private static final String SEARCH = "Lnet/runelite/client/ui/components/IconTextField;";
    private static final String ROW_ARGS = MANIFEST + "DisplayData;" + MANIFEST + "JarData;"
        + "Ljava/util/Collection;IZ";
    private static final String VIEW_FIELDS = JPANEL + JLABEL + SEARCH;
    private static final String VIEW_ARGS = "L" + FACTORY + ";" + VIEW_FIELDS;

    private PatchPluginHub() { }

    public static void main(String[] args) throws IOException {
        try (ZipFile jar = new ZipFile(args[0]); var source = jar.getInputStream(jar.getEntry(PANEL + ".class"))) {
            ClassReader reader = new ClassReader(source);
            ClassWriter writer = new ClassWriter(reader, ClassWriter.COMPUTE_MAXS);
            PanelVisitor visitor = new PanelVisitor(writer);
            reader.accept(visitor, 0);
            if (!visitor.reload || !visitor.searchListener || !visitor.deactivate) {
                throw new IOException("Unsupported bundled RuneLite PluginHubPanel");
            }
            Path destination = Path.of(args[1]).resolve(PANEL + ".class");
            Files.createDirectories(destination.getParent());
            Files.write(destination, writer.toByteArray());
        }
    }

    private static final class PanelVisitor extends ClassVisitor {
        boolean reload;
        boolean searchListener;
        boolean deactivate;

        PanelVisitor(ClassVisitor writer) {
            super(ASM9, writer);
        }

        @Override
        public void visit(int version, int access, String name, String signature, String parent, String[] interfaces) {
            String[] extended = Arrays.copyOf(interfaces, interfaces.length + 1);
            extended[interfaces.length] = FACTORY;
            super.visit(version, access, name, signature, parent, extended);
        }

        @Override
        public MethodVisitor visitMethod(int access, String name, String descriptor, String signature, String[] exceptions) {
            MethodVisitor method = super.visitMethod(access, name, descriptor, signature, exceptions);
            if (name.equals("reloadPluginList") && descriptor.equals("(" + FULL + MAP + ")V")) {
                reload = true;
                method.visitCode();
                method.visitVarInsn(ALOAD, 0);
                method.visitVarInsn(ALOAD, 1);
                method.visitFieldInsn(PUTFIELD, PANEL, "lastManifest", FULL);
                loadView(method);
                field(method, "pluginManager", PLUGINS);
                field(method, "externalPluginManager", EXTERNAL);
                method.visitVarInsn(ALOAD, 1);
                method.visitVarInsn(ALOAD, 2);
                method.visitMethodInsn(INVOKESTATIC, HUB, "reload", "(" + VIEW_ARGS + PLUGINS + EXTERNAL + FULL + MAP + ")V", false);
                end(method, RETURN);
                return null;
            }
            if (name.equals("<init>")) {
                return new MethodVisitor(ASM9, method) {
                    @Override
                    public void visitMethodInsn(int opcode, String owner, String name, String descriptor, boolean isInterface) {
                        if (opcode == INVOKEINTERFACE && owner.equals("javax/swing/text/Document")
                            && name.equals("addDocumentListener")
                            && descriptor.equals("(Ljavax/swing/event/DocumentListener;)V")) {
                            // Replace RuneLite's listener, which queues each keystroke behind network work.
                            searchListener = true;
                            mv.visitInsn(POP2);
                        } else {
                            super.visitMethodInsn(opcode, owner, name, descriptor, isInterface);
                        }
                    }

                    @Override
                    public void visitInsn(int opcode) {
                        if (opcode == RETURN && searchListener) {
                            loadViewFields(mv);
                            mv.visitMethodInsn(INVOKESTATIC, HUB, "bindSearch", "(" + VIEW_FIELDS + ")V", false);
                        }
                        super.visitInsn(opcode);
                    }
                };
            }
            if (name.equals("onDeactivate") && descriptor.equals("()V")) {
                deactivate = true;
                return new MethodVisitor(ASM9, method) {
                    @Override
                    public void visitCode() {
                        super.visitCode();
                        field(mv, "mainPanel", JPANEL);
                        mv.visitMethodInsn(INVOKESTATIC, HUB, "clear", "(" + JPANEL + ")V", false);
                    }
                };
            }
            return method;
        }

        @Override
        public void visitEnd() {
            MethodVisitor method = super.visitMethod(ACC_PUBLIC, "createBrowserRow", "(" + ROW_ARGS + ")" + JPANEL, null, null);
            method.visitCode();
            method.visitTypeInsn(NEW, ITEM);
            method.visitInsn(DUP);
            for (int index = 0; index <= 3; index++) {
                method.visitVarInsn(ALOAD, index);
            }
            method.visitVarInsn(ILOAD, 4);
            method.visitVarInsn(ILOAD, 5);
            method.visitMethodInsn(INVOKESPECIAL, ITEM, "<init>", "(L" + PANEL + ";" + ROW_ARGS + ")V", false);
            end(method, ARETURN);
            super.visitEnd();
        }
    }

    private static void loadView(MethodVisitor method) {
        method.visitVarInsn(ALOAD, 0);
        loadViewFields(method);
    }

    private static void loadViewFields(MethodVisitor method) {
        field(method, "mainPanel", JPANEL);
        field(method, "refreshing", JLABEL);
        field(method, "searchBar", SEARCH);
    }

    private static void field(MethodVisitor method, String name, String descriptor) {
        method.visitVarInsn(ALOAD, 0);
        method.visitFieldInsn(GETFIELD, PANEL, name, descriptor);
    }

    private static void end(MethodVisitor method, int opcode) {
        method.visitInsn(opcode);
        method.visitMaxs(0, 0);
        method.visitEnd();
    }
}
