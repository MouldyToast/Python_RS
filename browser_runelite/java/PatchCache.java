import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassVisitor;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.MethodVisitor;
import org.objectweb.asm.Opcodes;

public final class PatchCache implements Opcodes {
    public static void main(String[] args) throws Exception {
        try (ZipFile jar = new ZipFile(args[0])) {
            ZipEntry entry = jar.getEntry("ua.class");
            if (entry == null) {
                throw new IOException("Missing revision 239 archive store class ua");
            }
            ClassReader reader;
            try (var input = jar.getInputStream(entry)) {
                reader = new ClassReader(input);
            }
            ClassWriter writer = new ClassWriter(reader, 0);
            class ArchiveStoreVisitor extends ClassVisitor {
                boolean replacedRead;
                boolean replacedWrite;

                ArchiveStoreVisitor() {
                    super(ASM9, writer);
                }

                @Override
                public MethodVisitor visitMethod(int access, String name, String descriptor, String signature, String[] exceptions) {
                    MethodVisitor keep = super.visitMethod(access, name, descriptor, signature, exceptions);
                    boolean read = name.equals("ag") && descriptor.equals("(II)[B");
                    boolean write = name.equals("af") && descriptor.equals("(I[BII)Z");
                    if (!read && !write) return keep;
                    replacedRead |= read;
                    replacedWrite |= write;
                    int multiplier = java.math.BigInteger.valueOf(309727153L)
                        .modInverse(java.math.BigInteger.ONE.shiftLeft(32)).intValue();
                    keep.visitCode();
                    keep.visitVarInsn(ALOAD, 0);
                    keep.visitFieldInsn(GETFIELD, "ua", "aa", "I");
                    keep.visitLdcInsn(multiplier);
                    keep.visitInsn(IMUL);
                    keep.visitVarInsn(ILOAD, 1);
                    if (write) {
                        keep.visitVarInsn(ALOAD, 2);
                        keep.visitVarInsn(ILOAD, 3);
                    }
                    keep.visitMethodInsn(INVOKESTATIC, "BrowserCache", read ? "read" : "write", read ? "(II)[B" : "(II[BI)Z", false);
                    keep.visitInsn(read ? ARETURN : IRETURN);
                    keep.visitMaxs(write ? 4 : 2, write ? 5 : 3);
                    keep.visitEnd();
                    return null;
                }
            }
            ArchiveStoreVisitor patch = new ArchiveStoreVisitor();
            reader.accept(patch, 0);
            if (!patch.replacedRead || !patch.replacedWrite) {
                throw new IOException("Unsupported revision 239 archive store methods");
            }
            Files.write(Path.of(args[1]), writer.toByteArray());
        }
    }
}
