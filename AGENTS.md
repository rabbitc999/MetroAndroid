# AGENTS.md

> 给接手这个仓库的 AI / 协作者。
>
> - **想「改对东西」→ 读本文件**；想「搞懂系统怎么运转」→ 读 `doc/`（`doc/00-索引.md` 是入口，共 10 篇：6 篇知识库 + 3 篇方案）。
> - 本文只写**判断依据和踩过的坑**，不重复 `doc/` 里的架构叙述。变更细节看 git 历史，本文末尾只留压缩表。
> - **已发布版本 1.3.1**（`versionCode 257`，GitHub tag `v1.3.1`）。发下一版就是 **1.3.2 / versionCode 258**。
> - **本仓库不止地铁**：还有一整套「求职助手」（`jd/` 包，Kotlin），改简历/JD/评分前先看 §11。

---

## 0. 接手第一天（照做）

```bash
export JAVA_HOME="/c/Program Files/Java/jdk-22"      # 本机可用；官方文档写的 jbr 路径也可用
./gradlew assembleFullDebug --console=plain          # 约 40 秒
adb install -r app/build/outputs/apk/full/debug/app-full-debug.apk
```

1. 装机后点开主界面，右上角右滑出抽屉 → 「设置」→ 打开**未来模式**，回地图看一遍。这个 App 有一条贯穿全代码的双时间轴，不打开未来模式等于只看了一半。
2. 改数据前先跑一次 `python tools/route_planner.py 深圳 福田口岸 双拥街`，确认你手上有基线（应输出 23 站 / **28.7 km** / 58.9 分；1.3.0 之前是 27.8 km，1.3.0 起 `next` 有变）。
3. 改完数据**必须**重新构建：`assets/` 里的 JSON 是打进 APK 的，改文件不重建看不出变化（`doc/05` 第一条）。
4. **看界面用截图，别靠猜**：`adb shell screencap -p //sdcard/shot.png` + `adb pull` 取图；`adb exec-out screencap -p` 在这台模拟器上会返回**上一帧**（看起来像没生效，其实已经生效了）。点按坐标按 1080×2400 算，截图缩到 486 宽看就 ×2.222。
5. 改完 UI 一定要在**真机或模拟器上跑一遍再看截图**：本次两处排版 bug（标签被压成竖排单字、值列被顶出卡片）都是代码里看不出、只有截图才暴露的。

---

## 0.5 当前状态与待办（交接时先看这段）

**已发布**：v1.3.1（`versionCode 257`，GitHub tag `v1.3.1`），**只发 full 一包**。

**当前状态（2026-12-05）**：v1.3.1 已提交并打 tag（`b60b84c` 为 1.3.0，后续文档 `486ebc4`，本版提交见 git log）。v1.3.0 批次两大块：

| 块 | 内容 |
|:--|:--|
| 新增 7 城线网 | 南京 / 徐州 / 成都 / 重庆 / 郑州 / 天津 / 苏州 的 `assets/map/*.json`（均带 OSM 线级 `geometry`），`DataLoader.CITY_DIR_KEYS` 同步；上海/北京/广州/深圳/合肥原有 5 城不变，共 **12 城**。新城市无 `history` 时间轴（App 会自动隐藏历史地图按钮）。 |
| **移除历史线网地图 + 离线瓦片底图** | 见下方「本次移除」表。 |

**本次移除（2026-12-05，用户要求）**：
- **历史线网地图功能整条下线**：删 `HistoryActivity` / `TimelineView` / `activity_history.xml` / `history.js`，删抽屉入口 `historyMapBtn`、地图页 `btnHistoryMap`、Manifest 登记；`map.js` 顶部留了一组恒 false 的兼容占位变量（`historyMode` 等）让残留分支走正常路径。**历史行程 `TripHistory`（用户坐车记录）保留**，别混。
- **所有 12 城 JSON 的 `history` 字段删除**（字节级删除，其余字节不变）；老城市的史料 CSV（`tools/history/`）仍在，但已无人消费。
- **离线瓦片底图功能删除**：`src/tiles/` 空目录删除、build.gradle 的瓦片 `assets.srcDir` 删除、`map.js` 的 basemap 渲染层/GCJ 校正/底图开关删除、`map.html`/`map.css` 的底图开关删除、`SubwayMapView` 的 `resolveMapBaseUrl` 删除。
- **`.bmetro` 包格式简化为 gzip 压缩的线网 JSON**：删 `MapBundle.java` 和 `MapBundleTest.java`，格式识别/读写内联到 `DataLoader`（`Kind`/`kindOf`/`readMapJsonFromBytes`）；导出写 gzip，导入读 gzip/纯 JSON；**不再有 zip/basemap**。
- 备份在 `.history_removal_backup_20261205/`（含删除前的全部文件），确认无误后可删。

**v1.3.1 批次（2026-12-05）**：
- **AY**：**OCR 图像识别删除，只保留文本粘贴**（§11.5）——删 ML Kit 依赖、`ocr` flavor、`JdOcrEngine` / 两端 `JdOcrProvider` / JD 截图入口；提示词去掉「截图/PDF 识别（OCR）」措辞并新增 `LEGACY_RESUME_SYSTEM_V2` 迁移快照。备份 `.ocr_removal_backup_20261205/`。
- **AZ**：**只保留 full 一个 flavor**（用户要求）——删 `lite` / `tiny` flavor 与 tiny sourceSets、删 `app/src/lite/` 资源目录，`tools/release.py` 改单包。保留 `edition` 维度与 `-full` 后缀，APK 路径不变。
- **BA**：**北上广深背景清理 + 河道回归**——四城 `background` 的 water/green/building 裁到站网 bbox 外扩 0.02° 以内（保留全部类别，只删范围外），从本地 Geofabrik GPKG 重新采集 `river` 线（river/canal/stream，RDP 0.00018，≤80 点）；`map.js` 河道 stroke 改为与水体同色 `#C2DDF0`。上海 JSON 保持**紧凑格式**（别用 `indent=1` 重写，否则 3 MB 会涨到 7 MB）。

**验证（各批都已跑）**：AX 批次单测 107 项 0 失败、四 flavor `assemble*Debug` 全过、APK 内 0 个瓦片条目 + 12 个城市 JSON、`unify_maps --check` 全绿；AY/AZ 批次单测 **108 项 0 失败**（2 项需 API Key 跳过）、full debug 与 release 构建通过、APK 约 25 MB 且 ML Kit 类 0 个、12 城 JSON 齐全、深圳基线 23 站 / 58.9 分不变（距离口径 28.7 km）。

**下一位要做的事**：`master` 干净，有活直接开工。当前 1.3.1 / versionCode 257，下一版 258 / 1.3.2。装机重点看 JD 导入页只剩文本粘贴、地图页正常渲染（历史/底图按钮都不该出现）、北上广深河道与水体同色且不越出线网范围。

**⚠️ 历史已重写（2026-12-05）**：为清除瓦片历史（4930 个对象 / 40 MB），用 `git-filter-repo --path app/src/tiles/ --invert-paths` 重写了全部 commit，并强推 master + 全部 17 个 tag。`.git` 从 138 MB 降到 58 MB。**任何协作者/其他 clone 都必须重新 clone**，旧 clone 无法再 push（历史分叉）。重写前完整备份在 `D:/Desktop/Workspace/MetroAndroid_PRE_1.3.0_BACKUP_20261205/`（8.9 GB，含旧历史）。

### 🟢 进行中：OSM 线级轨道图（§13）

**已完成**：北京（34 条线）、**上海（29 条线全部有 geometry，2026-12-04）**、
**深圳（27 条线有 geometry，2026-12-04）**、**广州（27 条线有 geometry，2026-12-04）**。
`map.js` / `LineMapView` 已接、`unify_maps` 有校验。合肥还没生成，
继续走原来的 Hermite 回退逻辑，流程见 `doc/10`。

> 把 App 的轨道几何从「`waypoints` 手绘近似 / 站坐标插值」换成「**OSM 实测路网**」，
> 数据结构是**线级轨道图** `lines[id].geometry = {tracks, spans, polyline?}`，
> 两条方向共用一份轨道，渲染时同线只画一个方向。

**当前状态**：北京 34 条线、上海 29 条线、深圳 27 条线、广州 27 条线有 `geometry`。
上海 33 条轨道 / 1498 个 span / 14700 个顶点（890 KB → 2.5 MB）；深圳 28 条轨道 /
1364 个 span / 12816 个顶点（966 KB → 2.3 MB）；广州 32 条轨道 / 1374 个 span /
14916 个顶点（609 KB → 2.1 MB）。`python tools/unify_maps.py --check` 全绿，
上海 6 处、深圳 1 处、广州 3 处「站坐标离轨道 >400 m」的**提示**（都是未建成的延伸段规划站，不阻断）。
`next` 仍按原直线距离口径，**没有**改沿线距离（Step 7 未做）。

---

## 1. 项目是什么

- 包名 `com.rabbitc.subway`，Android 地铁浏览与路径规划 App，是 Metro Editor 的**纯消费端**：只读地图数据，不做编辑。
- `minSdk 31 / target 35 / AGP 8.8.0 / Java 11 + 少量 Kotlin`，单模块 `:app`，**只保留一个 flavor：`full`**（约 25 MB，12 城线网数据）。**离线瓦片底图与 OCR 图像识别均已移除**（2026-12-05，见 §10.1 与 §11.5），`ocr` / `lite` / `tiny` 三个 flavor 都已删；保留 `edition` 维度与 `-full` 后缀只是为了让 APK 路径不变。
- 内置城市：北京 / 上海 / 广州 / 深圳 / 合肥 / 南京 / 徐州 / 成都 / 重庆 / 郑州 / 天津 / 苏州（`assets/map/*.json`）。README 里「四城/五城」是早期口径，别被带偏。
- 但 1.0.7 起**一个 JSON 里可能装多个城市**（都靠 `stations[].city` / `lines[].city` 区分，根级 `other_cities` 登记客场城市）：
  | 文件 | 装了什么 | key_city |
  |:--|:--|:--|
  | `深圳地铁.json` | 深圳地铁 + 东莞地铁 1/2 号线 + 6 条城际（穗深/机前/深大/深大大亚湾/深惠/深广中轴） | 深圳 |
  | `广州地铁.json` | 广州地铁 + 佛山/中山部分线 + 6 条城际（东环/穗深穗段/广清/广佛肇/佛莞/广佛西环）+ 26 号线 | 广州 |
  | `北京地铁.json` | 北京地铁 + 市郊铁路 S2/副中心线/怀密/通密 + 京雄 R1 | 北京 |
- ⚠️ **站名在一个文件里是全局唯一键**（建图节点、换乘边、Android 侧 `stations` 字典都按站名索引），跨城重名必须消歧，见 §4.11。
- **坐标系**：JSON 里全是 **WGS-84**；高德离线底图瓦片是 **GCJ-02**，`map.js` 的 `basemapGcjToWgs` 在渲染时按点换算。往 JSON 里写坐标前先想清楚来源是哪套坐标系。
- 数据结构：一城一个 JSON。`stations[]`（坐标 + 所属线路）+ `lines{}.direction[].station[]`（站序 + 区间距离）+ `transfers[]` / `virtual_transfers[]` + `history`（时间轴 ops）+ `basemap`（底图 bbox）。字段含义见 `doc/02`。

---

## 2. 硬规则（违反会返工）

1. 界面只用 XML 布局 + drawable；Java/Kotlin 只做 `findViewById` 与逻辑绑定，**禁止代码 new View、禁止硬编码 UI 色值**（`LegendBuilder` 里 `Color.parseColor(线路色)` 属数据自带颜色，例外）。
2. 颜色只引用 `colors.xml` 的 QQ 色板；语义：主操作 `qq_blue` 白字，次级 `qq_blue_soft` + `qq_blue_dark` 字，危险 `qq_danger`。
3. Material3 下给 `<Button>` 上色必须用 `app:backgroundTint`；styles.xml 里用无命名空间的 `<item name="backgroundTint">`。
4. **全应用锁竖屏**：`AndroidManifest.xml` 每个 `<activity>` 都有 `android:screenOrientation="portrait"`（`<application>` 不支持），新增 Activity 必须同样加上。
5. 头像用 `ShapeableImageView` + `style="@style/ShapeAppearanceOverlay.Circle"`（50% 圆角），不要用 `ImageView` 或 `clipToOutline`。
6. **不要把 `content://` URI 持久化**：相册/拍照结果必须在授权有效期内复制进 `getFilesDir()`，只存本地路径（`ProfileStore` 已按此实现）。
7. `com.rabbitc.subway.*` 子包内使用 `R` 必须显式 `import com.rabbitc.subway.R;`。
8. 菜单只由右滑打开（`DrawerLayout` + `Gravity.END`），标题栏不绑定菜单；主界面右缘用 `setSystemGestureExclusionRects` 声明 24dp×200dp 排除区（系统上限 200dp）。
9. 二级页面：include 浅蓝标题栏，不显示底栏；顶层三页 include `bottom_nav`，切换用 `CLEAR_TOP|SINGLE_TOP`（`BottomNavHelper`）。
10. 图标用 vector drawable，不用 emoji / 文字符号；compound drawable 记得配 `app:drawableTint`。

---

## 3. UI 规范

**配色**（只做浅色，不跟随系统深色）：主色 `#12B7F5` / 深蓝 `#0096D6` / 浅蓝容器 `#E1F4FF` / 标题栏 `#EAF5FC` / 页面底 `#F5F6F8` / 卡片 `#FFFFFF` / 主文字 `#1A1A1A` / 次文字 `#8A8A8A` / 分割线 `#ECECEC` / 危险 `#E24B4A`。

**间距**（`values/dimens.xml`）：页面边距 12dp、卡片 padding 12/14/10、卡片间距 10dp、标题栏 56dp、列表行 44dp、抽屉行 50dp、按钮 40/44dp、卡片圆角 12–16dp；无描边、无阴影。

**结构**：底部三栏（查询 / 地图 / 城市详情，66dp，仅顶层显示）；抽屉从右侧滑出，顶部资料卡（头像+名称+编辑）→ 功能列表（城市详情、站点信息、选择地图、站点打卡、通勤距离、收藏管理、站点探测器、覆盖与打卡预览、地图编辑与实测、历史行程）→ 底部（设置、关于）；标题栏为纯色浅蓝块、无渐变，二级页左返回箭头 + 居中标题。

**组件**：`QqCard / QqCardTitle / QqSectionTitle / QqChipButton(.Primary/.Secondary) / QqFieldLabel / QqFieldValue / QqTileRow / QqTile / QqSummaryTile(Label|Value) / QqMiniTag / QqRowTitle`；共享 drawable `bg_rounded_card / bg_search_bar / bg_summary_tile / bg_tag_pill / bg_tip_bubble / bg_card_gray`。

**两列表格 / 字段行（用户明确要求：样式统一、值一律右对齐）**：

- 「标签 | 值」的两列一律用**横向 `LinearLayout` 行**：标签 `wrap_content` 且**不给 weight**，值 `0dp + weight=1 + gravity=end`，值自带 `lineSpacingExtra` 与 `BREAK_STRATEGY_BALANCED`（避免右对齐长句被拆出「价」这种一两个字的末行）。
- **不要用 `TableLayout` 承载长文本**（详见 §7）。城市详情页的票价表已从 `TableLayout` 改成 `LinearLayout` 行。
- 同一屏里所有「标签 | 值」的行要**同一种版式**（标签左、值右、同一字号与内边距），不要一张表左对齐、另一张表内联标签。
- 标签本身绝不能被值挤成竖排单字：见 §7 的 field-line 坑。

---

## 4. 数据口径（最容易改错的地方）

### 4.1 双时间轴（贯穿全代码）
`is_future`（未来才开通）与 `is_future_removed`（现在有、未来撤销）互斥。现在模式只认非 `is_future`，未来模式只认非 `is_future_removed`；影响**建图、里程、方向胶囊、线路标签、地图图例、`map.js` 渲染——改一处必须六处对齐**。
现在模式不预览未来：线路详情不出现「开往 X」胶囊，概览图只画运营段、全部线路本色（`LineMapView` 已删灰色叠加）。整条线还没开通的规划线路（北京 22、广州 24、佛山 4/11）在列表为空时兜底展示规划方向，避免空白页。

### 4.2 未开通站的两种表达（选错就会「现在模式能规划到未开通站」）
- **部分开通线里的未开通站 → 北京模式**：方向写**全序站**，`stations[].lines[]` 标 `{id, start, end, status:"pending"}`（`id` 是**线 id** 如 `SZ16`，不是方向 id `SZ16_0`），history 侧配 `station_status deferred`。现在模式起终点禁行、`buildDirectionDisplay`/`effectiveDirectionTerminal` 自动把「开往 X」回退到最后一个非暂缓站、未来模式放行；历史地图画空心圆。
- **过站不停（线路已通、车不停）→ 方向层标 `pending`**：`direction.station[].status = "pending"`，`MetroGraph` 建图时跳过该站并把两侧距离并成跨站区间（参考北京首都机场线望京南、深圳 13 号线西丽高铁站）。
- **整线/整段未开通 → `is_future` 方向**。
- 状态判断用 `StationUtils.isUnavailableStatus()`（只认原始 pending/closed，不受未来模式影响）；实测目标过滤用 `MetroV2.closedStations()`（兼容全局 `stations[].lines[].status`）。
- ⚠️ 合肥 L6「市博物馆」曾只靠 history deferred、`stations[].lines` 为空，导致现在模式仍可规划到（2026-12-02 补 pending 条目）。**新增暂缓站，两处都要写。**

### 4.3 里程
`NetworkMileage`。只有方向声明 `via_directions`（借道共轨）才跨线合并同一区间，否则等价「同线同站对取 max 后逐线相加」——核对数字必须按这个口径。
方向站序里**「终点站前一站」的 `next` 不能为空**：`computeEdgeCost` 取不到距离会禁行，表现为 A→B 能走、B→A 绕远（深圳 6 号线溪头→松岗、通新岭→科学馆踩过）。`MetroGraph.fillMissingReverseDistances()` 会从反方向兜底，`tools/unify_maps.py` 也会在有运行时间或反方向有距离时直接报错；数据侧仍应保持 `next` 完整。

### 4.4 时间
- **运营时间**：线路专属记录优先，`line_id` 为空的全局记录兜底且排最后。
- **发车间隔**：用「与运营时段区间**重叠**」过滤，不能用「完全落在时段内」。
- **运行 / 换乘时间校准**：`run_time_seconds` 与换乘 `time` 都是「基准 × 系数现算」（`base_*` + `*_calibration_factor`），用 `tools/calibrate_city.py` 维护，**禁止手改最终值**；实测段系数恒 1.0 不得覆盖。详见 `doc/03 §5`。
- **拥挤度**：规则按方向键 `线路|起点|终点` 匹配，JSON 里写方向 `id`（如 `B1_0`），由 `buildDirectionIdMap` 映射；星期统一 3 字母小写，比较走 `DayOfWeekUtils`（兼容 `Monday`）。缺规则方向按同线对向继承；低客流专线（机场/磁浮/浦江/22/24 号线）不编造系数。

### 4.5 票价：先分「计价系统」，再看 `specialLines`

一条线网里其实并存好几套互不相通的票价体系，**不能都用地铁阶梯算**：

| 系统 id | 用在哪 | 规则 | combine |
|:--|:--|:--|:--|
| `metro` | 城市轨道（含机场线之外的规划线） | 根级 `price.segments` 阶梯 + `linearExtension` | true |
| `intercity` | 广东城际 8 条、深大/深惠/深广中轴 | 公布票价 **0.66 元/km**，不足 9 km 收 5 元 | true |
| `suburban` | 北京市郊 4 条 / 金山铁路 | 北京：6 km 内 3 元→32 km 6 元，之后每 1 元 20 km，**各线单独计价**；上海：3 元起 + 0.125 元/km | 北京 false / 上海 true |
| `tram` | 8 条有轨电车 + 云巴 | 2 元一票制；北京西郊线/亦庄T1 是 3 元起、6 km 以上 4 元 | false |
| `rail` | 京雄城际 R1 | 国铁动车组 ≈ 0.45 元/km | true |

- 线路用 `lines[].fare_system` 挂系统，缺省 `metro`。`price.systems[]` 定参数，`price.mergeAcrossSystems`（默认 false）控制跨系统是否合并——**默认各自收一次起步价**。
- 这是必须的：深圳福田→长安 43.1 km，合并算地铁 8 元，分开算才是「地铁 7 元 + 城际 9 元 = 16 元」。
- `combine:false` 表示同系统内**每段单独结算**（北京「各线单独计价」就是这个）。
- `specialLines` 仍然保留，但只管**区间固定价**（大兴机场线 35/25/15、市域机场线 26/20/17…、磁浮 50、浦江线 3）。有轨电车和金山铁路原来的一票制硬编码已删，改由 `tram`/`suburban` 系统表达，别写回去。
- 改完数据必须同步 `tools/apply_fare_systems.py` 与 `tools/route_planner.py`，App 与 CLI 的票价口径要一致。
- `fare_for` 里 ladder 模式若系统自带 `segments` 就用自带表，否则回落根级阶梯；`FareCalculator` 的 `excludeSpecial` 分支也**仍按系统分段**（以前硬写 metro，144 km 怀密线会算出 11 元的「地铁价」）。
- `price.systems[]` 的 `note` 和 `linearExtension` **必须拷进** `FareSystemRule`（`FareSystem` 也要有 `note` 字段，Gson 不认识就会被丢掉）：北京 `suburban` 的「32 km 以上每公里 0.05 元」只写在系统的 `linearExtension` 里，漏拷会让 32 km 以上票价被截在尾端阶梯 6 元；城市详情页的「说明」也直接来自 `note`。

### 4.6 换乘三件套，别混用
- **同名站出站换乘** → `transfers[]` 的 `type:"OUT"`（上海火车站 1↔3/4、木樨地 1↔16、湖贝 2↔5、深圳福田口岸 4↔10）。
- **异名站对** → `virtual_transfers[]`（广州建设六马路↔淘金、北京复兴门↔太平桥、深圳岗厦↔岗厦北、黄埔电车「地铁香雪↔香雪」）。虚拟换乘只统计当前模式下 `mainDirs` 实际经过的站点，否则每条线都会挂别人的虚拟换乘。
- **同名站对已在数据层合并成一个站对象**（琶洲 8↔11、五羊邨 5↔10、湖贝），无法表达成 virtual_transfers。
- 上海官方 5 个虚拟换乘站（2026-12 口径：上海火车站/南京西路/虹桥2号航站楼/长清路/曹杨路）全部同名，全走 OUT。
- 本项目把虚拟换乘一律按**两段独立计费**处理，与官方「30 分钟内连续计费」不同——这是已知偏差，不是 bug。

### 4.7 线路标签与换乘标签都按时间轴重算
「分段运营 / 有交路」一律用 `utils/LineTagUtils`（`visibleDirections` / `isSegmented` / `hasShortTurn`），**不要直读** `DataCache.lineSegmentedMap`（那只是「现在」口径）。广州 12 号线现在分段、未来贯通；广州 3 号线现在有交路、未来支线撤销后归零。
线路详情的换乘胶囊与**站点信息页的「所属线路 / 换乘线路」**都用 `LineTagUtils.visibleLineIdsByStation()`（`servesStation()` 判定），该线路在当前模式下必须真的停靠本站才显示。索引按 `FutureMode` 快照缓存，模式变了自动重建。
⚠️ 沪京穗三城 `stations[].lines` 是空数组（只有深圳填了），站点信息页「所属线路」不能只读 `stationLineStatusMap`，必须以可见方向索引为主、状态表只用来取 operating/pending。

### 4.8 地图渲染
- 站点过滤条件必须是「**没有任何方向引用**」（`dirKeys.length > 0`），因为 `getCoord()` 会用 `stationData.find()` 兜底，过滤过头会让线路断线。
- 共线/贯通不再画黄色叠加层，只有 `via_directions` 声明的真实借道用橙色细虚线标出。
- `drawMap()` 和换乘高亮都要跳过 `status === 'pending'` 的站。
- **叠加层（高架/地面胶囊、独立计费轨道）必须按「连续 run」整条画**：一站一画会在每个中间站收一个 `stroke-linecap="round"` 圆头，长高架（北京西郊线最典型）会变成一串链条。`map.js` 用 `segD.replace(/^M/,"L")` 把同 run 各段拼成一条 `d`；`LineMapView` 用 `smoothRunPath(fromPair,toPair)`。带 `r0/r1` 的半段天然断开，单独成 run。
- **叠加层宽度必须跟主线同源**：`map.js` 的主线 `stroke-width` 是 `pxAttr(lineStrokeScreenPx(k), k)`（除回 k 才是屏幕 px），叠加层曾经写死用户单位 1.55/0.7，放大到 k≈6 时主线 4px、胶囊 10px，整条高架糊成半透明色带。现在统一走 `refreshOverlayWidths()`，宽度 = 主线宽 × 倍数（底色 1.31 / 芯 0.63；计费底色 1.13 / 芯 0.5，与 `LineMapView` 的 10.5/8、5/8、9/8、4/8 对齐）。
- **叠加层内芯用「本线颜色的浅色调」（`tintOf(color, 0.5)` / `tintColor(lineColor, 0.5f)`），不用纯白**：纯白把线路从中间劈断，看不出这段属于哪条线。高架胶囊和独立计费轨道同一口径。
- 高架/地面与独立计费会撞在同一段（西郊线、磁浮线既是高架又单独计价）：两套宽窄不同的胶囊叠一起，端点错位会挤出白斑，所以 `farePairs` 必须排掉 `elevatedPairs`（JS 侧靠 `pd.__elevatedPairs`）。
- 注意「站群圆光晕」在放大后会连成宽带，容易被误认成叠加层——判据：把叠加层宽度压到 0 重装，宽带不变就说明是站圆，不是叠加层。
- **站圆半径受「最近邻站距」约束**：`stationRadiusOf(d, k) = min(基准半径, 最近邻距离 × k × 0.4)`，下限 1.1 px。中心城区站距小（8~10 px），半径不压就会连成一条半透明色带；郊区站距大，一律走原值。「中心区域」不用手画，密度自动识别。
- **每帧属性写入要「变了才写」**：缩放时 `zoom` 回调每帧给 1500 个站名（y + font-size）、1500 个站圆（r）、上百条线（stroke-width）赋值，无条件写就是四千多次 `setAttribute` + 样式重算，低端机直接掉帧。统一走 `attrIfChanged(selection, name, compute)`（每元素一份 WeakMap 缓存）。注意它的第三个参数只能是函数或**常量值**——传字符串当函数调用过，报 `compute is not a function`。
- 站名查对象用 `stationByName` Map（`getCoord` 原来每站一次 `stationData.find`，建图 O(n²)）；路线模式判「站在不在路线上」用 `routeStationSet`，别用数组 `includes`。
- **折线模式（`geometry: "polyline"`）**：线路级字段，`map.js` 与 `LineMapView` 都认。默认走 Hermite/Catmull-Rom 平滑；折线是给「形状点稀疏、站间距几十公里」的城际/市郊用的——切向量取前后站连线的半向量，跨度一大曲线就被甩出去（怀密线雁栖湖→怀柔北一段外甩过 229% 弦长，画出个圈）。折线拐角靠 `stroke-linejoin: round`（Android 是 `Paint.Join.ROUND`）抹圆，不需要单独插圆弧。当前标记：广州东环城际 `DH`、北京 `S2`/`HMX`/`TMX`。

### 4.9 电车与规划线的既有口径
- **8 条有轨电车**（京 XJ 西郊线/YT1 亦庄T1、沪 SJT1/SJT2 松江、穗 THZ1 海珠/THP1/THP2 黄埔、深 LH 龙华）：全部 `special:true` 走 `specialLines` 扁平票价（松江/海珠/黄埔/龙华 2 元，西郊线/亦庄T1 3 元起 + ≥6km 4 元分段），无拥挤度规则（按 1.0 平峰），不走实测校准。**距离是 wiki 逐站里程或高德坐标直线 ×1.05 估算**，未经实测不要拿去比里程。`open_times` 缺 LH/SJT（回退全局）。SJT2 是环线（`is_loop`、B2 式双方向）。线路色是近似值，待校准。
- **深圳 15 号线**是首条环线：草绿 Pantone 376C ≈ `#94C83D`、32.21km/24 站（起止听海），B2 环线模式（全环站表双方向、末站 next=闭合缺口、`is_loop:true`）。
- **深圳 22 号线一期**：柠檬黄 Pantone 107C ≈ `#FCD425`、34.2km/21 站（上沙→黎光）。
- 规划线一律**仿北京 B22 模板**：direction 全 `is_future`、无 history ops、`history.canon` 挂方向 id。

### 4.10 历史线网时间轴：已移除（2026-12-05）
- 所有城市 JSON 的 `history` 字段已删，App 侧历史线网地图功能（`HistoryActivity` / `TimelineView` / `history.js`）已整条下线。地图页不再有「历史」按钮，抽屉不再有「历史地图」入口。
- `tools/history/` 下的史料 CSV 和 `apply_history.py` / `build_city_history.py` 等脚本**还留着**，但已无人消费；如确认不再需要可整体清理。
- ⚠️ 别和「历史行程」（`TripHistory`，用户坐车记录）混——后者仍是活跃功能。

---

### 4.11 跨城同名站（一个 JSON 装两城之后最容易翻车的地方）

**站名在一个文件里就是全局唯一键**，三处都按它聚合：

- `metro_route_core` / `route_planner`：节点键是 `方向|站名`，换乘边由 `station_lines[站名]` 里同站不同方向两两相连生成；
- Android `MetroV2.applyTransfers()`：`stations.getAsJsonObject(站名)` 直接按站名取对象；
- `MetroGraph`：站点即节点名。

所以**同名 = 同站**，一旦两个城市各有一个同名站，它们的换乘边就会串起来。典型事故：东莞「市民中心」（原鸿福路站，2024 年东莞轨道交通局批复更名，真实站名）与深圳 2/4 号线「市民中心」撞名，东莞 1/2 号线被静默挂到深圳站对象上，「现在模式脱网」当场失效。

**口径照 metro-lang（同作者项目）v2 JSON 规范**（`doc/01-metrolang-reference.md`：「同名站跨城市时内部键为 `城市::站名`，导出 JSON 用 `站名 (城市)`」）：

| 情况 | 处理 | 例子 |
|:--|:--|:--|
| 同城同名 | **合并成一个站对象**，`lines[]` 挂两条线，自动生成换乘边，不写 `transfers` | 城际「五和」与地铁 5/10 号线「五和」合并后一个站挂 5 条线 |
| 跨城同名 | 客城那侧改名 `站名 (城市)`，原名进 `otherNames` 备查 | `市民中心 (东莞)`、`沙田 (东莞)`（深圳 14 号线沙田在坪山，与东莞沙田镇无关） |

**不要**用「建两个同名站对象」绕过去——换乘边是按站名聚合的，两个对象仍然会串。必须真的把名字改掉。

**动手前的三轮自检**（`inject_dg_metro.py` 末尾的 `check_disconnected()` 是现成实现）：

1. 客城站名 ∩ 主场站名 = ∅；
2. 没有任何站对象的 `lines[]` 同时含两城线路（`DG` 和 `SZ` 混挂）；
3. `stations[].name` 无重复（Android 字典会静默覆盖）；
4. 真建一次图：剔掉城际后，东莞地铁与深圳地铁必须是两个连通分量（见 §4.12）。

### 4.12 「脱网」怎么验证（东莞地铁的既定口径）

东莞 1/2 号线与深圳地铁在**现在模式**没有直接换乘（10 号线东延、11 号线北延、6 支线北延都还没开通），但**加了穗深城际之后两城客观上能连通**（2019 年就通了，梅塘→深圳机场经「东莞 1 号线→东莞西站→穗深城际→深圳机场」真实可达，约 135 分钟）。

所以断言要分层写，别写「两城完全不连通」：

- 剔掉城际线（`SS/SSJQ/SD/SD2/SH/ZZ`）后建图 → 现在模式**必须**是两个连通分量，未来模式必须是 1 个（经 6 支线北延深理工—梅塘）；
- 带城际时两城连通是**正常**的，别当 bug 修。

---

### 4.13 城际 / 市郊铁路：站表必须对官方，形状靠 `waypoints`

这 20 多条城际是分批手写进去的，**站表和坐标全都出过错**，2026-12 做过一轮全量核实，结论按下面记：

**（1）站表以官方为准，别凭印象写。** 典型错误：
- 佛莞城际写成了「广州南—陈村—北滘—伦教—龙江—东莞西」（那是广佛南环的站），官方是**广州南—广州长隆—东环—官桥北—广州莲花山—麻涌—东莞西，7 站 36.681 km**；
- 穗深城际广州段写成「广州东—石牌—天河东—奥体中心—新塘南」，实际是**新白广段：竹料—钟落潭东—九佛—佛塱—新龙—镇龙—永宁北—永宁南—新塘南**；
- 「沙田站」已更名**东莞港站**；深大城际第 10 站官方叫**坪山**（不是坪山高铁站）；广州东环的是**大石东**（与地铁 3 号线大石是两座站，别合并）；
- 广佛肇城际漏了狮山/云东海/大旺/四会/鼎湖东/鼎湖山/端州/肇庆 8 站；广佛西环漏了两端枢纽（佛山西、花都）。

**（2）官方站表里带「中心里程 / 站间距离」的，直接拿来当 `next`**，比按坐标等比缩放准一个数量级。已知有两张表：
- 广佛肇城际：广州 0 / 佛山西 30 / 狮山 38 / 狮山北 42 / 三水北 48 / 云东海 59 / 大旺 65 / 四会 72 / 鼎湖东 84 / 鼎湖山 93 / 端州 104 / 肇庆 111（km）；
- 28 号线（佛穗莞城际）：中心里程 AK，鹭洲 16.956 → 新塘 86.714，17 站累计 **69.852 km**（全线鹭洲—松山湖 113 km / 29 站）。

**（3）形状问题不是坐标一处的事，`waypoints` 才是正解。**
`map.js` 只用站坐标 + Hermite 切向插值，站距 5~40 km 的城际会被画成横穿城市的直线或 100° 急折。渲染层**早就有 `waypoints` 机制**（`direction.waypoints = [{after:"站名", points:[[lon,lat],…]}]`，对向方向自动镜像，Android 侧完全不读它），但此前五城一条都没用。
做法：`tools/inject_waypoints.py` 把 OSM route relation 的 way 几何贪心缝成折线 → 每站投影取沿线里程 → 相邻站之间抽稀（RDP 0.25 km，最多 12 点）写成 waypoints。判据：
- 站序与线位**单调**且离轨 <1.5 km 才注入，否则跳过该段并报警（说明站表本身错了，先改站表）；
- relation 的 way 成员**不保证首尾相接**，直接按成员顺序拼会拼出「56 km 的线变成 157 km」这种重复兜圈，必须贪心缝合。

**（4）改完坐标必须重算站间里程**：`tools/rescale_next.py <城市> --all-new`，等比缩放让 `next` 之和保持官方全长，末段吸收零头。

**（4.1）人工白名单**：`tools/check_intercity_geom.py --fix` 会拿 OSM 铁路站覆盖坐标，但有的站名是两条线共用的、位置却不一样，必须人工定。白名单在脚本的 `MANUAL_COORDS` 里（`(城市, 站名) -> 理由`），`--fix` 跳过、报告里标「人工白名单」。目前只有一条：**狮山北**——佛山 4 号线与广佛肇城际共用站名，城际站偏北（23.156），4 号线从博爱路一路向南到大江社村，按城际坐标会先北上再折回、多出 2.5 km 假绕行，所以取相邻两站插值 `(112.979745, 23.128895)`。别让 OSM 改回去。

**（5）新增城际会让图幅暴涨**，超出 `basemap.bbox` 的站会画在无底图的空白上（广州西到肇庆 112.46、上海南到金山卫 30.73、北京北到沙城 40.69 / 南到雄安 39.04）。加线后要同步扩 bbox 并补瓦片，否则地图观感很差。

---

### 4.14 无障碍设施：从官网逐站抓，不许编

`stations[].accessibility`（`tools/fetch_accessibility.py`）：

```json
"accessibility": {
  "source": "上海地铁官网", "updated": "2026-12-03",
  "toilets":  [{"kind":"normal|accessible|third","line":"3号线","where":"站厅中间近6号口","area":"paid|unpaid|outside|mixed"}],
  "nursing":  [...], "elevators": [{"scope":"entrance|concourse|platform","where":"…","from":"street","to":"concourse","selfService":true}],
  "ramps": [...], "helpPoints": [...], "extras": [{"name":"升降平台","where":"…"}], "tactilePaving": "available"
}
```

1. **别再用「卫生间」兜底**。以前每个站都显示「卫生间」，是因为没有数据、代码 `else` 里硬凑的。现在没有数据就显示「暂无收录」。
2. 覆盖：北京 402/515、上海 416/546、深圳 319/541。**广州、合肥官网没有逐站设施数据**（广州只有一篇《无障碍乘车指引》），这两个城市保持无字段。
3. 数据源（都是运营方官网）：
   - 北京 `bjsubway.com/api/guanwang/v2/lineStations` + `getStationDetail?accLocation=`：卫生间 / 无障碍卫生间 / 母婴室 / 出入口直梯 / 站内直梯 / 扶梯 / 升降平台 / 爬楼车 / 招援设备，按线路分行；
   - 上海 `m.shmetro.com/interface/metromap/metromap.aspx?func=stationInfo&stat_id=`：`toilet_position` 里逐线条目，`icon1`/`icon2` 编码「费区内/外/车站外/无无障碍」，另有 `elevator`（含自助、临时停用日期）；
   - 深圳 `szmc.net/.../wuzhangaichengchezhinan/<slug>/`：逐线表格（无障碍卫生间/第三卫生间/盲道/无障碍电梯位置）。**slug 毫无规律**（`line6wzass`/`Line8`/`Line6Z`/`line10wzass`），从 1 号线页面左侧导航现抓，别硬编码。
4. `area` 只在官网明说时才填（上海靠图标、深圳/北京按「站台→付费区、站厅/出入口→非付费区」推断，其余留 null）。**宁可不说，也别让乘客按错方向出站再进站。**
5. 抓取缓存放 `tools/out/acc_raw/`，重跑默认走缓存；`--refresh` 才重抓。
6. 站名对不上是常态（尾部空格、`·`/`・`、带不带「站」），统一走 `norm()`；广州/规划站/国铁站整批对不上属正常。

### 4.15 计价规则在界面上怎么展示（城市详情页）

数据到界面的链路，别断在中间：

```
assets/map/<城市>.json  price.systems[] + price.mergeAcrossSystems + lines[].fare_system
        │  Gson（com.rabbitc.subway.data.json.FareSystem）
        ▼
DataParser.parsePrice()  →  FareSystemRule（id/name/mode/baseFare/ratePerKm/minFare/
                                       roundTo/combine/segments/linearExtension/
                                       defaultFare/note/inherited）
        │  DataCache.getFareSystems() / getLineFareSystemMap() / getFareSystemId()
        ▼
CityInfoActivity.displayPriceTable() → appendFareSystems() → 「计价系统」区块
```

- **三段都要有**：地铁那套（根级 `price.segments` + `linearExtension`）渲染成「分段计价」表；`price.systems[]` 里**除 metro 以外**的每套系统各起一个小节，逐项列出：计价方式（ladder / perKm / flat）、起步价、每公里单价、最低票价、里程阶梯、阶梯延伸、取整、是否合并计价、**适用线路**（按 `lines[].fare_system` 反查线路名）、**说明**（系统自带的 `note`）。
- 末尾补一行「跨系统」：`price.mergeAcrossSystems` 为 false 时写「不合并，每换一套系统重新收一次起步价」。
- `metro` 那套在「计价系统」里只说明「里程阶梯（见上方分段计价）+ 全网合并计费 + 适用线路条数」，不重复抄一遍阶梯表。
- **系统 id 顺序**：`DataParser` 用 `LinkedHashMap` 存 `fareSystems`，保证「metro 在前、其余按 JSON 顺序」；别改回 `HashMap`，界面顺序会乱。
- 数值格式：`numStr()` 去掉无意义小数位（3.0 → 3，0.66 → 0.66）；阶梯尾端 `rangeEnd >= 900` 视为「X km 以上」（北京有轨 6~999 就是这个约定）。
- **解析层两个漏项已修，别再漏**：`FareSystem` 要有 `note` 字段（Gson 不认识就丢），`DataParser` 要把 `note` 和 `linearExtension` 一起拷进 `FareSystemRule`（北京 `suburban` 的「32 km 以上每公里 0.05 元」就只写在系统自己的 `linearExtension` 里）。

---

## 5. SOP：给一条线补延伸段 / 新规划线

这是本仓库最高频的数据活，照下面走。

**先抄现成模板**（都是幂等的，改成你的数据再跑）：

| 场景 | 脚本 | 可抄的点 |
|:--|:--|:--|
| 既有线加延伸段（未来） | `tools/fix_sz_ext_future.py` | 通用性最强：克隆开通方向当模板、只重算接缝站、断言齐全（深圳 10/11/6 支线） |
| 线路已通、末端几站没开通 | `tools/fix_sz13_open_status.py` | 拆「开通 N 站 + 未来 M 站」、过站不停标 `pending`、反向方向直接切片 |
| 整条规划线注入 | `tools/history/inject_sz_15_22.py` | 全 `is_future`、无 history ops、环线 B2 写法 |
| 跨市延伸 + pending + deferred | `tools/history/inject_sh_13_ext.py` | dirKey 起终点更新、「开往 X」回退、距离直线 ×1.05 |
| 市域线 + 未开通站 | `tools/history/inject_hf_s1.py` | 已存在即退出 |
| 有轨电车批量接入 | `tools/history/inject_trams.py` + `tools/geo_amap.py` | 注意 `geo_amap.py` 依赖高德 key，现在没额度 |
| 运行时间回填（未来方向） | `tools/fill_ext_run_times.py` | 见步骤 4 |
| **跨城地铁注入 + 脱网判定** | `tools/inject_dg_metro.py` | 1.0.7 新增。按 `(city, name)` 建索引、跨城重名加 `站名 (城市)`、末尾 `check_disconnected()` 真建图验两个连通分量 |
| **城际铁路批量注入** | `tools/inject_sz_intercity.py` / `inject_gz_intercity.py` / `inject_bj_rail.py` | 1.0.7 新增。五件套（lines/方向/open_times/headway/history.canon）+ 同城同名自动合并成换乘；`future` 与 `status`（运营/在建/规划）分开写 |
| **整条规划线注入（广州 26 号线）** | `tools/inject_gz26.py` | 换乘站直接复用既有站坐标（表里写 `None`）、其余按走廊插值、里程按直线距离缩放到官方全长 |
| **改票价体系** | `tools/apply_fare_systems.py` | 只改 `CITY_SYSTEMS` / `LINE_SYSTEMS` 两个字典，幂等；改完同步跑 `route_planner.py` 对账 |
| **补无障碍设施** | `tools/fetch_accessibility.py` | 三城官网逐站抓，缓存在 `tools/out/acc_raw/`；`--city 北京 --dry` 先看命中率 |
| **OSM 坐标采集（免费、无 key）** | `tools/overpass.py` + `tools/osm_fetch.py` + `tools/osm_geom.py` | `overpass.py` 三件套：GET + `User-Agent` + `Accept`，POST 会被 406；大 bbox 自动分块。`osm_fetch.py` 走官方 `/api/0.6/map`（单块 5 万节点上限） |
| **城际站表核实 / 重建** | `tools/rebuild_intercity.py` | 1.0.8 新增。官方站表 + 官方里程表（广佛肇 12 站 111 km、28 号线 17 站 69.852 km）写进 `SPEC`，一键重建站序/里程/方向；缺坐标的站直接在表里给值 |
| **城际坐标对账** | `tools/check_intercity_geom.py` | 1.0.8 新增。站坐标 vs OSM 铁路站逐站比偏差（>1 km 标红），`--fix` 直接纠正；同名站必须带 8 km 距离上限，否则「聚龙」「凤岗」会匹到几百公里外的同名站 |
| **城际形状（waypoints）** | `tools/inject_waypoints.py` | 1.0.8 新增。OSM relation 线位 → 贪心缝合 → 站点投影 → RDP 抽稀 → 写 `direction.waypoints`；站序与线位不顺或离轨 >1.5 km 的段自动跳过 |
| **站间里程重算** | `tools/rescale_next.py` | 1.0.8 新增。改完坐标必须跑，等比缩放保持官方全长，末段吸收零头 |
| **OSM relation 导出** | `tools/dump_route.py` + `tools/fetch_rail_routes.py` | 1.0.8 新增。导出某条 relation 的有序停靠站（站名可能为空，用最近的有名站补）；`fetch_rail_routes` 按区域列 relation 清单 |

**步骤 0 · 先定表达方式**（按 §4.2）：整段没开通用 `is_future`；线路已通但某几站没启用，用全序站 + `stations[].lines` pending。

**步骤 1 · 查证官方口径**，必须凑齐这六项，缺项就去搜（新闻稿 / 百度百科 / 深圳交通百科 fandom / 东莞自然资源局公示）：
① 全长 ② 站数 ③ 站名（注意 4 期口径与地方规划口径会改名）④ 走向描述（官方常用「沿 X 路敷设」）⑤ 深圳段/东莞段分段长度 ⑥ 换乘关系。

**步骤 2 · 定坐标** → 见 §6。这一步最花时间，别用印象填。

**步骤 3 · 写数据**
- `stations[]` 加站：`{name, lon, lat, city, otherNames, lines:[]}`；地方名与深圳口径不一致时写进 `otherNames`（如 `龙平西路` 的 `otherNames:["宏盈"]`）。跨市站的 `city` 写真城市（东莞），别一律写深圳。
- `lines{}` 加未来方向：`_2` 正向、`_3` 反向，`is_future:true`，**以同向的开通方向为深拷贝模板**（这样已开通站的官方里程天然保留）。
- 站点的 `lines[]` 指向**未来方向的起终点**并标 `status:"pending"`（照 13 号线「东角头」的写法）。
- 换乘站在 `transfers[]` 补 `type:"PENDING"` 双向条目（照「东角头」SZ2_8↔SZ13）。
- 里程：只给**接缝站**（如双拥街）和新站重算，其余保留原值；重算时同步删掉 `run_time_seconds` 等时间字段（区间变了旧值不成立）。

**步骤 4 · 运行时间**：`tools/compute_run_times.py` **默认跳过 `is_future` 方向**。要填未来方向的时间，复制一份 JSON 把 `is_future` 临时翻成 `false` 再跑模型，然后用 `tools/fill_ext_run_times.py` 回填（只补缺失值）。注意这工具**默认在旁边生成 `<输入名>_区间时间.csv`**——一定要 `-o` 指到 `tools/out/`，否则 CSV 会被打进 assets。

**步骤 5 · 验证三件套**
1. 脚本里写 `assert`：首末站名 = start/end、末站 `next is None`、其余 `next` 为正数、站名不重复、站名都在 `stations` 里。
2. `python tools/route_planner.py <城市> <起点> <终点> --future` 能连通；**去掉 `--future` 应该不通或绕远**（证明没泄漏到现在模式）。
3. 回归一条既有线（如 `深圳 福田口岸 双拥街`），数字应一字不差。

**步骤 6 · 记文档**：在 §4 或本文件末尾变更表加一条，写清**口径**（为什么这么表达）而不只是改了哪个文件。

---

## 6. 坐标从哪来（高德额度已用光）

按可靠性从高到低：

1. **OSM（首选，免费、无 key、同为 WGS-84）**：`tools/osm_fetch.py` 按小块下载 `api.openstreetmap.org/api/0.6/map?bbox=` 到 `tools/out/osm/`（已 gitignore，约 47 MB，随时可删），`tools/osm_geom.py` 解析求道路交点/找同名要素，`tools/corridor_profile.py` 出走廊里程剖面。
   - **单块上限 5 万节点**，bbox 大了报 400（`too many nodes`），切小再试。
   - 已运营站的坐标拿来**对判据**：双拥街差 3 m、黄阁坑差 6 m，说明两边同坐标系，可以放心混用。
   - 未建站在 OSM 里通常**没有**（`railway=construction` 只有城际），要靠「道路交点 + 村口公交站」推。
2. **道路交点法**（本次定 10 号线东延用的）：官方说「沿 X 路敷设」，就用 X 路的 way 几何去和官方提到的交叉路/村口求交点。判据：站点是否落在走廊上、站距是否均匀（1~2 km）、和官宣的锚点距离是否吻合。
3. **腾讯/高德 POI 参考坐标**：搜索时经常能带出带经纬度的参考资料，但那是 **GCJ-02**，必须用 `map.js` 的 `basemapGcjToWgs` 逻辑换算（`tools/` 里没有现成 Python 版，需要时照 map.js 移植）。验证办法：换算后应落在 OSM 同名要素 20 m 内——凤岗汽车客运站就是这样验出 15 m 偏差的。
4. **Overpass 可用，但要选对实例**（2026-12 实测，推翻此前「全挂」的结论）：
   - **只有 `https://overpass.openstreetmap.fr/api/interpreter` 有中国数据**。`osm.ch` 是瑞士实例（查中国恒返回空 `elements[]`），`de` 限流、`kumi`/`private.coffee` 超时，`lz4`/`z`/`osm.jp`/`osm.ru` 直接返回空。
   - 调用必须 **GET + `?data=…` + `User-Agent` + `Accept: application/json`**；POST 会被 nginx 挡成 406。
   - 大 bbox 必须**切块**（`tools/overpass.py` 的 `tiles()` 自动切，步长 0.25~0.35°），单块别超过 0.35° 见方，否则 502。
   - 现成工具：`tools/fetch_rail_stations.py`（区域铁路站坐标）、`tools/fetch_rail_routes.py`（线路 relation 清单）、`tools/dump_route.py`（导出某 relation 的有序停靠站）。
5. **不要用的**：`nominatim` 在本机返回 403。

> 反面教材：加合肥 S1 时用高德 POI 直线，加深圳 15/22 时用高德 POI + 插值。高德额度现在没了，**新数据一律走 OSM**，历史数据的口径别反过来当成标准。

---

## 7. 已知坑位（都踩过）

- **`TableLayout` + `stretchColumns` 装不下长文本**：城市详情页票价表原来是两列 `TableLayout`（`stretchColumns="1"`），一旦塞进「0~6 km 3 元 · 6~12 km 4 元…」这种整句，值列被量成比屏还宽、又不参与 shrink，整列被顶到卡片外——表现为「所有值突然全不见了」。现在票价表改成横向 `LinearLayout` 行 + 值列 `0dp/weight=1`。别试 `setColumnShrinkable(0,false)`：列宽会被算成 0，更糟。
- **横向 field-line 里的长值会把标签压成一列单字**：`QqFieldLabel`（`weight=1`）+ `QqFieldValue`（`wrap_content`）是默认写法，值一长就把标签挤到 0 宽（站点信息页「收藏信息」原来就是这样）。正确写法：标签不给 weight，值 `0dp + weight=1 + gravity=end`，长文本在右侧换行。
- **负 margin 被忽略**：通栏标题栏靠「父容器 padding=0 + 子元素 12dp margin」，不要写 `layout_marginStart="-12dp"`。
- `QqTile` / `QqSummaryTile` 自带 `0dp + weight=1`，只能放在水平行容器；`QqTileWide` 必须 `match_parent` 且不带 weight。
- `QqChipButton` 默认也是 `0dp + weight=1`，塞进「输入框 + 按钮」行要显式覆盖成 `wrap_content` / `weight=0`。
- `fitsSystemWindows` 必须放**根容器**，只放在内部 ScrollView 会让标题栏被状态栏遮挡。
- 状态栏色带（`StatusBarBackdrop`）**不能**在 `onActivityCreated` 里加：`setContentView` 会 `removeAllViews()` 把它清掉，只能在 `onActivityResumed`。
- `values-night/themes.xml` 里同名 style 是**整体替换**不是合并，覆盖时必须 `parent` 指回完整定义的 `Base.Theme.Subway`。
- `android:exported="false"` 的二级页不能用 `am start -n` 启动（SecurityException），验证要走抽屉导航。
- `ic_note` 是非零填充路径，小尺寸会渲染成实心方块，要用 `ic_clipboard` 这类轮廓图标。
- 换图标后启动器仍显示旧图：`am force-stop` 不够，需 `pm clear com.google.android.apps.nexuslauncher` 清缓存；真正生效的是 `mipmap-anydpi-v26/ic_launcher.xml` + `@mipmap/ic_launcher_foreground`，不是 `drawable/ic_launcher_foreground.xml`（模板残留）。
- 应用内地图副本 `files/maps/` **优先于** `assets/map/`，改数据后要同步推送设备副本才看得到新字段。
- **测试专用模拟器** `metro-test-api35`（Pixel 6 / API 35 / 端口 5556），2026-12 新建，别再用 `ai-companion-api35`（那台装了别的 App，频繁抢前台，截图会拍到别人的界面）：
  ```bash
  emulator -avd metro-test-api35 -port 5556 -no-boot-anim -no-snapshot-save -gpu swiftshader_indirect -no-audio
  adb -s emulator-5556 install -r app/build/outputs/apk/full/debug/app-full-debug.apk
  ```
  新建时 `avdmanager` 要求 `JAVA_HOME` **不带** `in`，否则报 invalid directory。
- 坐标换算：这台是 1080×2400，截图按 486 宽看的话点按坐标 ×2.222；`全屏` 按钮在 (920,400)。
- adb（Git Bash）所有命令加 `MSYS_NO_PATHCONV=1`，否则 `/sdcard/x.png` 会被转成 Windows 路径；临时文件放 `tools/out/` 再 push（`/tmp` 不是真实路径）。
- 模拟器 1080×2400，按 480 宽的截图坐标点按要 ×2.25；时区是 GMT，验证拥挤度/发车间隔要 `adb shell date 11301820` 之类调时间。
- **`.gitignore` 里有 `*.bak`，但 `.bak` 照样会被打进 APK**（`assets/` 全目录打包）。2026-12-03 已删掉 `assets/map/` 下三个 `.json.bak`（1.3 MB），以后备份放 `tools/out/`。
- 站点 `lines[]` 里的 `id` 是**线 id**（`SZ16`），方向记录里是**方向 id**（`SZ16_0`）。用前者去匹配方向表会得到 936 条假阳性。
- **`adb exec-out screencap -p` 会返回上一帧**：在这台模拟器上用过一次，截图看起来完全没变化，误判成「代码没生效」。改用 `adb shell screencap -p //sdcard/shot.png` + `adb pull //sdcard/shot.png tools/out/x.png`。
- **模拟器有两个，别搞混**：`emulator-5554`（Pixel 6 / API 35 / 1080×2400，本轮一直在用）和 `metro-test-api35`（按 §7 的命令起在 **5556** 端口）。真机是 `998f7aff`（1280×2772），插上后 `adb devices` 才能看到；离线时 `adb -s 998f7aff` 会报 device not found。
- **模拟器负载高时会出现主线程 ANR**：`ActivityManager: ANR in ... MainActivity, Reason: Input dispatching timed out`，logcat 里 CPU 占用 100%+。这种是环境慢（WebView 冷启动 + 891 KB JSON 解析）不是代码回归，别急着改逻辑；重启应用再看。
- **模拟器上「点了没反应」多半是 app 还没初始化完**：先 `adb shell dumpsys window | grep mCurrentFocus` 确认当前 Activity 是谁，再决定要不要重试点按。

---

## 8. 页面清单（manifest 里 39 个 `<activity>` 登记项 / 38 个具名页面，下表按组归并）

| 分组 | 页面 | 内容要点（不可删减） |
|:---|:---|:---|
| 顶层 | 查询 `MainActivity` | 起终点+交换、策略两行（最短时间/最少换乘/更多选项）、收藏、附近站点、结果统计+建议+导航、分段路线 |
| 顶层 | 地图 `MapViewActivity` | 地图+长按选点、重置路线/路线详情（悬浮 Tip）、线路图例（长按看详情）、右滑抽屉 |
| 顶层 | 城市详情 `CityInfoActivity` | 城市信息（线路数/里程/版本/公司）、计价表、线路列表；作为 tab 时隐藏返回箭头（`EXTRA_AS_TAB`） |
| 历史 | 历史行程 `TripHistoryActivity` | 抽屉二级页（底栏高亮「查询」）：搜索、分页每页 20 条、行=起终点+时间+模式+统计标签、点击回填 |
| 线路 | 线路详情 `DirectionInfoActivity` | 8 卡：名称+标签、方向选择、方向信息、站点列表、线路信息、技术参数、概览图、链接 |
| 线路 | 路线详情 `RouteDetailActivity` | 摘要统计 + 分段卡片 + 步骤化站点 |
| 线路 | 站点信息 `StationInfoActivity` | 坐标、所属线路、换乘、状态、虚拟换乘、无障碍、收藏/打卡 |
| 线路 | 选择地图 `MapManageActivity` | 导入/导出、文件列表（单击切换、长按重命名/删除）、电脑同步 |
| 打卡 | 站点打卡 / 新增打卡 | 记录行、Markdown 导出（`打卡记录_YYYY-MM.md`）、备注+小作文+照片 |
| 打卡 | 通勤距离 / 批量计算 | GPS 或手填站点、结果统计、批量表 + CSV |
| 打卡 | 收藏管理 / 多站点任务链 | 标签起终点、上移下移、任务链步骤卡 |
| 工具 | 实测 `MetroV2Activity` | 测量对象、当前计时（开始/停止/清空/记录本段/下一段）、记录与审核、覆盖预览、探测器 |
| 工具 | 分段记录 / 审核修订 | 搜索、可编辑秒数、采用值、分页 20 条 |
| 工具 | 覆盖与打卡预览 / 站点探测器 | 已测+复测统计、图例、进度列表；半径 1–50000 米探测 |
| 设置 | 设置 / 关于 / 编辑资料 | API Key、未来模式开关；GitHub + B 站（`bilibili://space/291318539`，失败回退网页）；默认名称 `小兔糖糖_OvO`、默认头像为应用图标 |

---

## 9. 构建、验证、发版

### 构建
```bash
export JAVA_HOME="/c/Program Files/Java/jdk-22"      # 指根目录，不是 bin
./gradlew assembleFullDebug  --console=plain         # 日常验证
./gradlew assembleFullRelease                       # 发版构建（只有 full 一个 flavor）
```
- **只有 full 一个 flavor**（2026-12-05 起）：`lite` / `tiny` / `ocr` 全部删除，`app/src/lite/` 资源目录也已删。`main` 里 `R.bool.show_editor_entries = true` 是唯一出处，`AppDrawer`/`MainActivity` 读它没问题。**release 单包**（`tools/release.py` 的 `FLAVORS = ["full"]`）。
- **瓦片底图与 OCR 已移除**（2026-12-05）：`src/tiles/` 已删，别再加回 `assets.srcDir("src/tiles")`；ML Kit 依赖和 `ocr` flavor 已删，别再加回 `ocrImplementation`。full 包约 25 MB。
- 纯口径改动建议把**两种模式都过一遍**；截图/dump 落 `tools/out/`（已 gitignore），`uiautomator dump` + 正则取 `bounds` 定位控件。
- 站点资料链接由 `tools/add_station_links.py` 维护（百度百科走卡片接口、维基走 MediaWiki API 并校验城市）：`--check` 校验失效、`--cached-only` 离线复用缓存。百度词条页直连返回 403，不要用 HTTP 状态码判活。

### 发版
版本号在 `app/build.gradle.kts` 的 `defaultConfig`（`versionCode` 加一、`versionName` 改三位）。单包命名 `MetroAndroid-<版本>-full.apk`，tag 用 `v<版本>`。

**本机没有 `gh` CLI**，用 `tools/release.py`——它从 Git 凭据管理器取 token 调 REST API：
```bash
python tools/release.py --tag v1.3.2 --name "v1.3.2 一句话" --notes-file tools/out/notes.md --dry-run
python tools/release.py --tag v1.3.2 --name "v1.3.2 一句话" --notes-file tools/out/notes.md
```
`--dry-run` 会校验凭据、APK 是否齐、versionName 与 tag 是否对得上，不创建任何东西。正文写清楚「改了什么口径」而不是「改了哪个文件」。release 用的是本机 debug keystore（换电脑发版要把 `~/.android/debug.keystore` 带走）。

**发下一版（1.3.1）的步骤**（照抄，只改版本号与 tag）：

```bash
# 1) 升版本号：app/build.gradle.kts → versionCode = 258 / versionName = "1.3.2"
# 2) 单包（ocr / lite / tiny flavor 均已删）
export JAVA_HOME="/c/Program Files/Java/jdk-22"
./gradlew assembleFullRelease
# 3) 发版说明写到 tools/out/notes.md（每次都整个覆写，别在旧版本内容上追加）
python tools/release.py --tag v1.3.2 --name "v1.3.2 一句话" \
        --notes-file tools/out/notes.md --dry-run
python tools/release.py --tag v1.3.2 --name "v1.3.2 一句话" \
        --notes-file tools/out/notes.md
# 4) 打完 tag 再改 AGENTS.md 头部、§0.5 状态、§12 变更表
git tag v1.3.2 <发版提交> && git push origin v1.3.2
```

- **发版前先 `git push origin master`**，tag 指到发版提交。
- `release.py` 上传一个包约 25 MB，仍然用后台任务跑更稳——别中途 kill，脚本传完才算完成。
- 版本号**只在这一处**改：`app/build.gradle.kts` 的 `defaultConfig`；AGENTS.md 头部、§0.5、§12 变更表同步改，别漏。

---

## 10. 待清理与已知遗留

### 10.1 离线瓦片底图：已移除（2026-12-05）
- `src/tiles/` 目录、build.gradle 的瓦片 `assets.srcDir`、`map.js` 的 basemap 渲染层/GCJ 校正/底图开关、`.bmetro` 包里的 basemap 全部删除。地图现在是**空白底 + 线网**（`background` 水系/绿地若 JSON 有仍会画）。
- 取景语义统一为 contain（整张线网装进视野，不裁站）。
- 用户设备 `files/netmap/` 下可能残留旧瓦片目录，App 不再读取，可忽略（想清就手动删）。

### 10.2 出瓦片的两个坑（`tools/fetch_tiles.py`）
- **skip 只认 `.png`**：`fetch_one()` 判重看的是 `src["ext"]`（amap 是 png），已经转成 `.webp` 的旧瓦片不会被识别，重跑会**全量重下**。想让脚本跳过就得把旧瓦片以 `.png` 名义放进去（或者接受重下，498 片约 30 秒）。
- **`.webp.webp` 双扩展名**（1.0.7 已修）：`strip_metro()` 里 `dst = p[:-4] + ".webp"` 对已经是 `.webp` 的输入会变成 `xxx.webp.webp`，一次生成过 218 个垃圾文件。现在改成只有 `.png` 才改名、`.webp` 就地覆盖。
- 换底图前**必须对比观感**：取一片重叠瓦片 `git show HEAD:<path>` 出来跟新图做像素差（`np.abs(a-b).mean()`）。上海那次（212 块 vs 218 块、197 块哈希全不同）就是没对比导致不敢替换。1.0.7 两次扩容的差值都是 1~2（等于 WebP 重编码噪声），可以放心替换。

### 10.3 其他
- 深圳城际/东莞地铁的**票价**走的是深圳地铁里程阶梯 + 线性扩展，长距离会算出 `18.5587` 这类小数。CLI 已 `round(fare, 1)`，App 侧本来就是 `%.1f`，暂不单独做城际费率。
- `GraphicsViewUtils.isColorBright`、`ic_moon` 已无调用点，可删。
- `DataCache.lineSegmentedMap` 暂无消费方（标签已改用 `LineTagUtils`），保留作「现在口径」数据源。
- `MainActivity` 约 1750 行，用户确认不再大改，后续只做最小改动。
- README 里「四城/五城」口径不一，统一为五城（北上广深 + 合肥）。
- 城际/规划线的坐标是**走廊近似值**（与地铁共站的复用真实坐标，其余按路名插值），误差百米到公里级；里程已按官方全长缩放到 `next` 之和，所以里程/时间可用、地图形状够用，但别拿去做精确测距。

---

## 11. 求职助手（`jd/` 包，Kotlin）

仓库里除了地铁，还有一整套本地「求职助手」：导入 JD（**粘贴文本**，截图 OCR 已移除，见 §11.5）→ 规则解析 + 评分 → AI 写招呼语 / 定制简历 → 通勤计算 → 导出 PDF。**它有自己的数据目录、自己的 AI 端点配置，和地铁功能基本不共享代码**（只共用「住处位置 + 步行参数 + 高德 Key」）。

### 11.1 目录与链路

| 包/文件 | 职责 |
|:--|:--|
| `jd/JdStore.kt` | `JdRecord`（一条 JD 档案）+ `JdRecordStore`（`filesDir/jd/records.jsonl`）+ `JdStores` 单例入口 |
| `jd/JdPipeline.kt` | 编排：导入 → 解析 → 评分 → AI 两件套（`greeting` / `tailoredResume`） |
| `jd/parse/JdParser.kt` | 规则解析（词表在 `JdRules`，可由 `jd_rules.json` 覆盖） |
| `jd/parse/JobScorer.kt` + `ScoringConfig.kt` | 评分口径（通勤/薪资/待遇/附加四项，设置页可改） |
| `jd/parse/JdTemplates.kt` | **招呼语模板 + 两条 AI system 提示词**（存 `templates.json`，设置页「模板与规则」可改） |
| `jd/parse/JdTemplateRender.kt` | `{{占位符}}` 替换 |
| `jd/ai/AiClient.kt` | OpenAI 兼容客户端（非流式），`complete()` 为 `open` 仅为测试可覆写 |
| `jd/ai/GreetingGenerator.kt` / `ResumeTailor.kt` | 招呼语 / 定制简历，AI 不可用时招呼语降级模板 |
| `jd/pdf/ResumePdfExporter.kt` | md → PDF（两页 A4） |

### 11.2 定制简历发什么（`ResumeTailor.tailor`）

**必须发 JD 原文整段**，不能只发解析出的 `jdText`：

- 解析器为了评分会把正文滤掉噪声行（薪资行、公司卡、"立即沟通"…），于是「加分项」「团队介绍」这类只在原文里的内容 AI 就看不到；
- 原文用 `===== 原文开始 ===== … ===== 原文结束 =====` 包起来，**并声明这是粘贴/识别出来的文本**（可能有错字/漏字/断行错乱/串行，按语义理解、别因错别字误判要求）；
- `rawJdText` 为空时回落 `jd.jdText`——手填了字段但没粘正文也不会发不出去。

招呼语（`GreetingGenerator`）目前仍只发结构化字段 + JD 正文，要同样改的话照 `ResumeTailor` 的写法。

### 11.3 提示词的口径与迁移（最容易翻车）

- 两条提示词是**用户可改的**（模板与规则 → 「招呼语提示词」/「简历提示词」），默认值在 `JdTemplates.kt` 的 `TPL_*` 常量里。
- 简历提示词的关键口径：**项目最多 4 个**（从主稿「项目经历」里已有的项目按相关度取前 4，禁止新增）、只能改措辞不能改数字、总量 ≤90 行 md。
- ⚠️ **保存时四项提示词是整份写进 `templates.json` 的**。所以老用户即使从没改过，文件里也钉着一份旧默认——改默认值对他们是**无效**的。
  1.1.4 加了 `JdTemplates.migrated()`：只在「文件内容 == 某个历史版本默认」时替换成新默认，用户改过一个字符就不动。
  - 现有两份**逐字快照**：`LEGACY_RESUME_SYSTEM_V1`（1.1.3 及更早，1~3 个项目）、`LEGACY_RESUME_SYSTEM_V2`（1.1.4~1.3.0，最多 4 个项目但仍写「截图/PDF 识别（OCR）」）。`ResumeTailorPromptTest` 对两份都有迁移断言。
  - **下次再改简历提示词时，要把当前默认拷一份成新的 legacy 快照并加进 `migrated()` 的 `when`**，否则这次修复同样到不了老用户手里。快照必须逐字一致（含空格/换行），改完用 `git show HEAD:<该文件>` 提取旧默认对比验证。

### 11.4 验证方式

- **离线**：`ResumeTailorPromptTest`（8 项）用 `CaptureClient` 覆写 `AiClient.complete()` 截获请求体，断言原文/Marker/文本免责说明/回落/两份 legacy 迁移/自定义提示词是否真的进了消息。改这块务必先跑它。
- **联网**：`AiGenerateTest` 需要 `DEEPSEEK_API_KEY` 环境变量，没设就 skip；输出落 `tools/out/ai_*.txt`。
- 设置页的「模板与规则 → 校验」按钮会检查占位符拼写，改提示词后跑一下。

### 11.5 OCR 图像识别：已移除（2026-12-05）

用户要求取消图像识别，**只保留文本粘贴**。改动清单：

- 依赖：`libs.mlkit.text.chinese` 从 `gradle/libs.versions.toml` 与 `app/build.gradle.kts` 删除（含 `fullImplementation` / `ocrImplementation`）。
- flavor：`ocr` 从 `build.gradle.kts` 删除，当时只剩 full / lite / tiny；`tools/release.py` 的 `FLAVORS` 同步。（随后用户要求只保留 full，见 §12 AZ。）
- 代码：删 `JdOcrEngine.kt`、`src/full` 与 `src/lite` 的 `JdOcrProvider.kt`；`JdImportActivity` 重写为纯粘贴；`JdListActivity` / `activity_jd_list.xml` 删截图入口。
- 数据兼容：`JdRecord.SOURCE_SHOT` 常量**保留**，旧记录详情页显示「截图识别（旧版）」；新导入只产生 `SOURCE_TEXT` / `SOURCE_MANUAL`。
- 文案：默认提示词与 `ResumeTailor` 请求体不再声称「截图/PDF 识别（OCR）」，改成中性的「粘贴或识别出来的文本，可能有错字/漏字/断行错乱」；老用户提示词靠 `LEGACY_RESUME_SYSTEM_V2` 自动迁移（§11.3）。
- **`JdParser` 内部的「OCR 行 / 伪 OCR 行」术语保留**：那是解析器的数据格式（`JdFields.OcrLine`，含包围盒比例坐标），与图像识别能力无关，改名会波及解析器和测试 fixture，别顺手删。
- 备份 `.ocr_removal_backup_20261205/`。验证：单测全绿、三 flavor debug 构建通过、full APK 约 25 MB 且 ML Kit 类 0 个。

---

## 12. 变更记录（压缩，完整叙述见 git 历史）

| 日期 | 批次 | 内容 |
|:---|:---|:---|
| 11-29~30 | 重构 + P~S | `dimens.xml` 落地、`styles.xml` 补齐 QQ 组件、35 个布局归一化；线路详情可拖动悬浮 Tip；`RouteSession` 跨页会话；线路名加城市前缀 |
| 12-01 | H~O | 标题栏直角、取消夜间模式；方向示意背景线路+换乘点、底栏动画、路线详情统一 |
| 12-01 | A/C~E | 线路详情拆 8 卡 + 2 列瓷片；代码生成视图收敛到 XML、硬编码色收敛到色板 |
| 12-01 | 未来模式 + F/G | 新增 `FutureMode`，`MetroGraph` 按开关建图；`StatusBarBackdrop`、底栏去胶囊 |
| 12-01 | T~AA | 应用图标改兔子地铁；头像 `content://` 失效修复；`is_future_removed`；城市详情改悬浮球；实测页「下一段」自动保存 |
| 12-01 | Y/Z/AB | 数据统一 `unify_maps.py` + 四城接入；未来模式去灰罩、虚拟换乘按本线过滤、强制竖屏、`LineTagUtils` 标签重算；新增 `calibrate_city.py` 与 `doc/` 知识库 |
| 12-02 | AC/AD | 历史地图上线（doc/09）；地图页/城市详情右滑抽屉；新增 `route_planner.py`；**lite 停用出包** |
| 12-02 | AE | 四城历史核查修正；**新增 8 条有轨电车** + 109 站（`geo_amap.py` + `inject_trams.py`）；虚拟换乘补齐双机制 |
| 12-02 | AF | **合肥 S1 线上线**（47.5km/14 站，市域 120km/h 4B）；修 L6「市博物馆」可规划到的漏洞 |
| 12-02 | AG/AH | **深圳 15 号线（首条环线）+ 22 号线一期**整线未来注入；北京 28/M101 同日；上海 13 号线西/东延伸 pending 注入 |
| 12-03 | AI | 深圳 20 号线口径修正：机场北之后 11 站不算开通，拆 5 站开通 + 16 站未来（`fix_sz20_open_status.py`）；出 **v1.0.5** |
| 12-03 | AJ | 深圳 13 号线南延修正（开通到深圳湾口岸 27 站 / 未来 30 站，西丽高铁站过站不停）；**10 号线东延 + 11 号线北延 + 6 支线北延**三条延伸段坐标与未来方向（坐标改用 OSM 免费源，`fix_sz_ext_future.py`）；出 **v1.0.6**；清理 `assets/map/*.bak`；新增 `tools/release.py` |
| 12-03 | AK | **东莞地铁 1/2 号线并入深圳文件**（脱网口径、跨城同名消歧 `市民中心 (东莞)`）；**深圳 6 条城际**（穗深/机前/深大/大亚湾/深惠/深广中轴）；**广州 26 号线**（规划，32 站 70.8km）+ **8 条城际**；**北京市郊铁路 4 条 + 怀兴城际 + 京雄 R1**；新增 `overpass.py`（免费 OSM 坐标）、`inject_dg_metro.py`/`inject_sz_intercity.py`/`inject_gz26.py`/`inject_gz_intercity.py`/`inject_bj_rail.py`；修 `fetch_tiles.py` 双扩展名 bug；出 **v1.0.7** |
| 12-03 | AL | **上海金山铁路**（56.4km/9 站，独立特线票价 3~10 元）；**广州 28 号线**（佛穗莞城际，鹭洲—新塘 17 站 69.852km，全 `is_future`）；**城际全量核实**：穗深城际补「东莞港/深圳机场北」、深大补「坪山」正名、大亚湾段补「响水河」、穗深广州段改回新白广 9 站、广佛肇补足 12 站（官方里程表）、广佛西环补两端枢纽、佛莞城际整条重建（7 站 36.681km）、东环「大石→大石东」独立建站；**修城际形状**：117 站坐标按 OSM 校正 + `waypoints` 接入真实线位（穗深 13 段/东环 12 段/穗深穗段 8 段/广清 3 段/金山 6 段/北京 S2·通密 5 段）；底图扩广州西界、上海南北界；新增 `fetch_rail_stations.py`/`fetch_rail_routes.py`/`dump_route.py`/`check_intercity_geom.py`/`inject_waypoints.py`/`rebuild_intercity.py`/`rescale_next.py`/`fix_gz_fd.py`；发现只有 `overpass.openstreetmap.fr` 有中国数据；出 **v1.0.8** |
| 12-03 | AM | **票价分系统计费**：`price.systems[]` + `lines[].fare_system`（metro / intercity / suburban / tram / rail），跨系统默认分开结算、同系统由 `combine` 控制合并；`FareCalculator` 改用 `SysAccumulator`，`excludeSpecial` 分支也按系统分段；`tools/apply_fare_systems.py` 落数据，`route_planner.py` 同步；**无障碍设施重做**：删掉「每站都显示卫生间」的兜底，改 `accessibility` 为 toilets/nursing/elevators/ramps/helpPoints/extras 列表（区分付费区内外、按线路给具体位置），`tools/fetch_accessibility.py` 从北京/上海/深圳官网逐站抓（402/416/319 站），广州合肥无官网数据保持「暂无收录」；**新增 `ocr` flavor**（带 OCR 不带瓦片，60 MB）；出 **v1.1.0** |
| 12-03 | AN | **高架区间连续化 + 叠加层宽度归一**：高架/地面胶囊从「一跳一画」改成按连续 run 拼一条 `d`（`map.js` 的 `segD.replace(/^M/,"L")`、`LineMapView` 的 `smoothRunPath(from,to)`），长高架不再是一串圆头链条；叠加层宽度由写死的用户单位改成「主线宽 × 倍数」并随缩放/高亮实时重算（`refreshOverlayWidths`），修掉放大后胶囊 10px、主线 4px 的糊团；**独立计费/高架的内芯改成「本线色浅调」**（`tintOf/tintColor(color, 0.5)`），中间那条线不再是纯白；出 **v1.1.1** |
| 12-03 | AP | **地图渲染提速**：`attrIfChanged` 让站名/站圆/线宽/叠加层宽度「值变了才写 DOM」（缩放时每帧四千多次 `setAttribute` 是卡顿主因）；`stationByName` 索引替掉 `getCoord` 里的 `stationData.find`（建图 O(n²)）；路线模式改用 `routeStationSet.has`；叠加层选择集缓存 |
| 12-03 | AO | **折线绘图模式 + 站圆半径封顶**：新增线路级 `geometry: "polyline"`（广州东环城际、北京 S2/怀密/通密），折线拐角用 ROUND join 抹圆，修掉 Hermite 在长站距上把线甩出去的问题（怀密线外甩 229% 弦长）；站圆半径按「最近邻站距 × 0.4」封顶，中心城区放大后不再连成色带；**狮山北**坐标改为佛山 4 号线相邻站插值并写进 `check_intercity_geom.py` 的 `MANUAL_COORDS` 白名单；出 **v1.1.2** |
| 12-03 | AQ | **北京底图瓦片删除**（907 文件 / 8.7 MB，`北京地铁.json` 的 `basemap` 一并删除，map.js 不再发瓦片请求，也不再报「底图瓦片缺失」）；**城市详情页补全计价规则**：新增「计价系统」区块，按 `price.systems[]` 逐套展示计价方式/起步价/每公里/阶梯/阶梯延伸/取整/是否合并/适用线路/说明，并给出跨系统结算口径；票价表由 `TableLayout` 换成 `LinearLayout` 行（值列 `0dp+weight=1`），长值右对齐换行、标签不再被压缩；**站点信息页排版修复**：「收藏信息」标签被值挤成竖排单字的问题（去掉标签的 `weight`、值列 `0dp+weight=1`），并删掉从未使用过的 `stationFavoriteList` |
| 12-03 | AR | **简历定制发 JD 原文 + 最多 4 个项目**（§11.2 / §11.3）：`ResumeTailor.tailor` 新增 `rawJdText`，原文整段用 `===== 原文开始/结束 =====` 包起来发过去，并声明「这是 OCR 识别文本、可能有错字漏字断行错乱」；项目挑选默认口径由「1~3 个」改「最多 4 个」且明确只能从主稿已有项目里挑；新增 `JdTemplates.migrated()` 一次性迁移「用户没改过的旧默认提示词」（`LEGACY_RESUME_SYSTEM_V1` 必须与旧默认逐字一致，改提示词时要同步这份快照）；`AiClient` 改 `open` 以便测试截获请求体，新增 `ResumeTailorPromptTest`（7 项离线断言）；东莞 `DG1/DG2` 线名去城市前缀；步行建议去掉 30 分钟上限 |
| 12-04 | AS | **上海线网接入 OSM 线级轨道图**：29 条线全部写回 `geometry`（33 条轨道 / 1498 个 span / 14700 个顶点），`--fix-stations` 顺带修正 195 个站坐标、补 284 条 `platform_coords`；`osm_tracks.py` 三处算法修正：① OSM 导出缺带名车站时用 App 站坐标兜底**给 stop 命名**（上海匹配率 12/29→29/29）；② `dedupe_chains` 用 `unique_km` 保住 Y 形支线（10 号线航中路支线不再被当重影删掉）；③ 新增 `split_roundtrip`，把施工线位的上下行双隧道在折返点切开（22 号线崇明线 84 km 假链→42.3 km）；新增 `tools/fix_tram_coords.py` 把松江有轨电车 41 个 GCJ-02 站坐标按 OSM 同名站回算；`unify_maps --check` 全绿、单测 99 项 0 失败、预览与模拟器截图验收通过 |
| 12-04 | AT | **深圳线网接入 OSM 线级轨道图**：27 条线写回 `geometry`（28 条轨道 / 1364 个 span / 12816 个顶点），东莞 1/2 号线一并接入（`NET` 补 `东莞轨道交通`）；`--fix-stations` 修正 109 个站坐标、补 139 条 `platform_coords`；6 条城际按 `SKIP_LINES` 跳过、继续走 `waypoints`，坪山云巴 OSM 无数据保持无 geometry；`osm_tracks.py` 四处修正：① 每个 relation 内部**先 link 再跨 relation 去重**（7/9 号线末端断段不再被当重影删掉，57.8 km 假双线→32.3 km）；② `dedupe_chains` 补 `_far_end()`，区分「真 Y 形分叉」与「同线双方向局部偏移」；③ `construction_chains` 先展开环线+去重，`closed_loop` 不切往返（15 号线 31.5 km 闭合环）；④ `_same_corridor` 要求重合 ≥1.5 km，折角续接能缝上（19 号线）；`tools/fix_tram_coords.py` 泛化到 `--city`，回算龙华有轨电车 12 个 GCJ-02 站；`unify_maps --check` 全绿、单测通过、预览与模拟器截图验收 |
| 12-04 | AU | **广州线网接入 OSM 线级轨道图**：27 条线写回 `geometry`（32 条轨道 / 1374 个 span / 14916 个顶点），佛山 2/3/4/11 号线一并接入（`NET` 补 `佛山地铁`）；`--fix-stations` 修正 140 个站坐标、补 140 条 `platform_coords`；城际 + 28 号线按 `SKIP_LINES` 跳过（广州东环城际 `geometry:"polyline"` 保持折线模式），26 号线 OSM 无线位保持无 geometry；新增施工线位别名 G8/G12/G13/G18/G22/G24/F4/F11（13 号线 34.3→60.0、18 号线 58.7→124.7、12 号线 26.5→36.7、G24 从无到 31.4 km）；`tools/fix_tram_coords.py --city 广州` 回算海珠/黄埔 3 条有轨电车 24 个 GCJ-02 站；`unify_maps --check` 全绿、单测通过、预览截图验收 |
| 12-04 | AV | **删除广州「芳白城际」FB 与「广花城际」GH**（按用户要求下线两条规划城际）：删除 `lines.FB`/`lines.GH`、17 个站的 `stations[].lines[]` 里 FB/GH 条目、`history.canon` 的对应键；站名全部与其他线路共用，**没有产生孤立站点**；换乘表/`history.ops`/`virtual_transfers` 经核对无引用；`SKIP_LINES["广州"]` 同步移除 GH/FB；⚠️ 运营公司分工**不在 JSON 里**，而在 `tools/unify_maps.py` 的 `OPERATORS["广州"]`（GZCJ 的 `Lines`），漏改会让 `unify_maps --check` 报「引用了不存在的线路」；广州线数 37→35、方向 92→88 |
| 12-05 | AW | **新增 7 城线网**（南京 15 / 徐州 4 / 成都 17 / 重庆 13 / 郑州 13 / 天津 13 / 苏州 9 条线，均带 OSM 线级 `geometry`），内置城市 5→12；`DataLoader.CITY_DIR_KEYS` 同步；天津 OSM 骨架重抓（站名挂 `railway=stop`+`subway=yes`）、苏州 5 条合成 relation（`synth=suzhou` 标签，勿用 id 区间判断）。新城市无 `history`。 |
| 12-05 | AX | **移除历史线网地图 + 离线瓦片底图**（用户要求）：① 12 城 JSON 的 `history` 字段字节级删除；② 删 `HistoryActivity`/`TimelineView`/`activity_history.xml`/`history.js` + 抽屉与地图页入口 + Manifest 登记，`map.js` 顶部留恒 false 兼容桩（**历史行程 `TripHistory` 保留**）；③ 删 `src/tiles/`、build.gradle 瓦片 srcDir、`map.js` basemap 渲染层/GCJ/底图开关、`map.html`/`map.css` 对应 UI、`SubwayMapView.resolveMapBaseUrl`，取景统一 contain；④ **`.bmetro` 改为 gzip 压缩的线网 JSON**（删 `MapBundle.java`/`MapBundleTest.java`，格式识别内联 `DataLoader`），不再有 zip/basemap。备份 `.history_removal_backup_20261205/`。验证：单测 107 项 0 失败、四 flavor 构建通过、APK 0 瓦片条目 + 12 城 JSON、`unify_maps --check` 全绿、深圳基线不变。 |
| 12-05 | AY | **删除 OCR 图像识别，只保留文本粘贴**（§11.5）：删 ML Kit 依赖 / `ocr` flavor / `JdOcrEngine` / 两端 `JdOcrProvider` / JD 列表与导入页截图入口；`SOURCE_SHOT` 仅作旧记录兼容。默认提示词与 `ResumeTailor` 请求体去掉「截图/PDF 识别（OCR）」措辞，新增 `LEGACY_RESUME_SYSTEM_V2` 快照让老用户自动迁移（§11.3）；`tools/release.py` 当时改三包（随后 AZ 改单包）。备份 `.ocr_removal_backup_20261205/`。**随 v1.3.1 发布**（1.3.0 Release 已在 OCR 删除前上传四包）。 |
| 12-05 | AZ | **只保留 full 一个 flavor**（用户要求）：删 `lite` / `tiny` flavor 与 tiny sourceSets，删 `app/src/lite/` 资源目录（`show_editor_entries` / `app_name` 以 `main` 为准），`tools/release.py` 的 `FLAVORS = ["full"]`。保留 `edition` 维度与 `-full` 后缀，APK 路径不变。顺手修正路线基线：1.3.0 起 `福田口岸→双拥街` 为 **28.7 km**（旧文档写 27.8）。**随 v1.3.1 发布**。 |
| 12-05 | BA | **北上广深背景清理 + 河道回归**（用户要求）：四城 `background` 的 water/green/building 按站网 bbox 外扩 0.02° 裁掉范围外元素（**类别全保留**，不按类别删）；从本地 Geofabrik GPKG（`gis_osm_waterways_free`，river/canal/stream）重采 `river` 线，RDP 0.00018、≤80 点；`map.js` 河道 stroke 改 `#C2DDF0` 与水体同色。⚠️ 上海 JSON 原本是**紧凑格式**，重写必须用 `separators=(',',':')`，否则 3 MB 涨到 7 MB。**随 v1.3.1 发布**。 |

---

## 13. OSM 线级轨道图（北京 / 上海已完成，广州 / 深圳 / 合肥待做，2026-12-04）

> **这一节是给下一位 AI 的完整交接。** 目标、算法、踩过的坑、下一步都在这里。
> 其它章节不用先看。

### 13.1 目标与动机

现在的轨道几何有两套来源：

- `direction[].waypoints` —— 手绘的形状点（`inject_waypoints.py` 注入），只覆盖少数线；
- 其余线靠 `map.js` 拿站坐标做 Catmull-Rom 样条插值，**是直线连站，不是真实线位**。

用户的要求原话：

> 「这个软件对于真实路线反而是比较重要的」
> 「线级轨道图其实我建议可以平滑化」
> 「数据结构建议从 waypoints 升级为线级轨道图（lines[id].geometry.tracks + spans）」
> 「如果两个方向相同，建议只绘制一个方向（除非特殊情况，比如首都机场线）」

所以目标是：**轨道几何以 OSM 实测路网为准**，并且用**线级**轨道图表达，
两个方向共用一份轨道 → 渲染时同线只画一条线，不再出现「往返双线重影」。

### 13.2 数据来源

| 项 | 说明 |
|:--|:--|
| OSM 原始文件 | `G:/` 下 13 个（上海+江苏、北京、南京、合肥、深圳、广州、哈尔滨、徐州、天津、西安、郑州、重庆、成都）。北京 = `G:/北京地铁.json` |
| 天津 | `G:/天津地铁.json` 同郑州：只有 relation 骨架，且 `role=stop` 节点全无坐标。已重抓成 **`G:/天津地铁_geom_full.json`**（28 relation + 784 节点）。天津的车站名大量挂在 `railway=stop` + `subway=yes` 的停车点节点上，只认 `railway=station` 会漏一半站 |
| 苏州 | 骨架 `.tmp_sz_skel.json` → **`G:/苏州地铁_geom_full.json`**（25 relation + 1031 节点），再由 `tools/synth_suzhou.py` 追加 5 条**合成 relation**（3/6/7/11 号线 + 4 号线支线）。合成元素打 `synth=suzhou` 标签，重跑时按标签清理 —— **不要用 id 区间判断**，真实 OSM 节点 id 已到 120 亿，任何手写阈值都会把真节点删掉 |
| 郑州 | `G:/郑州地铁.json` 只有 relation 骨架（456 个 stop 里 411 个、119 条 way 全缺），已用 Overpass 按 relation id 重抓成 `G:/郑州地铁_geom.json`，再与带名车站节点 `G:/郑州地铁站.json` 合并成 **`G:/郑州地铁_geom_full.json`**（26 relation + 634 站节点）。郑州的 stop 节点**全都没有 name**，站坐标只能反过来取带名车站节点 |
| 格式 | Overpass `out geom` 的**原始** JSON：`elements[]` = node / way / relation。不是 App 的地图格式，两者不通用 |
| 重新抓取 | `tools/fetch_osm_area.py`（本次新建）。已验证抓回来的结果与 `G:/` 现有文件**逐元素一致**，可以放心重抓 |
| OSM 里有的 | route relation（一个 relation = 一个方向）、stop 成员节点、way 成员内联几何 |
| OSM 里没有的 | `role=stop` 节点**没有 name**（要靠坐标吸附到 station 要素）；市郊铁路是 `route=train`；规划线根本没有实体轨道 |

**坐标系**：OSM 是 WGS-84，与 App 一致（注意 App 里另有 66 个站是高德 GCJ-02 没回算，见 §13.7）。

### 13.3 本次新建的工具（全部未提交）

| 脚本 | 作用 |
|:--|:--|
| `tools/fetch_osm_area.py` | 按 area 名抓 OSM（多 area 联合块 + 分块防 414），21 个城市预设 |
| `tools/analyze_osm_raw.py` | OSM 原始文件统计：元素类型、route relation、车站数、bbox、乱码检测 |
| `tools/analyze_osm_deep.py` | 同名站真重复（>150 m）、stop 名可解析率、跨城同名冲突 |
| `tools/analyze_osm_feasibility.py` | 站序可恢复率（坐标吸附 300 m 容差 + 网格索引） |
| `tools/compare_app_vs_osm.py` | App ↔ OSM 站集差、坐标偏差、线路匹配、`next` 自洽性 |
| `tools/audit_line_coord_deviation.py` | **逐线**坐标偏差（三种匹配规则：标签类型过滤 / 就近候选 / 站名规范化） |
| `tools/audit_coord_system.py` | 三分类：WGS-84 / GCJ-02 / 其他偏差 / 无对照 |
| `tools/audit_next_vs_osm.py` | `next` 区间距离 ↔ OSM 沿线距离 |
| `tools/audit_track_deviation.py` | **轨道偏差**：站到轨道的垂距 + 里程三方对比（含 0.6 km 断口切链） |
| `tools/report_osm_raw.py` / `report_osm_final.py` | Markdown 报告生成 |
| **`tools/osm_tracks.py`** | **核心**：OSM → App 线级轨道图（见 §13.4） |

分析结论落在 `tools/out/OSM对照修正方案.md`（含 66 个 GCJ-02 站的表、逐线偏差表、
轨道偏差统计：中位 121 m / p90 702 m / 最大 1705 m）。

### 13.4 线级轨道图的数据结构与算法

**结构**（写进 `app/src/main/assets/map/<城市>地铁.json` 的 `lines[id].geometry`）：

```jsonc
"SD": {
  "geometry": {
    "tracks": [ { "id": "T1", "path": [[lon,lat], ...], "length_km": 29.99 } ],
    "spans":  [ { "track": "T1", "from": "北新桥", "to": "东直门",
                  "from_km": 0.0, "to_km": 1.28 } ]
  }
}
```

- `tracks` 是**物理线位**（一条线可以有多条：主线 + 支线 + 上下行分离段）；
- `spans` 是「轨道 ↔ 站对」的映射，`from_km` / `to_km` 是沿轨道的里程；
- **里程按行进顺序写**，所以 `from_km` 可能 > `to_km`（App 的方向可能与轨道走向相反）；
- 挂在**线**上而不是方向上 → 两个方向共用一份轨道 → 同线只画一个方向。

**六条算法决策**（`tools/osm_tracks.py` 里都有注释）：

1. **按 relation 成员顺序拼 way**，不做几何贪心缝合。OSM 的 route relation 里 way 成员
   本来就按线路顺序排，相邻成员首尾间隙 0.0 m。贪心缝合会把「站内联络线」
   （首都机场线北新桥往西 1.26 km 的区间段）误当成主线开头，把连续的链切两段。
2. **用 OSM stop 锚点算里程**，不拿 App 站坐标去投影。App 站坐标有真实误差，
   用它投影会让正线链被判「离站太远」而丢弃（首都机场线只剩 1.26 km 支线就是这个 bug）。
3. **序列对齐（DP）**：App 站序 ↔ OSM stop 序，带间隙罚分的编辑距离。
   两边都会漏站（OSM 漏未来站「望京南」，App 漏 OSM 多出的站），必须允许「未匹配」。
   **并且要双向试**：OSM relation 方向常与 App 相反（机场线 rel 是「北新桥→2号航站楼」，
   App 的 SD_0 是「2号航站楼→北新桥」）。
4. **站名要软匹配**：OSM 叫「首都机场2号航站楼」，App 叫「2号航站楼」，
   严格相等匹配不上。用「包含关系 + 长度比惩罚」。
5. **平滑用 Chaikin 切角**（默认 2 轮），不用 Catmull-Rom —— Catmull-Rom 会甩出凸包
   （§12 的 AR 批次已经因为 Hermite 外甩 229% 弦长改过一次）。
6. **未开通的规划方向（`is_future=true`）不生成 spans** —— OSM 里还没有实体轨道，
   硬塞进去会让区间高亮画到主线上去。规划方向继续用 App 原有的 `waypoints` 渲染。

**处理链**（`build_line_geometry`）：

```
各 relation 按成员顺序拼链 → simplify_chain(去整链往返) → dedupe_chains(去重影)
→ link_chains(接回被切开的区间段) → dedupe_chains → rdp(6m 抽稀) → chaikin(2 平滑)
→ DP 对齐出站锚点 → 逐站投影算里程 → 生成 spans → 顶点吸附到站坐标
```

### 13.5 已验证的基准

首都机场线（逐项核对过，接手先跑它）：

```bash
python tools/osm_tracks.py --city 北京 --lines SD --list
```

期望输出：

```
  首都机场线   rel 2062998,2062999   轨道 1 条 / 260 点 / 30.0 km / spans 10
        SD_0  → T1  6 站
        SD_1  → T1  6 站
```

**北京全网（2026-12-04 写回时的实际值）**：

- 30 条线有 `geometry`，共 12336 个顶点；6 条无匹配全是规划线（22/28/M101/亦庄T1/怀兴/京雄R1）。
- 首都机场线 30.0 km / 260 点；2 号线 23.3 km（环线）；10 号线 57.1 km。
- S2 线 **2 条轨道**：南口→沙城 66.1 km + 南口→延庆 37.1 km，spans 6（覆盖 3/4 段）。
- 怀柔—密云线 147.2 km；通密线 71.2 km；城市副中心线 63.7 km。
- 18 号线在 OSM 里没有 relation，保持无 geometry（不再错配 13 号线）。

**别再怀疑「怀密线应该是 76 km」**：官方 **144.6 km 是单程全长**（北京北—古北口），
北京北到古北口直线就有 108 km，76 km 不可能。S2 的 **108.3 km** 也是官方「含沙城支线」全长。
之前 §13.6/§13.7 里「实际约 80 / 76」的说法已作废。

### 13.6 踩过的坑（2026-12-04 补充）

**几何 / 算法**

| # | 坑 | 后果 | 现在的做法 |
|:--|:--|:--|:--|
| 21 | `geometry` 字段名冲突：老数据是字符串 `"polyline"` | 直接写对象会覆盖「折线模式」语义；`Line.geometry` 是 `String`，Gson 遇到对象直接抛异常 | 对象里带 `polyline:true`；`Line.geometry` 改成 `LineGeometry` + `@JsonAdapter` 兼容两种形状；`map.js` 用 `geometryModeOf()` 只取模式 |
| 22 | `link_chains` 把「接口之后还共走廊」的两支缝成一条 | S2 南口分叉（沙城支线 + 延庆支线）缝成 103 km 假链，里程/高亮全错 | `_same_corridor()`：接口后 1 km 内还有近点就不缝；但 ≤1.5 km 的短链（站台股道/联络线）例外 |
| 23 | span 按「连续站段」找一条轨道覆盖 | S2 这种 Y 形线没有任何一条轨道能覆盖「延庆→康庄→沙城」，整条线出不了 span | 逐**站对**生成 span，换轨处留空 |
| 24 | 只用「过了 500 m 闸门」的锚点投影 | 八达岭 App 坐标偏 845 m，锚点被闸门丢掉，退回 App 坐标后垂距 539 m，那一段 span 没了 | 锚点 / 松散锚点 / App 坐标**取垂距最小者**（雁栖湖相反：OSM 有个同名点在 3.7 km 外，App 坐标才对） |
| 25 | 把「Track 总长」当线路里程 | S2 两条轨道 66.1+37.1=103.2，官方 108.3 是含沙城支线的全长，两个口径不同，不是 bug | 报告里分开写轨道条数/总长；运营里程仍以 `next` 之和为准 |

**工具 / 校验**

| # | 坑 | 处置 |
|:--|:--|:--|
| 26 | `unify_maps.py` 的运营公司表没登记新线 | `--check` 直接 SystemExit「未分配运营公司」，geometry 校验根本没机会跑。已补齐北京/上海/广州/深圳（规划线挂母体公司、城际挂广东城际/北京局、东莞与坪山云巴单列） |
| 27 | `unify_maps.py` 写盘用 `indent=2` | 与 assets 现有 `indent=1` 不一致，一跑就是全文件重排。**只跑 `--check`** |
| 28 | 以为 `LINE_ORDER` 不含 `geometry`/`fare_system` 会被丢掉 | `ordered()` 会把未列出的键按原顺序附在最后，实际不丢；但键序会变，diff 噪音大 |

### 13.7 顺带查出、还没修的问题

| 问题 | 状态 |
|:--|:--|
| **市郊铁路里程** | **已确认不是 bug**：S2 108.3 / 怀密 144.6 / 通密 83.4 是官方口径，轨道长度（102.7 / 147.2 / 71.2）与其一致，之前记的「实际 80/76」是错的 |
| **66 个站是 GCJ-02 污染**（深圳 8 条有轨电车全线、约 600 m 东偏） | 已定位，未修。`tools/audit_coord_system.py` 可复现 |
| **`next` 存的是直线距离不是沿线距离**，里程系统性偏小 5.6% | 已量化，未修。改完要重跑 `tools/calibrate_city.py`（§4.4：禁止手改最终值） |
| **北京 37 处站坐标离轨道 >400 m**（八达岭 845 m、雁栖湖 3722 m 是 OSM 同名点） | `unify_maps --check` 会报提示（不阻断）。等 Step 6 与 GCJ-02 回算一起修 |
| 6 号线郝家府一段、大兴机场线丽泽段、S2 延庆—康庄段没有 span | OSM 缺段 / App 站序本身不符，不是算法问题，渲染时留空 |

### 13.8 下一步（按顺序做，每步都要有验证）

**Step 1–5 已完成（2026-12-04）**：

1. ~~修市郊铁路的 relation 选择~~ → 实际根因不是 relation 选择，而是 `link_chains` 把分叉缝成假链 + span 不能换轨，已按 §13.6 的 22/23 修掉；
2. ~~写回北京~~ → 30 条线写入 `geometry`，语义层零改动；
3. ~~改 `map.js`~~ → 有 geometry 就按 spans 裁剪轨道、同线只画一个方向、忽略 waypoints、缺 span 回落 Hermite；
4. ~~`LineMapView` 对齐~~ → 概览图同样按 spans 采样，叠加层共用同一套索引（站 i = 第 i*SMOOTH_SEGMENTS 个采样）；
5. ~~`unify_maps.py` 加 `check_geometry()`~~ → 轨道/顶点/里程/接续校验，站坐标偏差只告警。

**Step 6 — 站坐标修正（单独评审）**

`--fix-stations` 会把 `stations[].lon/lat` 改成 OSM 锚点。北京全网 114 处，
最大偏差 397 m（平安里），37 处 < 50 m。
⚠️ §13.7 里已经查出 App 有 66 个站是 **GCJ-02 污染**，
所以「站坐标修正」和「GCJ-02 回算」**必须一起做**，否则两套坐标系会打架。
先跑 `tools/audit_coord_system.py` 拿到 66 站清单。

**Step 7 — `next` 改沿线距离**

`next` 是区间距离，被里程和票价消费（§4.3）。现在存的是直线距离，
系统性地把里程算小 5.6%。改成沿线距离后**必须重跑 `tools/calibrate_city.py`**，
不能手改最终值（§4.4）。

### 13.9 怎么验证「这次改动真的生效」

1. **数据层**：`python tools/osm_tracks.py --city 北京 --dry --report tools/out/beijing_tracks_report.json`
   → 看「轨道条数 / 点数 / 里程 / spans 数」和「平均垂距」。
2. **结构层**：`python tools/route_planner.py 深圳 福田口岸 双拥街` → 23 站 / 28.7 km / 58.9 分（1.3.0 起）；
   `python tools/unify_maps.py --check` → 全绿（北京有 37 条「站坐标离轨道 >400 m」提示，不阻断）。
3. **测试层**：`./gradlew :app:testFullDebugUnitTest` → 104 项，0 失败（2 项无 key skip）；
   `LineGeometryTest` 钉住「polyline 字符串 / 对象 / 写回再解析」。
4. **渲染层（不用装 APK）**：`tools/preview` 支持 URL 参数，配合无头浏览器截图：
   ```bash
   powershell -ExecutionPolicy Bypass -File tools/preview/start_preview.ps1 -NoBrowser -Port 8731
   msedge --headless=new --disable-gpu --hide-scrollbars --window-size=1400,1000 \
          --virtual-time-budget=22000 \
          --screenshot=tools/out/shot.png \
          "http://127.0.0.1:8731/tools/preview/index.html?city=%E5%8C%97%E4%BA%AC&zoom=2.6&lon=116.45&lat=40.03"
   ```
   `?city=北京&future=1&zoom=2.6&lon=…&lat=…` 可切城市/未来模式/缩放中心。
5. **真机/模拟器（必须）**：`LineMapView`（线路详情概览图）只有装 APK 才能看。
   ⚠️ 应用内 `files/maps/` 副本**优先于** assets：旧的北京 JSON 不会自动刷新，
   要先 `adb shell run-as com.rabbitc.subway rm 'files/maps/北京地铁.json'`，
   再去「选择地图」点一次「[内置] 北京地铁.json」，让 DataLoader 重新拷贝。
6. **两端城市**：上海/广州/深圳/合肥没有 `geometry`，改完 `map.js` 必须确认它们显示正常（走回退逻辑）。

### 13.10 与既有文档的关系

- `doc/07-手绘几何-layout-扩展方案.md` —— 手绘几何（waypoints）的既有方案，
  本次是它的**替代路径**（实测路网优先），不是推翻；`doc/07` 的铁律
  「语义层不得改」「一个坐标系只用一套」依然适用。
- `tools/out/OSM对照修正方案.md` —— 完整的数据对照报告（含 66 个 GCJ-02 站的表）。
- §4.1 双时间轴、§4.2 未开通站、§4.3 里程、§4.4 时间 —— **本次没有触碰这四节的语义**，
  `geometry` 是纯几何层，加它不违反任何一条。

### 13.11 未来模式线网 + 每线平台坐标（2026-12-04 补）

**未来线在 OSM 里不是 route relation，是带线路名的 `railway=construction` way。**
`osm_tracks.py` 的 `CONSTRUCTION_ALIASES` 把线 id 映射到 way 名：
B22 `北京地铁22号线` / B28 `北京地铁28号线` / M101 `北京地铁M101线` /
B1 `北京地铁1号线支线` / B3 `北京地铁3号线` / DXJ `北京地铁大兴机场线北延`。
施工 way 没有成员顺序，用 `link_chains(gap=1.2 km)` 按端点贪心缝合；有施工线位的线，
未来方向也生成 spans（规划站坐标，投影阈值放宽到 1.5 km）。

**没有施工 way 的延伸段借别的线的实测线位**（`BORROW_RELATIONS`，只给未来方向用）：
新 18 号线西段借老 13 号线（`1667375/1667376`），新 13 号线西段借 18 号线一期
（`20010805/20010820`）；车公庄—西直门谁都没有，用 `FUTURE_CONNECTORS` 补一段，
终点要**投影到借来的轨道上**（西直门站坐标离 13 号线 240 m，直接连站坐标会和
后面的轨道切片差一截，拼出尖角）。

**站坐标与平台坐标**（用户口径：站点要落在线上、同一站在各线可以有不同坐标）：

- 不再把轨道顶点吸到站坐标（会产生泪滴/尖角）；反过来把站点投影到本线轨道，
  写 `stations[].platform_coords = {"B13": [lon, lat]}`（北京 160 站 / 194 条）。
- 只属于一条线的站把 `lon/lat` 直接挪到轨道上（北京 53 处）；多线共站保留主坐标，
  各线靠 `platform_coords` 显示自己的站台。
- **平台坐标不要写进 `stations[].lines[]`**：MetroGraph 一旦 lines 非空就不再按方向
  补全，一条 StationLine 只能带一组 start/end，反向方向的换乘边会丢。
- `map.js` 读 `platform_coords`（兼容 `lines[].platform_coord`）；Java 侧
  `Station.platformCoords` + `DirectionInfoActivity` 按选中线路覆盖站点坐标。

**渲染注意**：有 geometry 但缺 span 的段（环线闭合、OSM 缺段）一律画直线，
不要回落 Hermite —— 2 号线环线闭合段套平均切向量会甩出一个小套环。
正反方向站序互为镜像时只画一个（`map.js` 的 `isMirrorStationSeq`、
`LineMapView` 的 `drawnShapes`）。

**当前覆盖**：北京 34 条线有 geometry（22 号线 80.2 km、28 号线 8.6 km、18 号线
19.8 + 借线、13 号线 40.3 + 借 18、1 号线支线 20.3、3 号线 20.2、大兴机场线 42.0
含丽泽段）。M101 只有 1.6 km / 3 段碎片、怀兴和京雄 R1 只有几百米，均跳过。

**上海（2026-12-04 写回）**：29 条线全部有 geometry，33 条轨道 / 1498 个 span /
14700 个顶点。要点：

- OSM 导出（`G:/上海地铁~江苏地铁.json`）只有 488 个带名车站要素，3 号线 29 个
  stop 里只有 11 个能吸到名字 → relation 匹配全挂。`relation_stops()` 加了
  **App 站坐标兜底命名**（`app_grid`，只取名字、坐标仍用 OSM stop），匹配率
  从 12/29 提到 29/29。
- 10 号线是 Y 形（虹桥/航中路两支共用 35 km 干线），旧的 `dedupe_chains` 按
  「90% 采样点在对方 150 m 内」把支线当重影删了 → 航中路支线整段没有轨道。
  现在补判据：候选链还有 >1.5 km 不属于对方的部分就保留（`unique_km`）。
- 施工线位（19/20/21/22/23 号线、13 号线西/东延伸、15 号线南延、12 号线）常把
  **上下行两条隧道各画一套**，`link_chains` 会接成 A→B→A' 的往返 84 km 假链
  （22 号线崇明线实测）。`split_roundtrip()` 在离起点最远处切开，再交给 dedupe。
- 松江有轨电车 SJT1/SJT2 全线是 GCJ-02 坐标（东偏约 480 m），
  `tools/fix_tram_coords.py` 按 OSM 同名车站节点回算（41 站，靠 GCJ 反算判据，
  不碰本来就是 WGS 的站），之后再跑 `osm_tracks --apply`。
- 剩余 5 段 span 缺在**未建成延伸段**：15 号线南延 2 段（环城北路坐标离施工线位
  1.79 km，未强改）、市域机场线 T3/上海东站 2 段、21 号线 T3 1 段、20 号线东延
  4 段。渲染端按 Hermite 平滑接过去，站坐标不动；等 OSM 补线位或后续做 T2 尾端插值。

**深圳（2026-12-04 写回）**：27 条线有 geometry，28 条轨道 / 1364 个 span /
12816 个顶点（966 KB → 2.3 MB）。**6 条城际（SS/SSJQ/SD/SD2/SH/ZZ）按 `SKIP_LINES`
跳过**，继续走 `waypoints`；坪山云巴 OSM 里没有任何 relation/way，保持无 geometry。
要点：

- **OSM 导出把东莞线也标成 `network=深圳地铁`**（东莞 1/2 号线两条 relation），
  但 `NET` 只写了「深圳地铁」→ 东莞线全部匹配不上。`NET["深圳"]` 补
  `东莞轨道交通`、`深圳有轨电车`，DG1/DG2 才有 geometry。
- **一条线的两个方向在终点处各断成「主线 + 末端一小段」**（7 号线深大丽湖 2.65 km、
  9 号线文锦 3.9 km），断口 0.35~0.6 km。原来先跨 relation 去重、再 link，
  末端小段会被当重影删掉，剩下两条半截主线拼不成 29 km 的线（57.8 km / 2 条轨道）。
  改成**先在单个 relation 内部 link、再跨 relation 去重**。
- **`dedupe_chains` 的新判据要和「方向局部偏移」区分开**：深圳 7 号线上行线有
  4.5 km 偏离下行线，`unique_km > 1.5` 会把同一条线的反方向也保留。补
  `_far_end()`：只有候选链**有个端点离对方 >500 m**（真分叉的终点）才保留；
  两个端点都贴着走廊的是同线双方向，按重影删掉。
- **施工线位两个坑**：① 15 号线是**闭合环**（两条 32 km 的上下行隧道首尾重合），
  先 `simplify_chain` 展开环线、`dedupe` 去重，再决定切不切往返；`construction_chains(closed_loop=True)`
  对 `is_loop` 线不切，否则会得到 15.4 + 16.1 km 两个半环。② 19 号线两段
  （9.58 + 5.32 km）在折角处相接，`_same_corridor` 原来只要接口附近有点重合就
  判定 Y 形分叉、拒绝缝合；现在要**重合长度 ≥1.5 km** 才算共走廊，续接能接上。
- **站名 GCJ-02**：龙华有轨电车 LH 有 12 个站东偏 555~608 m（清湖、松江体育中心这类
  本来就是 WGS）。`tools/fix_tram_coords.py --city 深圳` 按 OSM 同名车站节点回算，
  之后再跑 `osm_tracks --apply`。**别整条线无脑套 `gcj2wgs()`**。
- 剩余缺 span 都在**未建成延伸段**：10 号线东延 6 段、11 号线北延 1 段、
  6 支线北延 1 段、22 号线 1 段（鹭湖—鹭湖北）、27 号线北段 3 段。渲染端走 Hermite。

**广州（2026-12-04 写回）**：27 条线有 geometry（含佛山 2/3/4/11 号线），32 条轨道 /
1374 个 span / 14916 个顶点（609 KB → 2.1 MB）。6 条城际 + 28 号线按 `SKIP_LINES` 跳过，
26 号线（规划）OSM 无任何线位，保持无 geometry。要点：

- **佛山线路是 `network=佛山地铁`**（F2/F3/F4/F11），`NET["广州"]` 补上才匹配；
  F4/F11 是规划/在建线，只有 `railway=construction` way，另外配 `CONSTRUCTION_ALIASES`。
- **城际里有 `geometry: "polyline"`**（广州东环城际 `DH`）：它是折线模式标记，
  不是 track 对象。`SKIP_LINES` 必须把城际和 28 号线都列上，否则会被误建/覆盖。
  （芳白城际 FB、广花城际 GH 已按用户要求整条删除，见 §12 AV。）
- **Y 形与分段线天然是多条轨道**：3 号线（主线+天河客运站支线）2 条、8 号线
  （既有+北延+东延）2 条、14 号线（主线+知识城支线）2 条、22 号线（既有段+两段北延）
  3 条——它们在首末站相接，span 各取一段，渲染连续，**不是重影，别再去重**。
- **11 号线是环线**（`is_loop`，赤沙/龙潭首尾闭合），闭合段 span 里程差接近整圈，
  由 `map.js` 的 `trackSlicePoints` 走短边，不要按 16.9 倍假绕行处理。
- **12 号线现在分段运营**（东段 大学城南—二沙岛、西段 广州体育馆—浔峰岗），
  OSM relation 也是两段；未来方向靠施工线位补齐，中间未建段留空。
- **有轨电车 GCJ-02**：海珠 THZ1（7 站）、黄埔 THP1（10 站）、THP2（5 站）东偏
  439~660 m。`tools/fix_tram_coords.py --city 广州` 回算 24 站后再跑 `osm_tracks --apply`。
- 已知缺 span 都在未建成段：10 号线东延 6 段（杨箕东—天河客运站）、14 号线二期
  1 段（乐嘉路—广州火车站）、18 号线南延中山段 8 段、24 号线 2 段、THP1 1 段。

---

## 14. 尾端插值规则（2026-12-04，合肥 3 号线馆驿 / S1 寿县段）

**场景**：OSM relation 只覆盖到某个站，后面的延伸/规划站没有轨道数据
（合肥 3 号线南延的馆驿、S1 的寿县段、北京 S2 的北京北—南口）。

**数据规则**

1. 先确认这段有没有真实线位：`osm_tracks.py --city X --lines LX --dry`
   - 有覆盖 → `--apply --fix-stations` 重建 geometry，站坐标会顺带落线；
   - 没覆盖（7 号线、M101、S7）→ 整条 `dashed: true`，不要硬编 geometry。
2. 真实线位缺最后一小段时，单独建模拟轨道（`T2`）：
   - 起点 = 最后一个有 span 的站（如 `省儿童医院新区`），终点 = 延伸站（`馆驿`）；
   - 用 Hermite 生成 **≥25 个采样点**，不要 2~3 点折线（渲染端按折线直连，点少就是折角）；
   - 起点切线取「主轨道末端最后两个有效点的方向」，终点切线取「起点→终点」；
   - 插值在**经纬度（度）**里做，切线长度也用度。写成 `tx * D_km * 0.6`
     会生成 39 km 的爆炸曲线（本次踩过）。
3. 补 `spans`（双向各一条）、按曲线长度更新该站对 `next`，末端站 `next=None`；
   暂缓站标 `status: "pending"`（馆驿 2023-12-26 南延开通时暂缓，
   坐标 31.6806N 117.1534E）。
4. 主轨道若伸出末站（T1 到 46.04 km、站投影 45.79 km），裁到站投影点并把
   span 的 km 夹到新长度，否则站点外会留一截竖线。
5. 渲染兜底：`map.js` 的 `pairSamplesFor` 对有 geometry 但缺 span 的站对，
   普通线用「上一段方向」为切线的 Hermite 采样；环线仍走直线（防首尾套泪滴）。

**验证闭环**：截图看连接处是否光滑；`route_planner.py X A B` 确认可达；
`unify_maps --check` + `assembleFullDebug` + 单测三件套。
