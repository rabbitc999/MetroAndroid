package com.rabbitc.subway.data;

import com.google.gson.Gson;
import com.google.gson.GsonBuilder;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.zip.GZIPInputStream;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import java.util.zip.ZipInputStream;
import java.util.zip.ZipOutputStream;

/**
 * 地图包（{@code .bmetro}）的格式实现。
 *
 * <p>一个包就是**一个 zip**：</p>
 * <pre>
 * 北京地铁.bmetro
 * ├── manifest.json                 格式/版本/城市/瓦片数
 * ├── map.json                      线网 JSON（deflate）
 * └── basemap/13/6734/3093.webp     底图瓦片（STORED，不再压）
 * </pre>
 *
 * <p>为什么是 zip 而不是「base64 塞进 JSON」：WebP 本身已压缩，gzip 对它零收益，
 * 塞进 JSON 只会让整本 20+ MB 常驻内存（解码后还要再占一份）。zip 可以按需只读
 * 需要的那个 entry，内存占用跟瓦片数量无关。详见 {@code doc/08} §12。</p>
 *
 * <p>兼容三种形态，按文件头判断：</p>
 * <ul>
 *   <li>{@code 50 4B 03 04} — v2 zip 包</li>
 *   <li>{@code 1F 8B} — v1：gzip 压缩的纯 JSON</li>
 *   <li>其它 — 纯 JSON 文本</li>
 * </ul>
 */
public final class MapBundle {

    /** 包内清单文件名 */
    public static final String ENTRY_MANIFEST = "manifest.json";
    /** 包内线网 JSON 文件名 */
    public static final String ENTRY_MAP = "map.json";
    /** 包内底图根目录名，同时写进 map.json 的 basemap.dir */
    public static final String DIR_BASEMAP = "basemap";
    /** 当前格式版本 */
    public static final int FORMAT_VERSION = 2;
    /** 清单里的格式标识 */
    public static final String FORMAT_ID = "metro-bundle";

    private static final Gson GSON = new GsonBuilder().disableHtmlEscaping().create();

    private MapBundle() {
    }

    /** 文件形态 */
    public enum Kind {
        /** v2 zip 包 */
        BUNDLE,
        /** v1 gzip 的 JSON */
        GZIP,
        /** 纯 JSON 文本 */
        JSON,
        /** 认不出来 */
        UNKNOWN
    }

    /** 写包时用来按名字打开源文件（File 和 AssetManager 都能套进来） */
    public interface EntryReader {
        InputStream open(String name) throws IOException;
    }

    // ======================== 识别 ========================

    /** 按文件头判断形态 */
    public static Kind kindOf(byte[] head, int length) {
        if (length >= 4 && (head[0] & 0xFF) == 0x50 && (head[1] & 0xFF) == 0x4B
                && (head[2] & 0xFF) == 0x03 && (head[3] & 0xFF) == 0x04) {
            return Kind.BUNDLE;
        }
        if (length >= 2 && (head[0] & 0xFF) == 0x1F && (head[1] & 0xFF) == 0x8B) {
            return Kind.GZIP;
        }
        // 跳过可能的 UTF-8 BOM 和空白，剩下的以 { 开头就当 JSON
        for (int i = 0; i < length; i++) {
            int b = head[i] & 0xFF;
            if (b == 0xEF || b == 0xBB || b == 0xBF || b == ' ' || b == '\r' || b == '\n' || b == '\t') {
                continue;
            }
            return b == '{' ? Kind.JSON : Kind.UNKNOWN;
        }
        return Kind.UNKNOWN;
    }

    /** 按文件头判断形态 */
    public static Kind kindOf(File file) {
        try (InputStream in = new java.io.FileInputStream(file)) {
            byte[] head = new byte[8];
            int n = in.read(head);
            return n <= 0 ? Kind.UNKNOWN : kindOf(head, n);
        } catch (IOException e) {
            return Kind.UNKNOWN;
        }
    }

    // ======================== 读取 ========================

    /**
     * 从包里取出线网 JSON 文本。三种形态都支持。
     *
     * @param file 地图文件
     * @return 线网 JSON 文本
     * @throws IOException 格式损坏或缺少 map.json
     */
    public static String readMapJson(File file) throws IOException {
        Kind kind = kindOf(file);
        if (kind == Kind.BUNDLE) {
            try (ZipFile zip = new ZipFile(file)) {
                ZipEntry entry = zip.getEntry(ENTRY_MAP);
                if (entry == null) {
                    throw new IOException("地图包里没有 " + ENTRY_MAP);
                }
                try (InputStream in = zip.getInputStream(entry)) {
                    return readAll(in);
                }
            }
        }
        byte[] all = readAllBytes(file);
        return readMapJson(all);
    }

    /**
     * 从内存字节里取出线网 JSON 文本。三种形态都支持。
     *
     * @param all 完整文件字节
     * @return 线网 JSON 文本
     * @throws IOException 格式损坏或缺少 map.json
     */
    public static String readMapJson(byte[] all) throws IOException {
        Kind kind = kindOf(all, all.length);
        if (kind == Kind.BUNDLE) {
            try (ZipInputStream zin = new ZipInputStream(new java.io.ByteArrayInputStream(all))) {
                ZipEntry entry;
                while ((entry = zin.getNextEntry()) != null) {
                    if (ENTRY_MAP.equals(entry.getName())) {
                        return readAll(zin);
                    }
                }
            }
            throw new IOException("地图包里没有 " + ENTRY_MAP);
        }
        if (kind == Kind.GZIP) {
            try (GZIPInputStream gz = new GZIPInputStream(new java.io.ByteArrayInputStream(all))) {
                return readAll(gz);
            }
        }
        return new String(all, StandardCharsets.UTF_8);
    }

    /**
     * 打开包内的一个底图瓦片，供 WebView 的 {@code shouldInterceptRequest} 直接流式返回。
     *
     * @param bundle 地图包文件
     * @param path   请求路径，如 {@code /basemap/13/6734/3093.webp}，前导斜杠可有可无
     * @return 瓦片输入流；条目不存在返回 {@code null}（调用方负责关闭）
     */
    public static InputStream openBasemapEntry(File bundle, String path) throws IOException {
        String name = path == null ? "" : path;
        while (name.startsWith("/")) {
            name = name.substring(1);
        }
        if (name.isEmpty() || name.contains("..")) {
            return null;
        }
        ZipFile zip = new ZipFile(bundle);   // 由返回的流负责关闭，见 closeQuietly
        ZipEntry entry = zip.getEntry(name);
        if (entry == null) {
            zip.close();
            return null;
        }
        InputStream in = zip.getInputStream(entry);
        return new ZipEntryStream(in, zip);
    }

    /** 包内底图条目数（打开清单读一下，失败返回 0） */
    public static int readTileCount(File bundle) {
        try (ZipFile zip = new ZipFile(bundle)) {
            ZipEntry entry = zip.getEntry(ENTRY_MANIFEST);
            if (entry == null) return 0;
            try (InputStream in = zip.getInputStream(entry)) {
                JsonObject obj = JsonParser.parseString(readAll(in)).getAsJsonObject();
                return obj.has("tiles") ? obj.get("tiles").getAsInt() : 0;
            }
        } catch (Exception e) {
            return 0;
        }
    }

    // ======================== 写入 ========================

    /**
     * 打一个地图包。
     *
     * @param out     目标输出流（调用方负责关闭）
     * @param mapJson 线网 JSON 文本；里面的 {@code basemap.dir} 会被改写成 {@link #DIR_BASEMAP}
     * @param city    城市名，仅写进清单方便识别
     * @param entries 相对包根的瓦片路径，如 {@code basemap/10/841/386.webp}
     * @param reader  按名字打开源文件的回调
     * @throws IOException 读写失败
     */
    public static void writeBundle(OutputStream out, String mapJson, String city,
                                   List<String> entries, EntryReader reader) throws IOException {
        String normalized = normalizeBasemapDir(mapJson);

        JsonObject manifest = new JsonObject();
        manifest.addProperty("format", FORMAT_ID);
        manifest.addProperty("version", FORMAT_VERSION);
        manifest.addProperty("city", city == null ? "" : city);
        manifest.addProperty("map", ENTRY_MAP);
        manifest.addProperty("basemap", DIR_BASEMAP);
        manifest.addProperty("tiles", entries == null ? 0 : entries.size());
        manifest.addProperty("created", java.text.DateFormat.getDateTimeInstance()
                .format(new java.util.Date()));

        ZipOutputStream zos = new ZipOutputStream(out);
        try {
            // 清单和线网 JSON 体积小、重复度高，正常 deflate
            putBytes(zos, ENTRY_MANIFEST, GSON.toJson(manifest).getBytes(StandardCharsets.UTF_8), true);
            putBytes(zos, ENTRY_MAP, normalized.getBytes(StandardCharsets.UTF_8), true);

            if (entries != null) {
                for (String name : entries) {
                    // 瓦片是已压缩的 WebP，再 deflate 纯属浪费 CPU，直接 STORED。
                    // 单块只有十几 KB，读进内存再写，省掉一遍 CRC 预读。
                    try (InputStream in = reader.open(name)) {
                        putBytes(zos, name, readAllBytes(in), false);
                    }
                }
            }
            zos.finish();
        } finally {
            // 只 finish 不 close：输出流归调用方
            zos.flush();
        }
    }

    /**
     * 把 map.json 里的 {@code basemap.dir} 改成包内相对路径 {@code basemap}。
     * 导出时原件指向 {@code ../netmap/xxx/basemap}，到了包里必须自洽。
     */
    public static String normalizeBasemapDir(String mapJson) {
        return withBasemapDir(mapJson, DIR_BASEMAP);
    }

    /**
     * 把 {@code basemap.dir} 换成指定路径。
     *
     * <p>导出时用 {@code basemap}（包内自洽），导入解包时用
     * {@code ../netmap/<城市>/basemap}（相对 maps 目录解析）。</p>
     *
     * @param mapJson 线网 JSON
     * @param dir     新的底图目录，可为相对路径或绝对路径
     * @return 改写后的 JSON；没有 basemap 节点或解析失败时原样返回
     */
    public static String withBasemapDir(String mapJson, String dir) {
        if (mapJson == null || dir == null) return mapJson;
        try {
            JsonObject root = JsonParser.parseString(mapJson).getAsJsonObject();
            JsonObject bm = basemapObject(root);
            if (bm == null) return mapJson;      // 没有底图，原样返回
            bm.addProperty("dir", dir);
            return GSON.toJson(root);
        } catch (Exception e) {
            return mapJson;                      // 解析不了就别动，交给上层报错
        }
    }

    /**
     * 读 {@code basemap.dir}。
     *
     * @param mapJson 线网 JSON
     * @return 底图目录字符串；没有底图配置返回 {@code null}
     */
    public static String readBasemapDir(String mapJson) {
        if (mapJson == null) return null;
        try {
            JsonObject bm = basemapObject(JsonParser.parseString(mapJson).getAsJsonObject());
            if (bm == null || !bm.has("dir")) return null;
            String dir = bm.get("dir").getAsString();
            return dir == null || dir.trim().isEmpty() ? null : dir;
        } catch (Exception e) {
            return null;
        }
    }

    /**
     * 读城市名。清单里叫 {@code city}，线网里叫 {@code key_city}，两个都认。
     *
     * <p>导入时靠它决定底图解到哪个子目录，所以允许传入清单文本或线网文本。</p>
     *
     * @param json 清单或线网 JSON
     * @return 城市名；读不到返回 {@code null}
     */
    public static String readCity(String json) {
        if (json == null) return null;
        try {
            JsonObject root = JsonParser.parseString(json).getAsJsonObject();
            for (String key : new String[]{"city", "key_city"}) {
                if (root.has(key) && !root.get(key).isJsonNull()) {
                    String v = root.get(key).getAsString();
                    if (v != null && !v.trim().isEmpty()) return v.trim();
                }
            }
            return null;
        } catch (Exception e) {
            return null;
        }
    }

    /** 取 basemap 节点，兼容 {@code basemap} 和 {@code layout.basemap} 两种写法 */
    private static JsonObject basemapObject(JsonObject root) {
        if (root.has("basemap") && root.get("basemap").isJsonObject()) {
            return root.getAsJsonObject("basemap");
        }
        if (root.has("layout") && root.get("layout").isJsonObject()) {
            JsonObject layout = root.getAsJsonObject("layout");
            if (layout.has("basemap") && layout.get("basemap").isJsonObject()) {
                return layout.getAsJsonObject("basemap");
            }
        }
        return null;
    }

    // ======================== 内部工具 ========================

    private static void putBytes(ZipOutputStream zos, String name, byte[] data, boolean deflate)
            throws IOException {
        ZipEntry entry = new ZipEntry(name);
        entry.setMethod(deflate ? ZipEntry.DEFLATED : ZipEntry.STORED);
        if (!deflate) {
            java.util.zip.CRC32 crc = new java.util.zip.CRC32();
            crc.update(data, 0, data.length);
            entry.setSize(data.length);
            entry.setCompressedSize(data.length);
            entry.setCrc(crc.getValue());
        }
        zos.putNextEntry(entry);
        zos.write(data);
        zos.closeEntry();
    }

    private static byte[] readAllBytes(File file) throws IOException {
        try (InputStream in = new java.io.FileInputStream(file)) {
            return readAllBytes(in);
        }
    }

    private static byte[] readAllBytes(InputStream in) throws IOException {
        ByteArrayOutputStream bos = new ByteArrayOutputStream(64 * 1024);
        byte[] buf = new byte[16 * 1024];
        int n;
        while ((n = in.read(buf)) > 0) {
            bos.write(buf, 0, n);
        }
        return bos.toByteArray();
    }

    private static String readAll(InputStream in) throws IOException {
        return new String(readAllBytes(in), StandardCharsets.UTF_8);
    }

    /** 读完记得把 ZipFile 一起关掉，否则会漏文件句柄 */
    private static final class ZipEntryStream extends java.io.FilterInputStream {
        private final ZipFile zip;

        ZipEntryStream(InputStream in, ZipFile zip) {
            super(in);
            this.zip = zip;
        }

        @Override
        public void close() throws IOException {
            try {
                super.close();
            } finally {
                zip.close();
            }
        }
    }
}
