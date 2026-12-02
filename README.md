# Metro View

Metro View（包名 `com.rabbitc.subway`）是一个 Android 地铁线路浏览与路径规划应用，是桌面端编辑器 [Metro Editor](https://github.com/rabbitc999/MetroEditor) 的配套**纯消费端**：只读取编辑器产出的地图数据，不包含任何地图编辑功能。

除地铁本身，应用还内置一个**求职助手**：把招聘 JD 变成可评分、可对比、可产出招呼语与 PDF 简历的一条流水线，通勤成本直接复用本应用的地铁数据计算（见[求职助手](#求职助手)）。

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
- TCP / UDP 设备同步：抽屉「多端同步」里一台开「开始接收」、另一台填地址连过去，一次连接双向互换（打卡、行程、投递记录、求职配置、简历主稿）。只走局域网、不经服务器；记录按 id/时间戳去重取新，配置逐字段补缺，简历主稿本机改过就保留本机，API Key 不同步
- 关于页「作者的故事」：约五千字的作者自述，正文是随包资产 `assets/about/story.md`（正文随包，阅读不需要网络；退出再进回到上次位置）。排版由 `about/AboutStory.kt` 解析成块、`AboutStoryActivity` 按块渲染；改文章只要改那份 md，卡片上的字数/节数会自己重算

### 求职助手

入口：抽屉「求职助手」、设置页「求职设置」。整条链路是「导入 JD → 解析评分 → 记录对比 → 出招呼语/简历 → 导出 PDF」，图片与配置全部落在 `filesDir/jd/`，不联网保存任何数据。

- **JD 导入**：直接粘贴文本，或从相册选截图走本地 OCR。OCR 模型（ML Kit 中文，约 20 MB）**只打进 `full` 变体**；`lite` 变体通过反射探测，拿不到就降级为「粘贴文本」
- **字段解析**：岗位/公司/薪资/经验/学历/城市/商圈/福利/技能关键词、公司规模与融资阶段，全部落成结构化记录（`records.jsonl`，一行一条，可人工编辑）
- **识别结果可回改**：详情页有「识别原文」卡，原文直接看得到；OCR 认错字就点「编辑原文并重算」，改完按新文本重抽字段、重算通勤与总分。抽不出来的项（如「位置未识别」）可「直接改字段」逐项手填，保存即重算。AI 侧用的正文也取自这份原文，改完再生成招呼语/简历就是新版本
- **90 分制评分**：通勤 + 待遇 + 薪资 + 附加四大项，另有 100 分制「字段匹配」口径；档位（直接投/重点投/可投/观望/回绝）阈值可改
- **评分比例自定义**：四项满分（默认 20 / 40 / 20 / 10）在设置页直接改，待遇内部四项按原比例缩放，附加分由满分反推单项分值；改完即时显示合计与占比
- **通勤联动**：三种模式任选——**坐地铁**（用「城市 + 区 + 商圈」定位到最近地铁站，再用本应用的地图数据算站到站里程、时间与票价）、**纯步行**（直线距离 × 每公里分钟）、**手填分钟**（直接填门到门单程时间）。手填模式完全不查地铁数据，所以所在城市没有地铁、住处没配站、公司定位不到时照样能出通勤分；额度用尽或定位不准时还可「手填公司站」纠偏
- **经验折损曲线**：按「要求年限 − 我的年限」的差值折损，与通勤同思路用 tanh 收口。要求 `3-5年` 取中位 **4**、`1年以下` 取 **1**、`10年以上` 取 **10**；差值 ≤ 0 不折。曲线参数（最多折 / 差值吃满 / 陡度 / 未知要求）在设置页可调，并实时预览「差 1/3/5 年」各折多少
- **AI 招呼语与定制简历**：DeepSeek 兼容接口，Key 只存本机 `ai.json`；没有 Key 时降级为模板招呼语。产出可全屏人工微调（保留系统状态栏）
- **简历可配置**：工作/教育/项目三组条目可增删改并一键生成主稿；头部支持**一行 2~3 个字段**（`phone: … | email: … | major: …`），避免个人信息占掉半页
- **规则与模板可配**：设置页「模板与规则」把 JD 解析词表/正则、招呼语正文与短版、两个 AI 提示词都搬到界面里改，规则是表单（一行一个词 + 逐条正则校验），配置可导出成 JSON 备份包（见[能配什么](#能配什么三块可定制版式仍写死)）
- **插图与 PDF**：招呼语/简历页可「插图」，图片落到 `filesDir/jd/images/`，正文只写文件名。导出 A4 PDF（`android.graphics.pdf` 离线排版，无 LaTeX 依赖）：**证件照走右侧一栏，高度等于头部文字总高**——上沿齐姓名、下沿齐最后一条基础信息；正文图片默认按 1 寸（25×35 mm）靠右，也可写 `![图](x.png:40%)` 指定占正文宽度比例

#### 能配什么：三块可定制，版式仍写死

入口是「求职设置 → 模板与规则」，顶部胶囊切五页：**解析规则 / 招呼语正文 / 招呼语短版 / 招呼语提示词 / 简历提示词**。前四页是整段文本（支持 `{{name}}` 这类占位符），规则那页是**表单**——JSON 对非技术用户不友好，引号逗号错一个就整份作废，所以词表做成了「一行一个词」的多行输入，正则则是每条一个框、右下角可单条「默认」还原。

| 对象 | 能否定制 | 实际情况 |
|:---|:---|:---|
| JD 字段解析 | ✅ 可以 | 10 张词表（噪音词 / 短噪音词 / 分区标题 / 职责与要求标题 / 正文起点 / 公司后缀 / 公司标签 / 福利词）逐行增删；8 条正则（薪资、城市行、经验、学历、招聘者、规模等）可改，保存时逐条编译校验，写坏只拦下那一条并定位到它，不会退回默认值让你以为改成功了 |
| 招呼语正文 | ✅ 可以 | 全文可改，占位符：`name / year / major / degree / company / company_of / position / location / fact1 / fact2 / closing / direction / salary / experience / education / skills / short`；`{{short}}` 会被「短版」替换。某一行只有一个空占位符时整行自动消失，不会留空行 |
| AI 提示词 | ✅ 可以 | 招呼语 system 与简历定制 system 都可改，同样支持占位符；不写占位符就原样发送 |
| PDF 版式 | ❌ 不能 | 字号（20/13/11/9.5pt）、行距、页边距 42pt、照片位置与尺寸都是 `ResumePdfExporter` 里的常量。这一块没做，因为「版式」一改就容易破版，收益也最低 |
| 简历条目与内容 | ✅ 可以 | 工作/教育/项目可增删改，头部字段随意写（一行 2~3 个），图片可插，md 全文可人工微调 |
| 评分口径 | ✅ 可以 | 四项满分比例、档位阈值、通勤/薪资曲线锚点、经验折损参数 |

**还存在一个硬边界**：JD 侧能改的是「怎么从一段文本里抽字段」，改不了「抽哪些字段」。字段集（标题、公司、薪资、经验、学历、地点、职责、要求…）与 `ScoringConfig` 的评分项一一对应，加减字段要同时改 `JdInfo`、`JobScorer`、详情页与简历渲染，属于改代码而不是改配置。

配置落两个文件：`filesDir/jd/jd_rules.json` 与 `templates.json`（都在 `ProfileStore` 里读写，坏 JSON 静默退回 `JdRules.DEFAULT`）。页面右下角「导出JSON」会把规则、模板、评分口径、个人信息（含简历结构）和简历主稿 md 打成一个备份包 `filesDir/jd/exports/jd-config-<时间>.json` 并弹分享——换机、改坏配置、或者想把「自己的口径」发给别人时用。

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
| 语言 | Java 11（地图/路线主链路）+ Kotlin 2.1.20（求职助手模块） |
| 最低 SDK | 31（Android 12） |
| 编译 / 目标 SDK | 35（Android 15） |
| 构建工具 | Gradle + AGP 8.8.0 |
| JSON 解析 | Gson 2.11.0（地图数据）／kotlinx.serialization 1.7.3（求职助手） |
| UI | Material 1.10.0 + AndroidX |
| 地图渲染 | WebView + D3.js（全图）／Canvas（单线示意图） |
| 网络 | OkHttp 4.12.0（DeepSeek 兼容接口） |
| 协程 | kotlinx-coroutines 1.8.1 |
| OCR | ML Kit 中文文字识别 16.0.1（**仅 `full` 变体**） |
| PDF | `android.graphics.pdf` 离线 A4 排版（无 LaTeX / 第三方 PDF 库） |
| 依赖管理 | Gradle Version Catalog（`gradle/libs.versions.toml`） |

### 目录结构

```text
app/src/main/java/com/rabbitc/subway/
├── activity/     38 个 Activity（22 Java + 16 Kotlin，清单注册，含 BaseActivity 模板基类）
├── adapter/       5 个 ListView 适配器
├── algroithm/     图构建、路径搜索、票价/时间计算（包名历史拼写，保持不动）
├── data/          全局缓存、加载器、解析器（20 个）
│   ├── json/      Gson POJO（30 个，与 JSON 字段一一对应）
│   └── parse/     解析后的运行时结构（10 个）
├── jd/            求职助手（Kotlin）
│   ├── JdPipeline  JD 流水线：解析 → 评分 → 落库 → AI
│   ├── JdStore     记录存储（records.jsonl）与单例入口
│   ├── parse/      字段解析、规则与模板、评分、评分口径、简历排版（12 个）
│   ├── ai/         招呼语 / 简历定制（3 个，OkHttp 调 DeepSeek 兼容接口）
│   ├── commute/    站到站通勤内核与「城市·区·商圈 → 最近站」解析（2 个）
│   ├── pdf/        md → A4 PDF 离线排版
│   ├── ocr/        图片 OCR（`full` 源集提供实现，`main` 侧反射探测）
│   └── JdImages    简历图片素材目录；ResumeRender 由档案渲染主稿
├── listener/      站点交互回调（2 个）
├── network/       TCP/UDP 设备同步（6 个）
├── utils/         工具类（25 个）
├── view/          自定义 View（WebView 地图、Canvas 示意图、GrabScrollView）
└── widget/        自定义控件（FlowLayout / StartEndBar / DragTipView / LegendListView）
app/src/main/assets/   map.html / map.css / map.js / d3.min.js / map/*.json / resume_main.md
app/src/tiles/netmap/  离线底图瓦片（30 MB，仅 full / lite 打包，tiny 不含）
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

### 求职数据流

```text
粘贴文本 / 相册截图（OCR）
   → JdParser.parse()        正则 + 关键词表 → JdFields（岗位/薪资/经验/福利/商圈…）
   → JdCommuteResolver       城市·区·商圈 → 最近地铁站
   → CommuteEngine           站到站里程 / 时间 / 票价（复用本应用地图数据）
   → JobScorer.score()       通勤 + 待遇 + 薪资 + 附加；经验按差值曲线折损（ExperienceRules）
   → JdRecordStore           追加到 filesDir/jd/records.jsonl
   → GreetingGenerator / ResumeTailor   DeepSeek 兼容接口（无 Key 降级模板）
   → JdTextActivity          全屏微调 → ResumePdfExporter 导出 A4 PDF
```

配置文件全部在 `filesDir/jd/`：`ai.json`（Key/端点/模型）、`scoring.json`（评分口径）、`profile.json`（个人信息与素材）、`resume_main.md`（简历主稿）、`jd_rules.json`（JD 解析规则）、`templates.json`（招呼语模板与 AI 提示词）、`records.jsonl`（JD 记录）、`images/`（简历图片）、`exports/`（导出的 PDF 与配置备份）。

## 关键类

- **`MetroGraph`**：换乘图与线路邻接表构建、Dijkstra 变体最短路径、DFS 最长/随机路径；支持支线、环线、快车、未来线路过滤。
- **`TrainTimeCalculator`**：基于 Davis 阻力公式的物理模型，区分 A/B/C/D/L 车型参数，自适应辛普森积分求加速段时间。
- **`TimeCalculator`**：行驶 + 换乘 + 停站 + 进站 + 候车时间汇总，拥挤度因子修正行驶时间。
- **`FareCalculator`**：分段计价、线性延伸、特殊线路（统一票价 / 区间加价）、换乘优惠、票价封顶。
- **`DataCache`**：全局缓存与索引，含线路分段、里程、方向键映射等派生数据。
- **`MainActivity`**：主界面，起终点模糊搜索（Levenshtein）、策略选择、附近站点、收藏与历史入口。
- **`JdPipeline`**：求职助手总入口。进程被回收后缓存为空时自行补 `DataLoader.loadMapByName`，所以从 JD 页直接算通勤不会拿不到地铁数据。
- **`JobScorer`** / **`ExperienceRules`**：90 分制评分与经验折损。给了「我的经验年限」就走差值曲线（要求 3-5 年取 4、1 年以下取 1、10 年以上取 10），拿不到则退回旧的 BOSS 标签查表，兼容历史 `scoring.json`。
- **`ScoringConfig`**：全部评分口径的唯一来源（通勤/薪资 tanh 参数、四项满分、档位阈值、经验曲线），JSON 持久化；`withScale()` 负责「只改比例不改内部关系」。
- **`ResumeLayout`**：md2resume 风格 md → 排版块（姓名 / 单字段与多字段头部 / 分区 / 条目 / 条目要点 / 图片），纯 Kotlin 可在 JVM 单测。
- **`ResumePdfExporter`**：排版块 → A4 PDF。头部图片走右侧一栏、高度取头部总高；其余图片默认 1 寸靠右；页满自动换页。
- **`CommuteEngine`** / **`JdCommuteResolver`**：站到站里程/时间/票价内核，以及「城市·区·商圈 → 最近站」的定位解析（含同站、额度用尽、定位失败等降级路径）。

## 构建

```bash
./gradlew assembleFullDebug      # 全量：五城数据 + 离线底图 + ML Kit OCR（约 81 MB）
./gradlew assembleLiteDebug      # 精简：去 OCR，保留底图（约 38 MB）
./gradlew assembleTinyDebug      # 极简：再去底图瓦片，只留线路数据（约 13 MB）
./gradlew assembleRelease
./gradlew testFullDebugUnitTest  # 单测按 flavor 跑，lite 用 testLiteDebugUnitTest
```

三个包只差资源，代码完全一样：

| flavor | 离线底图 | JD 截图 OCR | 体积 |
|---|---|---|---|
| `full` | 有 | 有 | ~81 MB |
| `lite` | 有 | 无 | ~38 MB |
| `tiny` | 无 | 无 | ~13 MB |

底图瓦片（30 MB、2495 个文件）放在 `app/src/tiles/netmap`，只有 `full` / `lite` 把它当资源目录；
`tiny` 不带瓦片，但地图 JSON 里仍写着 `basemap` 字段——运行期由 `map.js` 发现「一张都加载不出来」后
自动关底图、藏掉开关、把取景从 cover 改回 contain，静默降级，不弹提示。

单测默认跳过真实 AI 调用的用例；要在本地跑通它们，把 Key 放进环境变量即可（构建脚本会透传给测试 JVM）：

```bash
DEEPSEEK_API_KEY=sk-xxx ./gradlew testFullDebugUnitTest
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

## 更新通道

这个应用不上架商店，装完就定格：作者补了线路、修了 bug，拿到 APK 的人不会知道。所以内置了一个只读的更新检查（`update/UpdateChecker.kt`）——向 GitHub 的 `releases/latest` 取一次版本号，与本机 `versionName` 比大小。

- 只发一个 GET，读 `tag_name` 与 `.apk` 资产地址；不上传任何内容，作者也没有服务器
- 启动时静默检查，**一天最多一次**；只有「有新版本」且该版本没提示过才弹窗，同一版本不会反复打扰
- 关于页的「更新」一行是手动入口，也会显示当前状态（已是最新 / 还没有发布版 / 检查失败可重试）
- 设置页「更新检查」可整体关闭，关掉后不发起任何网络请求

发布新版本时，在 GitHub 建 release、打 `v1.2.0` 这样的 tag，并把两个 APK 作为资产上传即可——`full` 版挑文件名带 `full` 的包，`lite` 版挑 `lite` 的；没有对应资产就退回发行版页面。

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

求职助手的数据都在 `filesDir/jd/`，排查时常看这几处：

```bash
adb shell run-as com.rabbitc.subway cat files/jd/scoring.json    # 当前评分口径
adb shell run-as com.rabbitc.subway cat files/jd/jd_rules.json   # JD 解析规则（词表 + 正则）
adb shell run-as com.rabbitc.subway cat files/jd/templates.json  # 招呼语模板与 AI 提示词
adb shell run-as com.rabbitc.subway cat files/jd/records.jsonl   # JD 记录（一行一条）
adb shell run-as com.rabbitc.subway ls -l files/jd/images        # 简历图片素材
adb shell run-as com.rabbitc.subway ls -l files/jd/exports       # 导出的 PDF 与配置备份
```

项目同时提供 [Android 闭环调试 MCP](tools/android_debug_mcp/README.md)，可脚本化执行 Gradle 构建、APK 安装启动、截图与 UI hierarchy 导出、控件点击与文本输入、logcat 采集：

```bash
python -m pip install -r tools/android_debug_mcp/requirements.txt
python tools/android_debug_mcp/server.py
```

## 编码约定

- 界面全部用 XML 布局，逻辑用 Java（地图/路线主链路）或 Kotlin（求职助手模块）；颜色统一引用 `colors.xml` 的 QQ 色板，禁止硬编码色值。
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

**新增评分维度**：`ScoringConfig` 加字段（给默认值，坏 JSON 要能兜底）→ `JobScorer.score()` 里累加、并同步 `totalMax()` 与 `weights()` → `JobScorerTest` 补断言 → `activity_jd_settings.xml` 加输入框，`JdSettingsActivity` 的 `fillScoring()` / `save()` 两处一起改（漏一处就会出现「改了不生效」或「保存即失真」）。

**改简历版式**：只动 `ResumeLayout`（md → 块）或 `ResumePdfExporter`（块 → PDF），两者之间是纯数据结构，前者可在 JVM 单测里断言，后者靠模拟器导出 PDF 后用 `pymupdf` 量 bbox 验证（例如证件照应满足「上沿 = 姓名行顶、下沿 = 末条基础信息底、右缘 = 正文右边界」）。

## 相关资源

- [Metro Editor](https://github.com/rabbitc999/MetroEditor) — 桌面端编辑器，本应用的数据源
- [D3.js](https://d3js.org/) — 地图渲染库
- [Gson](https://github.com/google/gson) — JSON 解析库

## 许可证

本项目使用 Apache License 2.0，详见 [LICENSE](LICENSE)。
