import java.io.InputStream;
import java.nio.file.Path;
import java.security.CodeSigner;
import java.security.MessageDigest;
import java.security.cert.Certificate;
import java.security.cert.X509Certificate;
import java.util.Enumeration;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.Locale;
import java.util.Set;
import java.util.jar.JarEntry;
import java.util.jar.JarFile;
import javax.naming.NamingEnumeration;
import javax.naming.directory.Attribute;
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

/** Verify every AAB JAR payload entry; no certificate or key material is exported. */
public final class VerifyBundle {
    private static boolean signatureMetadata(String name) {
        String upper = name.toUpperCase(Locale.ROOT);
        if (upper.equals("META-INF/MANIFEST.MF")) {
            return true;
        }
        if (!upper.startsWith("META-INF/")) {
            return false;
        }
        String basename = upper.substring("META-INF/".length());
        if (basename.isEmpty() || basename.indexOf('/') >= 0) {
            return false;
        }
        return basename.endsWith(".SF") || basename.endsWith(".RSA")
            || basename.endsWith(".DSA") || basename.endsWith(".EC")
            || basename.startsWith("SIG-");
    }

    private static boolean debugCertificate(X509Certificate certificate) throws Exception {
        LdapName subject = new LdapName(certificate.getSubjectX500Principal().getName());
        for (Rdn field : subject.getRdns()) {
            Attribute commonNames = field.toAttributes().get("CN");
            if (commonNames != null) {
                NamingEnumeration<?> values = commonNames.getAll();
                while (values.hasMore()) {
                    if (values.next().toString().equalsIgnoreCase("Android Debug")) {
                        return true;
                    }
                }
            }
        }
        return false;
    }

    private static void verify(Path path) throws Exception {
        String fingerprint = null;
        boolean debug = false;
        long payloadEntries = 0;
        Set<String> names = new HashSet<>();
        byte[] buffer = new byte[64 * 1024];
        try (JarFile archive = new JarFile(path.toFile(), true)) {
            Enumeration<JarEntry> entries = archive.entries();
            while (entries.hasMoreElements()) {
                JarEntry entry = entries.nextElement();
                if (!names.add(entry.getName())) {
                    throw new SecurityException("Duplicate archive entry");
                }
                if (entry.isDirectory()) {
                    continue;
                }
                // Reading to EOF is essential: JarFile checks entry digests while reading.
                try (InputStream input = archive.getInputStream(entry)) {
                    while (input.read(buffer) != -1) {
                        // Stream all bytes; do not load arbitrary app payloads into memory.
                    }
                }
                if (signatureMetadata(entry.getName())) {
                    continue;
                }
                CodeSigner[] signers = entry.getCodeSigners();
                if (signers == null || signers.length != 1) {
                    throw new SecurityException("Payload must have exactly one signer");
                }
                Certificate first = signers[0].getSignerCertPath().getCertificates().get(0);
                if (!(first instanceof X509Certificate)) {
                    throw new SecurityException("Unsupported signer certificate");
                }
                X509Certificate certificate = (X509Certificate) first;
                certificate.checkValidity();
                String current = HexFormat.of().formatHex(
                    MessageDigest.getInstance("SHA-256").digest(certificate.getEncoded()));
                if (fingerprint != null && !fingerprint.equals(current)) {
                    throw new SecurityException("Inconsistent payload signers");
                }
                fingerprint = current;
                debug = debugCertificate(certificate);
                payloadEntries++;
            }
        }
        if (payloadEntries == 0 || fingerprint == null) {
            throw new SecurityException("No verified payload");
        }
        System.out.println("SHA256=" + fingerprint);
        System.out.println("DEBUG_CERT=" + debug);
    }

    public static void main(String[] args) {
        if (args.length != 1) {
            System.err.println("ERROR: Expected one Android bundle file.");
            System.exit(1);
        }
        try {
            verify(Path.of(args[0]));
        } catch (Exception failure) {
            // Jar/certificate diagnostics can include app paths and subject details.
            System.err.println("ERROR: Android bundle signature verification failed.");
            System.exit(1);
        }
    }
}
