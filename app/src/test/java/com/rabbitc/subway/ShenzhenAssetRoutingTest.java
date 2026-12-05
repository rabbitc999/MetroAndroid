package com.rabbitc.subway;

import com.rabbitc.subway.algorithm.MetroGraph;
import com.rabbitc.subway.data.DataCache;
import com.rabbitc.subway.data.DataParser;
import com.rabbitc.subway.data.PathResult;
import com.rabbitc.subway.data.SearchWeight;

import org.junit.After;
import org.junit.Ignore;
import org.junit.Test;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Set;

import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertTrue;

/**
 * 用真实资产跑一遍深圳线网，保证「应人石 → 罗湖」这类常规查询在 App 侧可规划。
 */
public class ShenzhenAssetRoutingTest {
    private final DataCache cache = DataCache.getInstance();

    @After
    public void clearCache() {
        cache.clear();
    }

    private void loadShenzhen() throws Exception {
        Path p = Paths.get("src", "main", "assets", "map", "深圳地铁.json");
        if (!Files.exists(p)) {
            p = Paths.get("app", "src", "main", "assets", "map", "深圳地铁.json");
        }
        String json = new String(Files.readAllBytes(p), StandardCharsets.UTF_8);
        cache.setJsonData(json);
        DataParser.parse();
    }

    private PathResult route(String from, String to) {
        MetroGraph graph = new MetroGraph();
        graph.buildGraphs(cache.getMetroData(), cache.getKeyCity());
        return graph.findTransferPath(from, to, new SearchWeight(0, 0, 0, 1, 0, 0));
    }

    @Test
    public void yingrenshiToLuohuIsRoutable() throws Exception {
        loadShenzhen();
        MetroGraph graph = new MetroGraph();
        graph.buildGraphs(cache.getMetroData(), cache.getKeyCity());
        Set<String> all = graph.getAllStations();
        System.out.println("GRAPH_STATIONS=" + all.size()
                + " HAS_YING=" + all.contains("应人石")
                + " HAS_LUOHU=" + all.contains("罗湖"));
        String dirKey = com.rabbitc.subway.utils.GraphKeyUtils.makeDirKey(
                "SZ13", "李松蓢", "深圳湾口岸");
        System.out.println("SZ13_0 dirKey=" + dirKey
                + " dist应人石→百旺=" + graph.getDistanceInDirection(dirKey, "应人石", "百旺"));
        System.out.println("应人石 dirs=" + com.rabbitc.subway.data.DataCache.getInstance()
                .getStationIndex().get("应人石").lines.size());
        System.out.println("FUTURE_YING=" + com.rabbitc.subway.utils.StationUtils.isFutureStation("应人石")
                + " FUTURE_LUOHU=" + com.rabbitc.subway.utils.StationUtils.isFutureStation("罗湖"));
        PathResult r = graph.findTransferPath("应人石", "罗湖",
                new SearchWeight(1, 0.5, 0, 0.01, 0.1, 0));
        System.out.println("PATH=" + (r == null ? "null" : r.path));
        assertNotNull("应人石 → 罗湖 应该有路径", r);
        assertTrue(r.path.size() >= 2);
        assertTrue("路径应包含起点: " + r.path, r.path.toString().contains("应人石"));
        assertTrue("路径应包含终点: " + r.path, r.path.toString().contains("罗湖"));
    }

    @Test
    public void virtualTransferSwitchBlocksWalkRoutes() throws Exception {
        loadShenzhen();
        com.rabbitc.subway.utils.VirtualTransferMode.setCachedForTest(false);
        try {
            MetroGraph graph = new MetroGraph();
            graph.buildGraphs(cache.getMetroData(), cache.getKeyCity());
            PathResult r = graph.findTransferPath("梅塘", "深理工",
                    new SearchWeight(0, 0, 0, 1, 0, 0));
            assertTrue("关闭虚拟换乘后 梅塘↔深理工 不应连通",
                    r == null || r.path == null || r.path.isEmpty() || r.transfers == -1);
            PathResult random = graph.findRandomPath("梅塘", "坪地六联",
                    new SearchWeight(0, 0, 0, 1, 0, 0), 4);
            assertTrue("关闭虚拟换乘后随机路线也不能步行",
                    random == null || random.path == null || random.path.isEmpty()
                            || random.transfers == -1);
        } finally {
            com.rabbitc.subway.utils.VirtualTransferMode.setCachedForTest(null);
        }
    }

    @Test
    public void thirtyRandomRoutesStayValid() throws Exception {
        loadShenzhen();
        MetroGraph graph = new MetroGraph();
        graph.buildGraphs(cache.getMetroData(), cache.getKeyCity());
        for (int i = 0; i < 30; i++) {
            PathResult r = graph.findRandomPath("福田口岸", "双拥街",
                    new SearchWeight(0, 0, 0, 1, 0, 0), 8);
            assertNotNull("第 " + i + " 次随机路线为空", r);
            assertTrue("第 " + i + " 次随机路线无路径", !r.path.isEmpty());
            assertTrue(r.path.get(0).contains("福田口岸"));
            assertTrue(r.path.get(r.path.size() - 1).contains("双拥街"));
            for (com.rabbitc.subway.data.RouteSegment s : graph.getRouteSegments(r.path)) {
                assertNotNull("第 " + i + " 次分段为空", s);
            }
        }
    }

    @Test
    public void thirtyRandomRoutesWithoutVirtualTransferNeverWalk() throws Exception {
        loadShenzhen();
        com.rabbitc.subway.utils.VirtualTransferMode.setCachedForTest(false);
        try {
            MetroGraph graph = new MetroGraph();
            graph.buildGraphs(cache.getMetroData(), cache.getKeyCity());
            for (int i = 0; i < 30; i++) {
                PathResult r = graph.findRandomPath("福田口岸", "双拥街",
                        new SearchWeight(0, 0, 0, 1, 0, 0), 8);
                if (r == null || r.path == null || r.path.isEmpty()) continue;
                for (com.rabbitc.subway.data.RouteSegment s : graph.getRouteSegments(r.path)) {
                    assertTrue("关闭虚拟换乘后不应出现步行段（第 " + i + " 次）", !s.isWalk);
                }
            }
        } finally {
            com.rabbitc.subway.utils.VirtualTransferMode.setCachedForTest(null);
        }
    }

    @Test
    public void thirtyLongestRoutesStayValid() throws Exception {
        loadShenzhen();
        MetroGraph graph = new MetroGraph();
        graph.buildGraphs(cache.getMetroData(), cache.getKeyCity());
        for (int i = 0; i < 30; i++) {
            PathResult r = graph.findLongestPath("福田口岸", "双拥街",
                    new SearchWeight(0, 0, 0, 1, 0, 0), 8);
            assertNotNull("第 " + i + " 次最长路线为空", r);
            assertTrue(!r.path.isEmpty());
        }
    }

    @Test
    public void randomPathIsValid() throws Exception {
        loadShenzhen();
        MetroGraph graph = new MetroGraph();
        graph.buildGraphs(cache.getMetroData(), cache.getKeyCity());
        PathResult r = graph.findRandomPath("福田口岸", "双拥街",
                new SearchWeight(0, 0, 0, 1, 0, 0), 8);
        assertNotNull("随机路线不应为空", r);
        assertTrue(!r.path.isEmpty());
        assertTrue(r.path.get(0).contains("福田口岸"));
        assertTrue(r.path.get(r.path.size() - 1).contains("双拥街"));
        assertTrue(r.transfers >= 0);
    }

    @Test
    public void meitangToZhongdaIsRoutable() throws Exception {
        loadShenzhen();
        PathResult r = route("梅塘", "中大");
        assertNotNull("梅塘 → 中大 应该有路径", r);
        assertTrue(r.path.size() >= 2);
    }

    @Test
    public void meitangToPingdiHasWalkSegment() throws Exception {
        loadShenzhen();
        MetroGraph graph = new MetroGraph();
        graph.buildGraphs(cache.getMetroData(), cache.getKeyCity());
        PathResult r = graph.findTransferPath("梅塘", "坪地六联",
                new SearchWeight(0, 0, 0, 1, 0, 0));
        assertNotNull(r);
        assertTrue(r.path.size() > 2);
        java.util.List<com.rabbitc.subway.data.RouteSegment> segs =
                graph.getRouteSegments(r.path);
        boolean walk = false;
        for (com.rabbitc.subway.data.RouteSegment s : segs) {
            if (s.isWalk) {
                walk = true;
                assertTrue(s.walkMinutes > 0);
                assertNotNull(s.endStation);
            }
        }
        assertTrue("梅塘 → 坪地六联 应包含站外步行段", walk);
    }
}
