import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.zip.ZipFile;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassVisitor;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Label;
import org.objectweb.asm.MethodVisitor;
import org.objectweb.asm.Opcodes;

public final class PatchPluginHubLoader implements Opcodes {
    private static final String LOADER = "net/runelite/client/externalplugins/PluginHubClassLoader";
    private static final String FIND_CLASS = "(Ljava/lang/String;)Ljava/lang/Class;";

    private PatchPluginHubLoader() { }

    public static void main(String[] args) throws IOException {
        try (ZipFile jar = new ZipFile(args[0]); var source = jar.getInputStream(jar.getEntry(LOADER + ".class"))) {
            ClassReader reader = new ClassReader(source);
            ClassWriter writer = new ClassWriter(reader, 0);
            reader.accept(new ClassVisitor(ASM9, writer) {
                @Override
                public MethodVisitor visitMethod(int access, String name, String descriptor, String signature, String[] exceptions) {
                    if (name.equals("findClass") && descriptor.equals(FIND_CLASS)) {
                        throw new IllegalStateException("Bundled Plugin Hub loader already overrides findClass");
                    }
                    return super.visitMethod(access, name, descriptor, signature, exceptions);
                }

                @Override
                public void visitEnd() {
                    var method = super.visitMethod(ACC_PROTECTED, "findClass", FIND_CLASS, null,
                        new String[]{"java/lang/ClassNotFoundException"});
                    method.visitCode();
                    method.visitVarInsn(ALOAD, 0);
                    method.visitVarInsn(ALOAD, 1);
                    method.visitMethodInsn(INVOKESTATIC, "net/runelite/client/externalplugins/BrowserGpuPluginLoader", "find",
                        "(L" + LOADER + ";Ljava/lang/String;)Ljava/lang/Class;", false);
                    method.visitInsn(DUP);
                    Label fallback = new Label();
                    method.visitJumpInsn(IFNULL, fallback);
                    method.visitInsn(ARETURN);
                    method.visitLabel(fallback);
                    method.visitFrame(F_SAME1, 0, null, 1, new Object[]{"java/lang/Class"});
                    method.visitInsn(POP);
                    method.visitVarInsn(ALOAD, 0);
                    method.visitVarInsn(ALOAD, 1);
                    method.visitMethodInsn(INVOKESPECIAL, "java/net/URLClassLoader", "findClass", FIND_CLASS, false);
                    method.visitInsn(ARETURN);
                    method.visitMaxs(2, 2);
                    method.visitEnd();
                    super.visitEnd();
                }
            }, 0);
            Path destination = Path.of(args[1]).resolve(LOADER + ".class");
            Files.createDirectories(destination.getParent());
            Files.write(destination, writer.toByteArray());
        }
    }
}
