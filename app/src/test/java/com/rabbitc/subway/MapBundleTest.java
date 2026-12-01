package com.rabbitc.subway;

import static org.junit.Assert.assertArrayEquals;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;

import com.rabbitc.subway.data.MapBundle;

import org.junit.Test;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.zip.GZIPOutputStream;

/**
 * {@link MapBundle} 的格式识别与打包/解包往返测试。
 *
 * <p>纯 JVM 跑，不碰 Android API：只用到 Gson 和 java.util.zip。</p>
 */
public class MapBundleTest {

    /** 最小可用的线网 JSON：只要能被 Gson 解析、带 basemap 节点即可 */
    private static final String MAP_JSON = "{"
            + "\"key_city\":\"北京\","
            + "\"stations\":{\"a\":{\"lon\":116.4,\"lat\":39.9}},"
            + "\"basemap\":{\"dir\":\"../netmap/beijing/basemap\",\"zmin\":10,\"zmax\":13,\"ext\":\"webp\"}"
            + "}";

    private static final List<String> TILE_NAMES = Arrays.asList(
            "basemap/10/841/386.webp",
            "basemap/11/1682/772.webp");

    // ==================== 格式识别 ====================

    @Test
    public void kindOfDetectsZipGzipAndPlainJson() throws Exception {
        byte[] zip = buildBundle();
        assertEquals(MapBundle.Kind.BUNDLE, MapBundle.kindOf(zip, zip.length));

        ByteArrayOutputStream gz = new ByteArrayOutputStream();
        try (GZIPOutputStream out = new GZIPOutputStream(gz)) {
            out.write(MAP_JSON.getBytes(StandardCharsets.UTF_8));
        }
        byte[] gzip = gz.toByteArray();
        assertEquals(MapBundle.Kind.GZIP, MapBundle.kindOf(gzip, gzip.length));

        byte[] json = MAP_JSON.getBytes(StandardCharsets.UTF_8);
        assertEquals(MapBundle.Kind.JSON, MapBundle.kindOf(json, json.length));

        // 带 BOM、带前导空白的 JSON 也得认出来
        byte[] messy = ("\uFEFF \r\n\t" + MAP_JSON).getBytes(StandardCharsets.UTF_8);
        assertEquals(MapBundle.Kind.JSON, MapBundle.kindOf(messy, messy.length));

        byte[] garbage = "not a map at all".getBytes(StandardCharsets.UTF_8);
        assertEquals(MapBundle.Kind.UNKNOWN, MapBundle.kindOf(garbage, garbage.length));
        assertEquals(MapBundle.Kind.UNKNOWN, MapBundle.kindOf(new byte[0], 0));
    }

    @Test
    public void kindOfWorksOnRealFiles() throws Exception {
        File dir = Files.createTempDirectory("bmetro-kind").toFile();
        try {
            File bundle = new File(dir, "a.bmetro");
            Files.write(bundle.toPath(), buildBundle());
            assertEquals(MapBundle.Kind.BUNDLE, MapBundle.kindOf(bundle));

            File json = new File(dir, "b.json");
            Files.write(json.toPath(), MAP_JSON.getBytes(StandardCharsets.UTF_8));
            assertEquals(MapBundle.Kind.JSON, MapBundle.kindOf(json));

            assertEquals(MapBundle.Kind.UNKNOWN, MapBundle.kindOf(new File(dir, "missing.json")));
        } finally {
            deleteDir(dir);
        }
    }

    // ==================== 打包 / 解包 ====================

    @Test
    public void writeBundleThenReadBackPreservesMapJson() throws Exception {
        byte[] bundle = buildBundle();

        // 1. 从内存读，等价于导入时走 assets / Uri 那条路
        String fromMemory = MapBundle.readMapJson(bundle);
        assertTrue(fromMemory.contains("\"key_city\":\"北京\""));
        // 导出时 dir 被改写成包内相对路径
        assertEquals(MapBundle.DIR_BASEMAP, MapBundle.readBasemapDir(fromMemory));

        // 2. 从磁盘读，等价于内部存储里的 .bmetro
        File dir = Files.createTempDirectory("bmetro-read").toFile();
        try {
            File file = new File(dir, "北京地铁.bmetro");
            Files.write(file.toPath(), bundle);
            String fromFile = MapBundle.readMapJson(file);
            assertEquals(2, MapBundle.readTileCount(file));

            // 3. 往里取瓦片
            try (InputStream in = MapBundle.openBasemapEntry(file, "/basemap/10/841/386.webp")) {
                assertArrayEquals(tileBytes("basemap/10/841/386.webp"), in.readAllBytes());
            }
            // 不存在的条目返回 null，越界的 .. 直接拒绝
            assertNull(MapBundle.openBasemapEntry(file, "basemap/10/0/0.webp"));
            assertNull(MapBundle.openBasemapEntry(file, "../manifest.json"));
        } finally {
            deleteDir(dir);
        }
    }

    @Test
    public void manifestCarriesFormatAndCity() throws Exception {
        byte[] bundle = buildBundle();
        String manifest = readEntry(bundle, MapBundle.ENTRY_MANIFEST);
        assertTrue(manifest.contains(MapBundle.FORMAT_ID));
        assertTrue(manifest.contains("\"version\":" + MapBundle.FORMAT_VERSION));
        assertTrue(manifest.contains("北京"));
        assertTrue(manifest.contains("\"tiles\":2"));
    }

    // ==================== 字段读写 ====================

    @Test
    public void basemapDirAndCityHelpers() {
        assertEquals("../netmap/beijing/basemap", MapBundle.readBasemapDir(MAP_JSON));
        assertEquals("北京", MapBundle.readCity(MAP_JSON));

        String rewritten = MapBundle.withBasemapDir(MAP_JSON, "../netmap/beijing/basemap");
        assertEquals("../netmap/beijing/basemap", MapBundle.readBasemapDir(rewritten));

        // 没有 basemap 节点时原样返回，绝不能凭空造一个出来
        String noBasemap = "{\"key_city\":\"上海\"}";
        assertNull(MapBundle.readBasemapDir(noBasemap));
        assertEquals(noBasemap, MapBundle.withBasemapDir(noBasemap, "basemap"));
        assertEquals("上海", MapBundle.readCity(noBasemap));

        // 坏 JSON 不能让调用方崩
        assertNull(MapBundle.readBasemapDir("{oops"));
        assertNull(MapBundle.readCity(null));
        assertEquals("{oops", MapBundle.withBasemapDir("{oops", "basemap"));

        // layout.basemap 的旧写法也要兼容
        String legacy = "{\"layout\":{\"basemap\":{\"dir\":\"x/basemap\"}}}";
        assertEquals("x/basemap", MapBundle.readBasemapDir(legacy));
        assertEquals("basemap", MapBundle.readBasemapDir(MapBundle.withBasemapDir(legacy, "basemap")));
    }

    // ==================== 辅助 ====================

    /** 打一个带两块假瓦片的包 */
    private static byte[] buildBundle() throws Exception {
        Map<String, byte[]> source = new LinkedHashMap<>();
        for (String name : TILE_NAMES) {
            source.put(name, tileBytes(name));
        }
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        MapBundle.writeBundle(out, MAP_JSON, "北京", new ArrayList<>(source.keySet()),
                name -> new ByteArrayInputStream(source.get(name)));
        return out.toByteArray();
    }

    /** 每块瓦片内容不同，才能验证取到的确实是那一条 */
    private static byte[] tileBytes(String name) {
        byte[] raw = ("tile:" + name).getBytes(StandardCharsets.UTF_8);
        byte[] padded = new byte[512];
        Arrays.fill(padded, (byte) 0x42);
        System.arraycopy(raw, 0, padded, 0, raw.length);
        return padded;
    }

    /** 直接读包里某个文本条目 */
    private static String readEntry(byte[] bundle, String name) throws Exception {
        try (java.util.zip.ZipInputStream zin =
                     new java.util.zip.ZipInputStream(new ByteArrayInputStream(bundle))) {
            java.util.zip.ZipEntry entry;
            while ((entry = zin.getNextEntry()) != null) {
                if (name.equals(entry.getName())) {
                    return new String(zin.readAllBytes(), StandardCharsets.UTF_8);
                }
            }
        }
        throw new IllegalStateException("包里没有 " + name);
    }

    private static void deleteDir(File file) {
        File[] children = file.listFiles();
        if (children != null) {
            for (File child : children) deleteDir(child);
        }
        //noinspection ResultOfMethodCallIgnored
        file.delete();
    }
}
