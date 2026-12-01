# Metro View

Metro View（包名 `com.rabbitc.subway`）是一个 Android 地铁线路浏览与路径规划应用，是桌面端编辑器 [Metro Editor](https://github.com/rabbitc999/MetroEditor) 的配套**纯消费端**：只读取编辑器产出的地图数据，不包含任何地图编辑功能。

## 截图

<table>
<tr>
<td align="center"><img src="image/query.png" width="230"><br><sub>路线查询</sub></td>
<td align="center"><img src="image/route_detail.png" width="230"><br><sub>路线详情</sub></td>
<td align="center"><img src="image/map.png" width="230"><br><sub>线路地图</sub></td>
</tr>
</table>

## 功能

- 多城市地铁地图浏览（WebView + D3.js 渲染，支持缩放、平移、线路高亮）
- 起终点查询与多种策略：最短距离、最短时间、最少换乘、最不拥挤、随机路线、自定义权重
- 路线详情：分段乘坐、换乘步行、票价、耗时、发车间隔、拥挤度
- 线路详情：方向切换、站点列表、运营时间、行车间隔、技术参数、线路概览图
- 城市详情：里程统计、计价规则、特殊线路票价、运营公司、线路列表
- 收藏路线、历史行程、通勤距离计算
- 地图编辑与实测：选目标即开始计时，「下一段」会先自动保存本段（记过了就跳过）再切段、清零重开表
- 站点打卡、照片记录、任务链、Markdown 导出
- 虚拟换乘（如深圳老街 ↔ 东门这类出站步行换乘），只统计本线路实际经过的站点
- 未来线路模式（双时间轴）：现在模式不出现任何规划方向、也不在地图上预览未来线路；未来模式才放开规划方向，并按线路本色绘制
- 全界面锁定竖屏，横屏时不会旋转
- TCP / UDP 设备同步

## 内置地图

`app/src/main/assets/map/` 只保留四座城市，四份数据**结构、字段与规则写法完全一致**：

| 文件 | 城市 | 线路 | 方向 | 运营公司 |
|:---|:---|---:|---:|---:|
| `北京地铁.json` | 北京 | 27 | 66 | 4 |
| `上海地铁.json` | 上海 | 21 | 48 | 7 |
| `广州地铁.json` | 广州 | 24 | 66 | 2 |
| `深圳地铁.json` | 深圳 | 16 | 32 | 2 |

数据为 UTF-8 JSON；`.bmetro`（GZIP 压缩的同一份 JSON）同样支持，导入时自动解压。

四城统一由 `tools/unify_maps.py` 生成，脚本幂等（重复执行结果完全一致）：

```bash
python tools/unify_maps.py           # 统一结构并补齐数据后写回
python tools/unify_maps.py --check    # 只统计不写盘
```

### 根级字段

| 字段 | 说明 |
|:---|:---|
| `key_city` / `author` / `version` / `create_date` / `update_date` / `other_cities` | 元信息；`other_cities` 为跨市覆盖（河北、苏州、佛山等） |
| `operation_params` | 站内换乘、出站换乘、停站、进站、平均上下客时间（秒） |
| `price` | 票价体系：`segments` 分段、`linearExtension` 线性延伸、`specialLines` 特殊线路、`fare_cap` 封顶、`transferDiscount` 换乘优惠 |
| `transfer_types` | 换乘类型表（同台 / 站厅 / 楼梯 / 通道 / 出站），声明本城 `transfers` 用到的全部 type |
| `operator_companies` | 运营公司：官网、热线、负责线路 |
| `stations` | 站点表：`name / lon / lat / city / otherNames / lines` |
| `lines` | 线路表（键为线路 ID），每条含 `direction[]` 方向与站点序列 |
| `transfers` | 换乘关系：`station / from / to / type / time` |
| `open_times` | 首末班时间；`line_id` 为 `null` 的记录是全局兜底，始终排在最后 |
| `headway_rules` | 行车间隔：`{id: 线路ID, periods[]}`，`seconds` 为发车间隔秒数 |
| `crowd_rules` | 拥挤度：`{id: 方向ID, periods[]}`，`factor` 为时间修正系数 |
| `dwell_rules` | 停站时间规则（按线路或按站点） |
| `special_line_rules` | 保留字段；实际数据统一写在 `price.specialLines` |
| `virtual_transfers` | 虚拟换乘：`station_a / station_b / time_minutes / security_check` |
| `speed_limits` / `station_modes` / `depots` / `labels` / `zones` / `run_time_calibration` | 限速、站点模式、车辆段、标签、区域与运行时间校准（深圳有实测校准数据） |

### 约定与口径

- **星期写法**：统一 3 字母小写 `mon…sun`；解析层对 `Monday` 这类全名同样兼容（取前 3 字母比较）。
- **方向 ID**：每个方向都有唯一 `id`（如 `B1_0`、`SZ1_1`）。`crowd_rules[].id` 用方向 ID，解析层再映射为方向键 `线路|起点|终点`。
- **双时间轴**：`is_future` 表示「未来才开通」，`is_future_removed` 表示「现在有、未来撤销」，两者互斥；未来模式下后者不建图、不计里程。
- **双时间轴的界面口径**：现在模式下线路详情只列当前运营的方向（规划方向连胶囊都不出现），线路概览图也只画现网线段并用线路本色；未来模式才出现「开往 X」方向，并把未来线段按本色绘制（不再用灰色叠加区分）。整条线都还没开通的规划线路（如北京 22 号线、广州 24 号线）在现在模式下列表为空时兜底展示规划方向，避免详情页空白。
- **线路标签按时间轴重算**：「分段运营」「有交路」描述的是当前这张线网的形态，统一由 `utils/LineTagUtils` 依据**可见方向**（现在模式去 `is_future`、未来模式去 `is_future_removed`，快车方向不参与）重新计算，不直接读数据层缓存的 `lineSegmentedMap`。例：广州 12 号线现在分段运营、未来贯通后不再有「分段运营」；广州 3 号线现在有支线交路、未来支线撤销后不再有「有交路」，小交路数量同时归零。
- **里程口径**：只有声明 `via_directions`（借道共轨）才跨线合并同一区间；未声明时等价于「同一线路内同一站对取最大值后逐线相加」。
- **拥挤度覆盖**：缺失方向按「同线对向继承」补齐；整条线没有规则的机场线、磁浮线、浦江线这类低客流专线保持无规则，运行时按 1.0 平峰处理。
- **特殊票价**：同一语义原本分散在根级 `special_line_rules` 与 `price.specialLines` 两处，而解析层只读后者。现在数据统一写 `price.specialLines`，解析层对根级数组保留回退兼容。
- **运营时间**：首末班取各线两端首班最早 / 末班最晚，来源为各市 2026 年公示时刻表；线路专属记录优先于全局兜底记录。

## 架构

### 技术栈

| 项目 | 版本 / 技术 |
|:---|:---|
| 语言 | Java 11（业务代码无 Kotlin） |
| 最低 SDK | 31（Android 12） |
| 编译 / 目标 SDK | 35（Android 15） |
| 构建工具 | Gradle + AGP 8.8.0 |
| JSON 解析 | Gson 2.11.0 |
| UI | Material 1.10.0 + AndroidX |
| 地图渲染 | WebView + D3.js（全图）／Canvas（单线示意图） |
| 依赖管理 | Gradle Version Catalog（`gradle/libs.versions.toml`） |

### 目录结构

```text
app/src/main/java/com/rabbitc/subway/
├── activity/     27 个 Activity（清单注册，含 BaseActivity 模板基类）
├── adapter/       5 个 ListView 适配器
├── algroithm/     图构建、路径搜索、票价/时间计算（包名历史拼写，保持不动）
├── data/          全局缓存、加载器、解析器（19 个）
│   ├── json/      Gson POJO（29 个，与 JSON 字段一一对应）
│   └── parse/     解析后的运行时结构（10 个）
├── listener/      站点交互回调（2 个）
├── network/       TCP/UDP 设备同步（3 个）
├── utils/         工具类（22 个）
├── view/          自定义 View（WebView 地图、Canvas 示意图）
└── widget/        自定义控件（FlowLayout / StartEndBar / DragTipView / LegendListView）
app/src/main/assets/   map.html / map.css / map.js / d3.min.js / map/*.json
tools/                 unify_maps.py、calibrate_city.py、运行时间校准与地图构建脚本
doc/                   项目知识库（架构 / 数据口径 / 算法 / 界面 / 工具链 / 接手清单）
```

> 想深入了解内部实现（数据流、双时间轴口径、时间与票价算法、幂等校准机制），看 [`doc/00-索引.md`](doc/00-索引.md)。

### 设计模式

| 模式 | 位置 | 说明 |
|:---|:---|:---|
| 模板方法 | `BaseActivity` | `onCreate` 校验 `DataCache` 有效性后调用子类 `onDataReady()` |
| 单例 | `DataCache` | 全局唯一数据访问点，30+ 个缓存 Map，读写 `synchronized` |
| 委托 | `SubwayMapView` | WebView ↔ Java 通过 `@JavascriptInterface` 双向通信 |
| 策略 | `MetroGraph` / `SearchWeight` | 不同权重组合实现多种路径策略 |
| 生产者-消费者 | `MainActivity` | `ExecutorService` 单线程池跑搜索，`AtomicLong` queryId 丢弃过期结果 |

### 数据流

```text
JSON / .bmetro
   → DataLoader.load()      解压（.bmetro 为 GZIP）
   → DataParser.parse()     Gson → MetroData，遍历 lines/stations 填充缓存
   → DataCache（单例）       站点坐标、方向站点、换乘关系、票价、间隔、拥挤度、运营时间…
   → Activity / MetroGraph / SubwayMapView
```

### 路径规划

```text
起终点 + 策略
   → MainActivity（单线程池 + queryId 取消过期搜索）
   → MetroGraph.findTransferPath()   Dijkstra/A* 变体：同线相邻站权值≈0，换乘边按 SearchWeight 计算
   → PathResult（pathNodes / transferCount / totalCost）
   → TimeCalculator / FareCalculator 计算耗时与票价
   → 结果卡片 / 地图绘制路径
```

## 关键类

- **`MetroGraph`**：换乘图与线路邻接表构建、Dijkstra 变体最短路径、DFS 最长/随机路径；支持支线、环线、快车、未来线路过滤。
- **`TrainTimeCalculator`**：基于 Davis 阻力公式的物理模型，区分 A/B/C/D/L 车型参数，自适应辛普森积分求加速段时间。
- **`TimeCalculator`**：行驶 + 换乘 + 停站 + 进站 + 候车时间汇总，拥挤度因子修正行驶时间。
- **`FareCalculator`**：分段计价、线性延伸、特殊线路（统一票价 / 区间加价）、换乘优惠、票价封顶。
- **`DataCache`**：全局缓存与索引，含线路分段、里程、方向键映射等派生数据。
- **`MainActivity`**：主界面，起终点模糊搜索（Levenshtein）、策略选择、附近站点、收藏与历史入口。

## 构建

```bash
./gradlew assembleFullDebug      # 全量变体
./gradlew assembleLiteDebug      # 精简变体
./gradlew assembleRelease
./gradlew testDebugUnitTest
```

前置条件：Android Studio Hedgehog 以上、JDK 11+、Android SDK 35。

> 若本机 `JAVA_HOME` 指向失效的 JDK，需显式覆盖：
> `JAVA_HOME="C:/Program Files/Android/Android Studio/jbr" ./gradlew.bat assembleLiteDebug -x lint`

## 安装到 ADB 设备

```bash
adb devices
adb install -r -g app/build/outputs/apk/full/debug/app-full-debug.apk
adb shell monkey -p com.rabbitc.subway 1
```

## 调试

```bash
# 查看当前地图（修改后需重启应用）
adb shell run-as com.rabbitc.subway cat shared_prefs/subway_weights.xml

# 应用内地图副本优先于 assets，改数据后要同步推送
adb push 北京地铁.json /data/local/tmp/
adb shell run-as com.rabbitc.subway cp /data/local/tmp/北京地铁.json files/maps/北京地铁.json

# 模拟器时区为 GMT，验证拥挤度/发车间隔要用对应时段
adb shell date 11301820        # 11-30 18:20，落在晚高峰窗口内
```

项目同时提供 [Android 闭环调试 MCP](tools/android_debug_mcp/README.md)，可脚本化执行 Gradle 构建、APK 安装启动、截图与 UI hierarchy 导出、控件点击与文本输入、logcat 采集：

```bash
python -m pip install -r tools/android_debug_mcp/requirements.txt
python tools/android_debug_mcp/server.py
```

## 编码约定

- 界面全部用 XML 布局，Java 只做逻辑绑定；颜色统一引用 `colors.xml` 的 QQ 色板，禁止硬编码色值。
- 全应用锁竖屏：`AndroidManifest.xml` 里每个 `<activity>` 都写了 `android:screenOrientation="portrait"`（`<application>` 不支持该属性）。**新增 Activity 必须同样加上**，否则会出现横屏版面。
- 头像统一用 `ShapeableImageView` + `ShapeAppearanceOverlay.Circle`（`cornerSize=50%`）显示正圆，不要用 `ImageView` 或 `clipToOutline` 的老写法。
- 主操作 `qq_blue + 白字`，次级操作 `qq_blue_soft + qq_blue_dark 字`，危险操作 `qq_danger`。
- `public` 类与 `public`/`protected` 方法必须有中文 Javadoc（含 `@param` / `@return`）；复杂算法在注释里简述思路。
- 命名：类 PascalCase、方法与变量 camelCase、常量 UPPER_SNAKE_CASE；布局用 `activity_` / `item_` 前缀。
- 线程安全：`DataCache` 写操作加锁，搜索走单线程池，UI 更新回主线程（`Handler.post`）。
- 不要把 `content://` URI 持久化到 SharedPreferences（授权会失效），文件必须先复制进应用内部存储。

## 扩展指南

**新增数据字段**：在 `data/json/` 补 POJO 字段（含 `@SerializedName`）→ `DataParser.parse()` 解析并写入 `DataCache` → 加 getter → UI/算法层消费。

**新增路径策略**：`MetroGraph` 实现搜索方法 → `MainActivity` 策略列表加入口 → `strings.xml` 补名称。

**新增城市数据**：用 Metro Editor 编辑导出后放入 `assets/map/`，再执行 `tools/unify_maps.py` 对齐四城字段结构，最后在应用内「选择地图」中切换。

## 相关资源

- [Metro Editor](https://github.com/rabbitc999/MetroEditor) — 桌面端编辑器，本应用的数据源
- [D3.js](https://d3js.org/) — 地图渲染库
- [Gson](https://github.com/google/gson) — JSON 解析库

## 许可证

本项目使用 Apache License 2.0，详见 [LICENSE](LICENSE)。
