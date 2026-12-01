package com.rabbitc.subway.data;

import android.content.Context;
import android.content.SharedPreferences;
import android.content.res.AssetManager;
import android.util.Log;

import com.rabbitc.subway.utils.JsonFileUtils;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.zip.GZIPInputStream;
import java.util.zip.Inflater;
import java.util.zip.InflaterInputStream;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

/**
 * 地图数据加载器，负责从 assets 和内部存储中加载地铁数据文件。
 *
 * <p>支持的文件格式，按文件头自动识别（见 {@link MapBundle#kindOf}）：</p>
 * <ul>
 *   <li><b>.bmetro</b> — v2：zip 包，内含 {@code manifest.json}、{@code map.json}
 *       和 {@code basemap/} 底图瓦片</li>
 *   <li><b>.bmetro</b> — v1（旧）：gzip 压缩的线网 JSON，没有底图</li>
 *   <li><b>.json</b> — 纯文本线网 JSON</li>
 * </ul>
 *
 * <p>底图瓦片不进内存：导入 zip 包时会就地解包到
 * {@code filesDir/netmap/<城市>/basemap/}，运行期由 WebView 直接按
 * {@code file://} 读取，{@link #getMapBaseUrl} 负责给出正确的基准地址。</p>
 *
 * <p>加载策略（按优先级）：</p>
 * <ol>
 *   <li>如果 {@link DataCache} 中已有有效缓存，直接返回</li>
 *   <li>尝试加载上次使用的地图文件（通过 SharedPreferences 记录）</li>
 *   <li>按文件名字典序尝试内部存储中的地图文件</li>
 *   <li>按文件名字典序尝试 assets 中的地图文件</li>
 * </ol>
 *
 * <p>该类的所有方法均为静态方法，不可实例化。</p>
 *
 * @see DataCache
 * @see DataParser
 * @see MapBundle
 */
public final class DataLoader {

    private static final String TAG = "DataLoader";
    private static final String PREF_NAME = "subway_weights";
    private static final String KEY_LAST_MAP_FILE = "last_map_file";
    /** 用户导入的文件名集合：这些文件不参与“内置地图缓存副本”的自动刷新 */
    private static final String KEY_IMPORTED = "imported_map_names";
    private static final String MAPS_DIR = "maps";
    /** 底图瓦片在 filesDir 下的根目录，与 assets 里的 netmap 同名，路径规则一致 */
    private static final String NETMAP_DIR = "netmap";
    private static final String ASSET_MAP_DIR = "map";
    /** 解包时的临时目录名，成功后整体改名成城市目录 */
    private static final String PENDING_DIR = "__pending__";

    private DataLoader() {}

    // ======================== 公共入口 ========================

    /**
     * 加载地铁地图数据，是数据加载的主入口。
     *
     * <p>按优先级依次尝试：缓存验证、上次使用的地图文件、内部存储文件（按名字典序）、
     * assets 文件（按名字典序）。任一成功即返回 {@code true}。</p>
     *
     * @param context Android 上下文，用于访问 SharedPreferences 和文件系统
     * @return {@code true} 如果数据加载成功，{@code false} 如果所有来源均加载失败
     */
    public static boolean loadData(Context context) {
        DataCache cache = DataCache.getInstance();
        // 先复用进程内缓存，避免每次进入页面都重复读取和解析地图文件。
        if (cache.isCacheValid()) {
            return true;
        }

        SharedPreferences prefs = context.getSharedPreferences(PREF_NAME, Context.MODE_PRIVATE);
        String lastFile = prefs.getString(KEY_LAST_MAP_FILE, null);
        // 优先恢复用户上次选择的地图；文件损坏时再继续尝试其他来源。
        if (lastFile != null && loadMapByName(context, lastFile)) {
            return true;
        }

        File mapsDir = getMapsDir(context);
        File[] internalFiles = mapsDir.listFiles((dir, name) ->
                name.endsWith(".json") || name.endsWith(".bmetro"));
        if (internalFiles != null && internalFiles.length > 0) {
            List<File> fileList = new ArrayList<>();
            Collections.addAll(fileList, internalFiles);
            fileList.sort(Comparator.comparing(File::getName));
            String first = fileList.get(0).getName();
            // 内部存储文件按稳定顺序选择，保证没有历史记录时加载结果可预测。
            if (loadMapByName(context, first)) {
                return true;
            }
        }

        List<String> assetFiles = getAssetFiles(context);
        if (!assetFiles.isEmpty()) {
            return loadMapByName(context, assetFiles.get(0));
        }

        return false;
    }

    // ======================== 文件操作 ========================

    /**
     * 将 JSON 字符串保存为地图文件到内部存储的 maps 目录。
     *
     * @param context  Android 上下文
     * @param fileName 文件名（如 "beijing.json"）
     * @param json     JSON 格式的地图数据字符串
     */
    public static void saveMapToInternalStorage(Context context, String fileName, String json) {
        File mapsDir = getMapsDir(context);
        if (!mapsDir.exists() && !mapsDir.mkdirs()) {
            Log.e(TAG, "无法创建地图目录: " + mapsDir.getAbsolutePath());
            return;
        }
        File destFile = new File(mapsDir, fileName);
        try (FileOutputStream fos = new FileOutputStream(destFile)) {
            fos.write(json.getBytes());
            fos.flush();
            Log.d(TAG, "保存地图成功: " + fileName);
        } catch (Exception e) {
            Log.e(TAG, "保存地图失败: " + fileName, e);
        }
    }

    /**
     * 将原始字节数组保存为地图文件到内部存储的 maps 目录。
     *
     * <p>主要用于保存 .bmetro 格式的压缩数据文件。</p>
     *
     * @param context  Android 上下文
     * @param fileName 文件名（如 "beijing.bmetro"）
     * @param data     原始字节数据
     */
    // 新增：保存字节数组（用于 .bmetro）
    public static void saveMapBytesToInternalStorage(Context context, String fileName, byte[] data) {
        File mapsDir = getMapsDir(context);
        if (!mapsDir.exists() && !mapsDir.mkdirs()) {
            Log.e(TAG, "无法创建地图目录: " + mapsDir.getAbsolutePath());
            return;
        }
        File destFile = new File(mapsDir, fileName);
        try (FileOutputStream fos = new FileOutputStream(destFile)) {
            fos.write(data);
            fos.flush();
            Log.d(TAG, "保存地图（二进制）成功: " + fileName);
        } catch (Exception e) {
            Log.e(TAG, "保存地图（二进制）失败: " + fileName, e);
        }
    }

    /**
     * 把地图导出成自包含的 {@code .bmetro}（zip 包），线网 + 底图瓦片一起带走。
     *
     * <p>行为：</p>
     * <ul>
     *   <li>源文件已经是 zip 包 → 原样复制，保证一字节不改</li>
     *   <li>源文件是 .json / 旧版 gzip .bmetro → 现打一个包：{@code manifest.json} +
     *       {@code map.json}（{@code basemap.dir} 改写成包内相对路径）+ 全部瓦片</li>
     * </ul>
     *
     * <p>会遍历并读取全部瓦片，几万块时耗时以秒计，<b>不要放在主线程调用</b>。</p>
     *
     * @param context      Android 上下文
     * @param fileName     要导出的文件名（内部存储文件，或 assets 里的内置地图）
     * @param outputStream 目标输出流（调用方负责关闭）
     * @return {@code true} 导出成功
     */
    public static boolean exportMapToStream(Context context, String fileName, OutputStream outputStream) {
        try {
            File srcFile = new File(getMapsDir(context), fileName);

            // 已经是包，直接搬字节：省一次解压 + 重压缩，也避免改写过的字段。
            if (srcFile.exists() && MapBundle.kindOf(srcFile) == MapBundle.Kind.BUNDLE) {
                try (InputStream in = new FileInputStream(srcFile)) {
                    copyStream(in, outputStream);
                }
                outputStream.flush();
                Log.d(TAG, "导出成功（原样复制 zip 包）: " + fileName);
                return true;
            }

            // 取出线网 JSON，同时记住它是从内部还是 assets 读到的——决定后面去哪找瓦片。
            String mapJson;
            boolean internal = srcFile.exists();
            if (internal) {
                mapJson = MapBundle.readMapJson(srcFile);
            } else {
                byte[] raw;
                try (InputStream is = context.getAssets().open(ASSET_MAP_DIR + "/" + fileName)) {
                    raw = readBytesFromStream(is);
                }
                mapJson = MapBundle.readMapJson(raw);
            }

            TileSource tiles = resolveTileSource(context, internal, mapJson);
            List<String> entries = tiles == null ? Collections.<String>emptyList() : tiles.entries();
            String city = MapBundle.readCity(mapJson);

            MapBundle.writeBundle(outputStream, mapJson, city, entries, tiles);
            outputStream.flush();
            Log.d(TAG, "导出成功: " + fileName + "，瓦片 " + entries.size() + " 块");
            return true;
        } catch (Exception e) {
            Log.e(TAG, "导出失败: " + fileName, e);
            return false;
        }
    }

    /**
     * 从输入流导入地图文件到内部存储，返回实际落盘的文件名。
     *
     * <p>格式以文件头为准，后缀只作参考，因此导入 {@code .json} 后缀的 zip 包也能正确识别：</p>
     * <ul>
     *   <li>zip 包 → 解包：瓦片铺到 {@code filesDir/netmap/<城市>/basemap/}，
     *       {@code map.json} 的 {@code basemap.dir} 改写成
     *       {@code ../netmap/<城市>/basemap} 后存为 {@code <名>.json}</li>
     *   <li>gzip → 原样存为 {@code <名>.bmetro}（旧版 v1 格式，无底图）</li>
     *   <li>纯 JSON → 校验后存为 {@code <名>.json}</li>
     * </ul>
     *
     * @param context     Android 上下文
     * @param inputStream 输入流（调用方负责关闭）
     * @param fileName    原始文件名，只用来推导目标文件名
     * @return 实际保存的文件名；失败返回 {@code null}
     */
    public static String importMap(Context context, InputStream inputStream, String fileName) {
        try {
            byte[] allBytes = readBytesFromStream(inputStream);
            if (allBytes == null || allBytes.length == 0) {
                Log.e(TAG, "导入文件为空");
                return null;
            }

            String base = stripExtension(fileName);
            if (base.isEmpty()) {
                base = "imported_" + System.currentTimeMillis();
            }

            // 后缀不可信，一切以文件头为准。
            String saved;
            switch (MapBundle.kindOf(allBytes, allBytes.length)) {
                case BUNDLE:
                    saved = importBundle(context, allBytes, base);
                    break;
                case GZIP: {
                    saved = base + ".bmetro";
                    saveMapBytesToInternalStorage(context, saved, allBytes);
                    Log.d(TAG, "导入成功（v1 gzip）: " + saved);
                    break;
                }
                case JSON: {
                    String json = new String(allBytes, StandardCharsets.UTF_8);
                    new org.json.JSONObject(json);      // 基本校验，坏文件不落盘
                    saved = base + ".json";
                    saveMapToInternalStorage(context, saved, json);
                    Log.d(TAG, "导入成功（纯 JSON）: " + saved);
                    break;
                }
                default:
                    Log.e(TAG, "无法识别的文件格式: " + fileName);
                    return null;
            }
            // 记下来，别让它被“内置地图缓存副本”的刷新逻辑顶掉。
            markUserImported(context, saved);
            return saved;
        } catch (Exception e) {
            Log.e(TAG, "导入失败: " + fileName, e);
            return null;
        }
    }

    /**
     * 导入 zip 地图包：解包瓦片 + 改写底图路径 + 保存线网 JSON。
     *
     * <p>瓦片先落到 {@code netmap/__pending__/basemap}，读到清单拿到城市名后整体改名，
     * 这样只写一遍磁盘，也不怕清单排在瓦片后面。</p>
     *
     * @param context  Android 上下文
     * @param allBytes 包的全部字节
     * @param base     目标文件名主干（不含扩展名）
     * @return 实际保存的文件名
     * @throws IOException 包结构损坏或磁盘写入失败
     */
    private static String importBundle(Context context, byte[] allBytes, String base) throws IOException {
        File netmapRoot = new File(context.getFilesDir(), NETMAP_DIR);
        File pendingRoot = new File(netmapRoot, PENDING_DIR);
        File pendingBasemap = new File(pendingRoot, MapBundle.DIR_BASEMAP);
        deleteRecursively(pendingRoot);
        if (!pendingBasemap.isDirectory() && !pendingBasemap.mkdirs()) {
            throw new IOException("无法创建底图目录: " + pendingBasemap.getAbsolutePath());
        }

        String mapJson = null;
        String manifestJson = null;
        int tileCount = 0;

        try (ZipInputStream zin = new ZipInputStream(new ByteArrayInputStream(allBytes))) {
            ZipEntry entry;
            while ((entry = zin.getNextEntry()) != null) {
                String name = entry.getName();
                if (MapBundle.ENTRY_MAP.equals(name)) {
                    mapJson = new String(readBytesFromStream(zin), StandardCharsets.UTF_8);
                } else if (MapBundle.ENTRY_MANIFEST.equals(name)) {
                    manifestJson = new String(readBytesFromStream(zin), StandardCharsets.UTF_8);
                } else if (name.startsWith(MapBundle.DIR_BASEMAP + "/") && !entry.isDirectory()) {
                    // 保留 basemap/ 之后的层级，直接铺到 pendingBasemap 下
                    String rel = name.substring(MapBundle.DIR_BASEMAP.length() + 1);
                    if (rel.contains("..")) {
                        Log.w(TAG, "跳过可疑条目: " + name);     // zip-slip：别让它写到目录外面
                        continue;
                    }
                    File out = new File(pendingBasemap, rel);
                    File parent = out.getParentFile();
                    if (parent != null && !parent.isDirectory() && !parent.mkdirs()) {
                        throw new IOException("无法创建目录: " + parent.getAbsolutePath());
                    }
                    writeStream(zin, out);
                    tileCount++;
                }
            }
        }

        if (mapJson == null) {
            deleteRecursively(pendingRoot);
            throw new IOException("地图包里没有 " + MapBundle.ENTRY_MAP);
        }

        String city = MapBundle.readCity(manifestJson);
        if (city == null) city = MapBundle.readCity(mapJson);
        String dirKey = tileDirKey(city, base);

        // 同一城市重复导入时覆盖旧瓦片，避免留下上一份的残块。
        File finalRoot = new File(netmapRoot, dirKey);
        File finalBasemap = new File(finalRoot, MapBundle.DIR_BASEMAP);
        deleteRecursively(finalBasemap);
        if (!finalRoot.isDirectory() && !finalRoot.mkdirs()) {
            deleteRecursively(pendingRoot);
            throw new IOException("无法创建底图目录: " + finalRoot.getAbsolutePath());
        }
        if (!pendingBasemap.renameTo(finalBasemap)) {
            copyRecursively(pendingBasemap, finalBasemap);
        }
        deleteRecursively(pendingRoot);

        // 线网 JSON 里的地址原本是包内相对的 "basemap"，落到内部存储后必须换成
        // 相对 maps/ 的路径，WebView 才能按 file:// 找到。
        String relDir = "../" + NETMAP_DIR + "/" + dirKey + "/" + MapBundle.DIR_BASEMAP;
        String rewritten = MapBundle.withBasemapDir(mapJson, relDir);
        String targetName = base + ".json";
        saveMapToInternalStorage(context, targetName, rewritten);

        Log.d(TAG, "导入成功（zip 包）: " + targetName + "，城市 " + city
                + "，瓦片 " + tileCount + " 块 → " + finalBasemap.getAbsolutePath());
        return targetName;
    }

    /**
     * 从输入流导入地图文件（只关心成败的旧签名）。
     *
     * @param context     Android 上下文
     * @param inputStream 输入流（调用方负责关闭）
     * @param fileName    目标文件名
     * @return {@code true} 如果导入成功
     * @see #importMap(Context, InputStream, String)
     */
    public static boolean importMapFromStream(Context context, InputStream inputStream, String fileName) {
        return importMap(context, inputStream, fileName) != null;
    }

    /**
     * 删除内部存储中的指定地图文件。
     *
     * @param context  Android 上下文
     * @param fileName 要删除的文件名
     * @return {@code true} 如果文件存在且删除成功，{@code false} 否则
     */
    public static boolean deleteMapFile(Context context, String fileName) {
        File file = new File(getMapsDir(context), fileName);
        if (file.exists()) {
            boolean deleted = file.delete();
            if (deleted) {
                Log.d(TAG, "删除成功: " + fileName);
                unmarkUserImported(context, fileName);
            } else {
                Log.e(TAG, "删除失败: " + fileName);
            }
            return deleted;
        }
        return false;
    }

    // ======================== 查询 ========================

    /**
     * 获取内部存储中存放地图文件的 maps 目录。
     *
     * @param context Android 上下文
     * @return maps 目录的 File 对象
     */
    public static File getMapsDir(Context context) {
        return new File(context.getFilesDir(), MAPS_DIR);
    }

    /**
     * 获取所有可用的地图文件列表，包括内部存储文件和 assets 中文件。
     *
     * <p>���果按文件名字典序排列，内部存储文件优先于同名的 assets 文件。</p>
     *
     * @param context Android 上下文
     * @return 可用地图文件信息列表
     * @see MapFileInfo
     */
    public static List<MapFileInfo> getAvailableMaps(Context context) {
        List<MapFileInfo> result = new ArrayList<>();

        // 内部存储文件（.json 和 .bmetro）
        File mapsDir = getMapsDir(context);
        File[] internalFiles = mapsDir.listFiles((dir, name) ->
                name.endsWith(".json") || name.endsWith(".bmetro"));
        if (internalFiles != null) {
            for (File f : internalFiles) {
                result.add(new MapFileInfo(f.getName(), true, f.length()));
            }
        }

        // assets 文件（仅 .json，可扩展）
        List<String> assetFiles = getAssetFiles(context);
        for (String name : assetFiles) {
            boolean exists = false;
            for (MapFileInfo info : result) {
                if (info.fileName.equals(name)) {
                    exists = true;
                    break;
                }
            }
            if (!exists) {
                result.add(new MapFileInfo(name, false, 0));
            }
        }

        result.sort(Comparator.comparing(a -> a.fileName));
        return result;
    }

    // ======================== 核心加载 ========================

    /**
     * 按文件名加载地图数据并进行解析缓存。
     *
     * <p>按优先级尝试：</p>
     * <ol>
     *   <li>从内部存储加载（.bmetro → 解压 → 解析；.json → 直接解析）</li>
     *   <li>从 assets 加载（.bmetro → 解压 → 解析后自动保存到内部存储；.json → 直接解析后自动保存）</li>
     * </ol>
     * <p>从 assets 加载成功时会自动保存到内部存储并记录为上次使用文件。</p>
     *
     * @param context  Android 上下文
     * @param fileName 地图文件名
     * @return {@code true} 如果加载并解析成功，{@code false} 否则
     * @see DataParser#parse()
     */
    public static boolean loadMapByName(Context context, String fileName) {
        File internalFile = new File(getMapsDir(context), fileName);

        // 内置地图第一次加载会在内部存储留一份副本。副本不会自己更新，装上新版 APK 后
        // 它会一直盖住 assets 里的新内容（比如新加的 basemap 配置），所以先比一下长度，
        // 不一致就丢掉旧副本重新拷一份。用户自己导入的同名文件不参与这条规则。
        if (internalFile.exists() && !isUserImported(context, fileName)) {
            byte[] assetRaw = readAssetBytes(context, fileName);
            if (assetRaw != null && assetRaw.length != internalFile.length()) {
                Log.d(TAG, "内置地图已更新，丢弃旧缓存副本: " + fileName);
                if (!internalFile.delete()) {
                    Log.w(TAG, "旧副本删除失败: " + fileName);
                }
            }
        }

        // 先查内部存储；用户导入的数据应覆盖同名的内置地图。
        // 1. 尝试从内部存储加载
        if (internalFile.exists()) {
            try {
                // zip 包 / gzip / 纯文本三种形态由 MapBundle 统一识别
                String json = MapBundle.readMapJson(internalFile);
                if (parseAndCache(json, context, fileName)) {
                    return true;
                }
            } catch (Exception e) {
                Log.e(TAG, "内部地图读取失败: " + fileName, e);
            }
        }

        // 内部文件不存在或解析失败时，再从 assets 读取并缓存一份副本。
        // 2. 尝试从 assets 加载
        try {
            byte[] raw = readAssetBytes(context, fileName);
            if (raw == null) return false;
            String json = MapBundle.readMapJson(raw);
            if (parseAndCache(json, context, fileName)) {
                // 自动保存到内部存储（保持原格式）
                if (MapBundle.kindOf(raw, raw.length) == MapBundle.Kind.JSON) {
                    saveMapToInternalStorage(context, fileName, json);
                } else {
                    saveMapBytesToInternalStorage(context, fileName, raw);
                }
                saveLastMapFile(context, fileName);
                return true;
            }
        } catch (Exception e) {
            Log.e(TAG, "从 assets 加载失败", e);
        }

        return false;
    }

    /**
     * 标记这个文件名是用户导入的（而不是内置地图的缓存副本），刷新逻辑会绕开它。
     *
     * @param context  Android 上下文
     * @param fileName 文件名
     */
    public static void markUserImported(Context context, String fileName) {
        if (fileName == null || fileName.isEmpty()) return;
        SharedPreferences prefs = context.getSharedPreferences(PREF_NAME, Context.MODE_PRIVATE);
        java.util.Set<String> names = new java.util.HashSet<>(
                prefs.getStringSet(KEY_IMPORTED, Collections.<String>emptySet()));
        if (names.add(fileName)) {
            prefs.edit().putStringSet(KEY_IMPORTED, names).apply();
        }
    }

    /**
     * 取消“用户导入”标记（删除文件时调用）。
     *
     * @param context  Android 上下文
     * @param fileName 文件名
     */
    public static void unmarkUserImported(Context context, String fileName) {
        if (fileName == null || fileName.isEmpty()) return;
        SharedPreferences prefs = context.getSharedPreferences(PREF_NAME, Context.MODE_PRIVATE);
        java.util.Set<String> names = new java.util.HashSet<>(
                prefs.getStringSet(KEY_IMPORTED, Collections.<String>emptySet()));
        if (names.remove(fileName)) {
            prefs.edit().putStringSet(KEY_IMPORTED, names).apply();
        }
    }

    private static boolean isUserImported(Context context, String fileName) {
        SharedPreferences prefs = context.getSharedPreferences(PREF_NAME, Context.MODE_PRIVATE);
        return prefs.getStringSet(KEY_IMPORTED, Collections.<String>emptySet()).contains(fileName);
    }

    /**
     * 读 assets/map 下的地图文件。
     *
     * @param context  Android 上下文
     * @param fileName 文件名
     * @return 文件字节；assets 里没有这个文件返回 {@code null}
     */
    private static byte[] readAssetBytes(Context context, String fileName) {
        try (InputStream is = context.getAssets().open(ASSET_MAP_DIR + "/" + fileName)) {
            return readBytesFromStream(is);
        } catch (Exception e) {
            return null;
        }
    }

    // ======================== 底图地址 ========================

    /**
     * 给出 {@code basemap.dir} 该以哪个地址为基准解析，交给 WebView 的 {@code new URL(dir, base)}。
     *
     * <p>返回的是「地图文件自己的 file:// 地址」而不是目录地址——因为 JSON 里的
     * {@code dir} 写的是 {@code ../netmap/<城市>/basemap}，就是相对文件位置的。
     * 例：base 为 {@code file:///data/user/0/pkg/files/maps/北京.json}，
     * {@code ../netmap/beijing/basemap} 就落到 {@code ../../files/netmap/beijing/basemap}。</p>
     *
     * <p>瓦片优先找内部存储（用户导入的包），找不到再回落到 assets——内置地图首次加载时
     * 只把 JSON 复制进内部存储，瓦片还留在 assets 里。</p>
     *
     * @param context Android 上下文
     * @param mapJson 当前线网 JSON，用来读 {@code basemap.dir}
     * @return 用于解析相对底图路径的基准 URL
     */
    public static String getMapBaseUrl(Context context, String mapJson) {
        String name = getActiveMapName(context);
        String dir = MapBundle.readBasemapDir(mapJson);

        if (dir != null && name != null && !name.isEmpty()) {
            File internalRoot = new File(context.getFilesDir(), joinNormalize(MAPS_DIR, dir));
            if (internalRoot.isDirectory()) {
                File mapFile = new File(getMapsDir(context), name);
                return "file://" + encodePathTail(mapFile.getAbsolutePath());
            }
        }
        if (name == null || name.isEmpty()) {
            return "file:///android_asset/" + ASSET_MAP_DIR + "/";
        }
        return "file:///android_asset/" + ASSET_MAP_DIR + "/" + encodePathTail(name);
    }


    // ======================== 私有辅助 ========================

    /**
     * 解析 JSON 数据并填充缓存，同时记录使用的文件名到 SharedPreferences。
     *
     * @param json     JSON 格式的地图数据字符串
     * @param context  Android 上下文
     * @param fileName 当前使用的文件名
     * @return {@code true} 如果解析成功，{@code false} 否则
     */
    private static boolean parseAndCache(String json, Context context, String fileName) {
        DataCache cache = DataCache.getInstance();
        String previousJson = cache.getJsonData();
        try {
            // 解析前清理旧地图，防止新旧城市的索引混在一起。
            cache.clear();
            cache.setJsonData(json);
            DataParser.parse();
            // 只有完整解析成功后才记录“上次使用文件”。
            saveLastMapFile(context, fileName);
            return true;
        } catch (Exception e) {
            cache.clear();
            if (previousJson != null) {
                try {
                    cache.setJsonData(previousJson);
                    DataParser.parse();
                } catch (Exception restoreError) {
                    cache.clear();
                    Log.e(TAG, "恢复原地图失败", restoreError);
                }
            }
            Log.e(TAG, "解析地图失败", e);
            return false;
        }
    }

    /**
     * 保存最近一次成功加载的地图文件名到 SharedPreferences。
     *
     * @param context  Android 上下文
     * @param fileName 文件名
     */
    private static void saveLastMapFile(Context context, String fileName) {
        SharedPreferences prefs = context.getSharedPreferences(PREF_NAME, Context.MODE_PRIVATE);
        prefs.edit().putString(KEY_LAST_MAP_FILE, fileName).apply();
    }

    /**
     * 获取 assets/map 目录下所有 .json 和 .bmetro 文件列表��按文件名字典序排列。
     *
     * @param context Android 上下文
     * @return 文件名列表（仅文件名，不含路径）
     */
    public static String getActiveMapName(Context context) {
        return context.getSharedPreferences(PREF_NAME, Context.MODE_PRIVATE)
                .getString(KEY_LAST_MAP_FILE, null);
    }

    public static List<String> getBuiltInMaps(Context context) {
        return getAssetFiles(context);
    }

    public static String readBuiltInMap(Context context, String name) throws Exception {
        if (!getAssetFiles(context).contains(name)) {
            throw new IllegalArgumentException("请选择内置地图");
        }
        try (InputStream input = context.getAssets().open("map/" + name)) {
            byte[] data = readBytesFromStream(input);
            return name.endsWith(".bmetro") ? decompressGzip(data) : new String(data, StandardCharsets.UTF_8);
        }
    }

    private static List<String> getAssetFiles(Context context) {
        try {
            String[] assetsFiles = context.getAssets().list("map");
            if (assetsFiles == null) return Collections.emptyList();
            List<String> jsonFiles = new ArrayList<>();
            for (String name : assetsFiles) {
                if (name.endsWith(".json") || name.endsWith(".bmetro")) {
                    jsonFiles.add(name);
                }
            }
            Collections.sort(jsonFiles);
            return jsonFiles;
        } catch (Exception e) {
            Log.e(TAG, "读取 assets 目录失败", e);
            return Collections.emptyList();
        }
    }

    /**
     * 解压压缩数据，自动试探 GZip 和 deflate (zlib) 两种格式。
     *
     * <p>GZip 格式的文件头以 {@code 0x1F 0x8B} 开头。若 GZip 解压失败，则回退到
     * deflate (zlib) 解压方式。</p>
     *
     * @param compressed 压缩后的字节数组
     * @return 解压后的 JSON 字符串
     * @throws Exception 解压失败时抛出
     */
    // ---------- 新增 GZip 解压 ----------
    private static String decompressGzip(byte[] compressed) throws Exception {
        Log.d(TAG, "文件头: " + String.format("%02X %02X", compressed[0], compressed[1]));
        // 部分编辑器输出的是标准 GZip，另一部分输出 zlib/deflate；按顺序尝试兼容两者。
        // 先尝试 GZip
        try {
            return decompressGZipInternal(compressed);
        } catch (IOException e) {
            try {
            Log.w(TAG, "不是 GZip 格式，尝试 Deflate (zlib)");
            // 尝试 Deflate (zlib)
            return decompressZlib(compressed);
            } catch (Exception ee)
            { Log.w(TAG, ee); return ""; }
        }
    }

    /**
     * 使用 GZip 流解压字节数组。
     *
     * @param compressed 经过 GZip 压缩的字节数组
     * @return 解压后的 UTF-8 字符串
     * @throws IOException 解压失败时抛出
     */
    private static String decompressGZipInternal(byte[] compressed) throws IOException {
        try (ByteArrayOutputStream baos = new ByteArrayOutputStream();
             GZIPInputStream gzip = new GZIPInputStream(new ByteArrayInputStream(compressed))) {
            byte[] buffer = new byte[4096];
            int len;
            while ((len = gzip.read(buffer)) > 0) {
                baos.write(buffer, 0, len);
            }
            return new String(baos.toByteArray(), StandardCharsets.UTF_8);
        }
    }

    /**
     * 使用 deflate (zlib) 算法解压字节数组。
     *
     * <p>使用 {@link Inflater} 且传入 {@code true} 表示期望 zlib 包装头。</p>
     *
     * @param compressed 经过 deflate 压缩的字节数组
     * @return 解压后的 UTF-8 字符串
     * @throws Exception 解压失败时抛出
     */
    private static String decompressZlib(byte[] compressed) throws Exception {
        Inflater inflater = new Inflater(true); // true 表示 zlib 头
        inflater.setInput(compressed);
        ByteArrayOutputStream baos = new ByteArrayOutputStream();
        byte[] buffer = new byte[8192];
        while (!inflater.finished()) {
            int count = inflater.inflate(buffer);
            baos.write(buffer, 0, count);
        }
        inflater.end();
        return new String(baos.toByteArray(), StandardCharsets.UTF_8);
    }

    /**
     * 读取文件全部字节。
     *
     * @param file 目标文件
     * @return 文件的完整字节数组
     * @throws IOException 读取失败时抛出
     */
    // 读取文件全部字节
    private static byte[] readBytesFromFile(File file) throws IOException {
        try (FileInputStream fis = new FileInputStream(file)) {
            return readBytesFromStream(fis);
        }
    }

    /**
     * 将输入流中的所有字节读入字节数组。
     *
     * @param is 输入流
     * @return 包含流中所有字节的数组
     * @throws IOException 读取失败时抛出
     */
    private static byte[] readBytesFromStream(InputStream is) throws IOException {
        ByteArrayOutputStream baos = new ByteArrayOutputStream();
        byte[] buffer = new byte[4096];
        int len;
        while ((len = is.read(buffer)) > 0) {
            baos.write(buffer, 0, len);
        }
        return baos.toByteArray();
    }

    // ======================== 底图与打包辅助 ========================

    /**
     * 导出时按名字提供瓦片的能力。assets 和内部存储各来一套实现，
     * 上层 {@link MapBundle#writeBundle} 不关心瓦片到底在哪。
     */
    private interface TileSource extends MapBundle.EntryReader {
        /**
         * @return 相对包根的条目名，形如 {@code basemap/10/841/386.webp}，已排序
         * @throws IOException 列目录失败
         */
        List<String> entries() throws IOException;
    }

    /** 从 assets 目录读瓦片 */
    private static final class AssetTileSource implements TileSource {
        private final AssetManager assets;
        private final String root;

        AssetTileSource(AssetManager assets, String root) {
            this.assets = assets;
            this.root = root;
        }

        @Override
        public List<String> entries() throws IOException {
            List<String> out = new ArrayList<>();
            walkAssets(assets, root, MapBundle.DIR_BASEMAP, out);
            Collections.sort(out);
            return out;
        }

        @Override
        public InputStream open(String name) throws IOException {
            return assets.open(root + "/" + stripBasemapPrefix(name));
        }
    }

    /** 从内部存储目录读瓦片 */
    private static final class FileTileSource implements TileSource {
        private final File root;

        FileTileSource(File root) {
            this.root = root;
        }

        @Override
        public List<String> entries() {
            List<String> out = new ArrayList<>();
            walkFiles(root, MapBundle.DIR_BASEMAP, out);
            Collections.sort(out);
            return out;
        }

        @Override
        public InputStream open(String name) throws IOException {
            return new FileInputStream(new File(root, stripBasemapPrefix(name)));
        }
    }

    /**
     * 按 {@code basemap.dir} 找到真正存放瓦片的目录。
     *
     * @param context  Android 上下文
     * @param internal 线网 JSON 是否来自内部存储（决定先查哪边）
     * @param mapJson  线网 JSON
     * @return 瓦片源；没有底图配置或目录不存在返回 {@code null}
     */
    private static TileSource resolveTileSource(Context context, boolean internal, String mapJson) {
        String dir = MapBundle.readBasemapDir(mapJson);
        if (dir == null) return null;
        if (internal) {
            File root = new File(context.getFilesDir(), joinNormalize(MAPS_DIR, dir));
            if (root.isDirectory()) return new FileTileSource(root);
            // 内置地图首次加载时只把 JSON 复制进内部存储，瓦片仍在 assets，继续往下找。
        }
        String assetPath = joinNormalize(ASSET_MAP_DIR, dir);
        if (assetDirExists(context.getAssets(), assetPath)) {
            return new AssetTileSource(context.getAssets(), assetPath);
        }
        return null;
    }

    /**
     * 把 {@code rel} 接在 {@code base} 后面，并就地消掉 {@code .} 和 {@code ..}。
     *
     * <p>assets 没有真实目录，{@code new File(base, rel)} 那种偷懒办法在这儿用不了，
     * 所以统一在字符串层面算一遍，内部存储也走同一条路，保证两边结果一致。</p>
     *
     * @param base 基准目录，如 {@code maps}、{@code map}
     * @param rel  相对路径，如 {@code ../netmap/beijing/basemap}
     * @return 归一化后的相对路径，不含前导斜杠
     */
    private static String joinNormalize(String base, String rel) {
        if (rel == null || rel.isEmpty()) return base;
        String combined = rel.startsWith("/") ? rel.substring(1) : base + "/" + rel;
        ArrayDeque<String> stack = new ArrayDeque<>();
        for (String seg : combined.split("/")) {
            if (seg.isEmpty() || ".".equals(seg)) continue;
            if ("..".equals(seg)) {
                if (!stack.isEmpty()) stack.removeLast();
            } else {
                stack.addLast(seg);
            }
        }
        StringBuilder sb = new StringBuilder();
        for (String seg : stack) {
            if (sb.length() > 0) sb.append('/');
            sb.append(seg);
        }
        return sb.toString();
    }

    /** 只对路径末段做百分号编码，斜杠得留着（中文文件名在 file:// 下必须编码） */
    private static String encodePathTail(String path) {
        int slash = path.lastIndexOf('/');
        String head = slash >= 0 ? path.substring(0, slash + 1) : "";
        String tail = slash >= 0 ? path.substring(slash + 1) : path;
        try {
            tail = java.net.URLEncoder.encode(tail, "UTF-8").replace("+", "%20");
        } catch (Exception ignored) {
            // 编码失败就原样用，WebView 对中文路径也能凑合
        }
        return head + tail;
    }

    /**
     * 已知城市的拼音目录名，与 {@code assets/netmap} 下的目录保持一致。
     * 导入的包落到内部存储时沿用同一套命名，两种来源的地图才能共用一套路径规则。
     */
    private static final String[][] CITY_DIR_KEYS = {
            {"北京", "beijing"},
            {"上海", "shanghai"},
            {"广州", "guangzhou"},
            {"深圳", "shenzhen"},
    };

    /**
     * 给解包出来的瓦片挑一个目录名。
     *
     * <p>不能直接用中文城市名：{@code file://} 下中文目录时不时抽风。已知城市用拼音，
     * 未知城市先试着榨出 ASCII，实在没有就用哈希——反正只是个目录名。</p>
     *
     * @param city     清单或线网里的城市名，可为 {@code null}
     * @param fallback 城市名缺失时的兜底串（通常是文件名主干）
     * @return 安全的目录名
     */
    private static String tileDirKey(String city, String fallback) {
        if (city != null) {
            String c = city.trim()
                    .replace("地铁", "").replace("轨道交通", "").trim();
            for (String[] pair : CITY_DIR_KEYS) {
                if (pair[0].equals(c)) return pair[1];
            }
            StringBuilder sb = new StringBuilder();
            for (int i = 0; i < c.length(); i++) {
                char ch = c.charAt(i);
                if (ch >= 'a' && ch <= 'z') sb.append(ch);
                else if (ch >= 'A' && ch <= 'Z') sb.append(Character.toLowerCase(ch));
                else if (ch >= '0' && ch <= '9') sb.append(ch);
                else if (ch == ' ' || ch == '-' || ch == '_') sb.append('_');
            }
            if (sb.length() >= 2) return sb.toString();
        }
        String seed = city == null ? String.valueOf(fallback) : city;
        return "c" + Integer.toHexString(seed.hashCode());
    }

    /** 去掉目录和扩展名，只留文件名主干 */
    private static String stripExtension(String fileName) {
        if (fileName == null) return "";
        String name = fileName.trim();
        int slash = Math.max(name.lastIndexOf('/'), name.lastIndexOf('\\'));
        if (slash >= 0) name = name.substring(slash + 1);
        int dot = name.lastIndexOf('.');
        if (dot > 0) name = name.substring(0, dot);
        return name.trim();
    }

    /** 包内条目名去掉 {@code basemap/} 前缀，变成相对瓦片根的路径 */
    private static String stripBasemapPrefix(String entryName) {
        String prefix = MapBundle.DIR_BASEMAP + "/";
        return entryName.startsWith(prefix) ? entryName.substring(prefix.length()) : entryName;
    }

    /** 递归列 assets 目录，{@code entryPrefix} 是写进包里的条目名前缀 */
    private static void walkAssets(AssetManager assets, String absDir, String entryPrefix, List<String> out)
            throws IOException {
        String[] names = assets.list(absDir);
        if (names == null || names.length == 0) return;
        for (String name : names) {
            String abs = absDir + "/" + name;
            String[] children = assets.list(abs);
            if (children != null && children.length > 0) {
                walkAssets(assets, abs, entryPrefix + "/" + name, out);
            } else {
                out.add(entryPrefix + "/" + name);
            }
        }
    }

    /** 递归列真实目录 */
    private static void walkFiles(File dir, String entryPrefix, List<String> out) {
        File[] children = dir.listFiles();
        if (children == null) return;
        for (File child : children) {
            String entry = entryPrefix + "/" + child.getName();
            if (child.isDirectory()) {
                walkFiles(child, entry, out);
            } else {
                out.add(entry);
            }
        }
    }

    private static boolean assetDirExists(AssetManager assets, String path) {
        try {
            String[] names = assets.list(path);
            return names != null && names.length > 0;
        } catch (Exception e) {
            return false;
        }
    }

    private static void copyStream(InputStream in, OutputStream out) throws IOException {
        byte[] buffer = new byte[16 * 1024];
        int len;
        while ((len = in.read(buffer)) > 0) {
            out.write(buffer, 0, len);
        }
    }

    /** 把一个 entry 的当前内容整个写到目标文件 */
    private static void writeStream(InputStream in, File dest) throws IOException {
        try (OutputStream out = new FileOutputStream(dest)) {
            copyStream(in, out);
        }
    }

    /** 目录整体复制；跨文件系统 renameTo 失败时的兜底 */
    private static void copyRecursively(File src, File dest) throws IOException {
        if (src.isDirectory()) {
            if (!dest.isDirectory() && !dest.mkdirs()) {
                throw new IOException("无法创建目录: " + dest.getAbsolutePath());
            }
            File[] children = src.listFiles();
            if (children == null) return;
            for (File child : children) {
                copyRecursively(child, new File(dest, child.getName()));
            }
        } else {
            File parent = dest.getParentFile();
            if (parent != null && !parent.isDirectory() && !parent.mkdirs()) {
                throw new IOException("无法创建目录: " + parent.getAbsolutePath());
            }
            try (InputStream in = new FileInputStream(src);
                 OutputStream out = new FileOutputStream(dest)) {
                copyStream(in, out);
            }
        }
    }

    private static void deleteRecursively(File file) {
        if (file == null || !file.exists()) return;
        if (file.isDirectory()) {
            File[] children = file.listFiles();
            if (children != null) {
                for (File child : children) deleteRecursively(child);
            }
        }
        if (!file.delete()) {
            Log.w(TAG, "删除失败: " + file.getAbsolutePath());
        }
    }
}
