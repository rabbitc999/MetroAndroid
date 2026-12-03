# AGENTS.md

> 给接手这个仓库的 AI / 协作者。
>
> - **想「改对东西」→ 读本文件**；想「搞懂系统怎么运转」→ 读 `doc/`（`doc/00-索引.md` 是入口，共 10 篇：6 篇知识库 + 3 篇方案）。
> - 本文只写**判断依据和踩过的坑**，不重复 `doc/` 里的架构叙述。变更细节看 git 历史，本文末尾只留压缩表。
> - 当前版本 **1.0.6**（`versionCode 237`），远端 `master` 与本地一致。

---

## 0. 接手第一天（照做）

```bash
export JAVA_HOME="/c/Program Files/Java/jdk-22"      # 本机可用；官方文档写的 jbr 路径也可用
./gradlew assembleFullDebug --console=plain          # 约 40 秒
adb install -r app/build/outputs/apk/full/debug/app-full-debug.apk
```

1. 装机后点开主界面，右上角右滑出抽屉 → 「设置」→ 打开**未来模式**，回地图看一遍。这个 App 有一条贯穿全代码的双时间轴，不打开未来模式等于只看了一半。
2. 改数据前先跑一次 `python tools/route_planner.py 深圳 福田口岸 双拥街`，确认你手上有基线（应输出 23 站 / 27.8 km / 58.9 分）。
3. 改完数据**必须**重新构建：`assets/` 里的 JSON 是打进 APK 的，改文件不重建看不出变化（`doc/05` 第一条）。

---

## 1. 项目是什么

- 包名 `com.rabbitc.subway`，Android 地铁浏览与路径规划 App，是 Metro Editor 的**纯消费端**：只读地图数据，不做编辑。
- `minSdk 31 / target 35 / AGP 8.8.0 / Java 11 + 少量 Kotlin`，单模块 `:app`，三个 flavor：`full`（五城数据 + 离线底图 + OCR，约 80 MB）/ `lite`（去 OCR，约 37 MB）/ `tiny`（再去底图，约 13 MB）。底图瓦片放 `src/tiles`，只有 full/lite 当资源目录，tiny 天然不带。
- 内置**五城**：北京 / 上海 / 广州 / 深圳 / 合肥（`assets/map/*.json`）。README 里「四城」是加合肥之前的旧说法，别被带偏。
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

### 4.5 票价
数据统一写 `price.specialLines`；解析层对根级 `special_line_rules` 保留回退（`applyRootSpecialLineRules`）。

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

### 4.9 电车与规划线的既有口径
- **8 条有轨电车**（京 XJ 西郊线/YT1 亦庄T1、沪 SJT1/SJT2 松江、穗 THZ1 海珠/THP1/THP2 黄埔、深 LH 龙华）：全部 `special:true` 走 `specialLines` 扁平票价（松江/海珠/黄埔/龙华 2 元，西郊线/亦庄T1 3 元起 + ≥6km 4 元分段），无拥挤度规则（按 1.0 平峰），不走实测校准。**距离是 wiki 逐站里程或高德坐标直线 ×1.05 估算**，未经实测不要拿去比里程。`open_times` 缺 LH/SJT（回退全局）。SJT2 是环线（`is_loop`、B2 式双方向）。线路色是近似值，待校准。
- **深圳 15 号线**是首条环线：草绿 Pantone 376C ≈ `#94C83D`、32.21km/24 站（起止听海），B2 环线模式（全环站表双方向、末站 next=闭合缺口、`is_loop:true`）。
- **深圳 22 号线一期**：柠檬黄 Pantone 107C ≈ `#FCD425`、34.2km/21 站（上沙→黎光）。
- 规划线一律**仿北京 B22 模板**：direction 全 `is_future`、无 history ops、`history.canon` 挂方向 id。

### 4.10 `history` 是脚本生成的，别手改
- **北京**：`tools/history/北京.events.csv` 人工维护 → `apply_history.py` 校验/排序/写入 `history`（只写 `ops` + `lines` + `canon`，快照不落盘，运行时由 `map.js` 的 `derive(date)` 推导）。
- **其余四城**：`build_city_history.py <城市>` 抓维基各线路条目的车站开通日期表生成；人工修正写 `<城市>.overrides.csv`（列 `line,station,date`），**重跑脚本时优先生效**。`--check` 只校验不写盘。
- 配套：`gen_events.py`（事件对账）、`verify_history.py`（终态验证）。
- 所以遇到「历史时间轴不对」，先查 csv/overrides，别直接改 JSON 里的 `history`——下次重跑就没了。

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
4. **不要用的**：Overpass 大 bbox 必超时（三个镜像都试过）；`nominatim` 在本机返回 403。

> 反面教材：加合肥 S1 时用高德 POI 直线，加深圳 15/22 时用高德 POI + 插值。高德额度现在没了，**新数据一律走 OSM**，历史数据的口径别反过来当成标准。

---

## 7. 已知坑位（都踩过）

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
- adb（Git Bash）所有命令加 `MSYS_NO_PATHCONV=1`，否则 `/sdcard/x.png` 会被转成 Windows 路径；临时文件放 `tools/out/` 再 push（`/tmp` 不是真实路径）。
- 模拟器 1080×2400，按 480 宽的截图坐标点按要 ×2.25；时区是 GMT，验证拥挤度/发车间隔要 `adb shell date 11301820` 之类调时间。
- **`.gitignore` 里有 `*.bak`，但 `.bak` 照样会被打进 APK**（`assets/` 全目录打包）。2026-12-03 已删掉 `assets/map/` 下三个 `.json.bak`（1.3 MB），以后备份放 `tools/out/`。
- 站点 `lines[]` 里的 `id` 是**线 id**（`SZ16`），方向记录里是**方向 id**（`SZ16_0`）。用前者去匹配方向表会得到 936 条假阳性。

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
./gradlew assembleFullRelease assembleLiteRelease assembleTinyRelease
```
- **不要再用 `assembleLiteDebug` 做日常验证**（lite 已于 2026-12-02 停止出包）。lite 的 flavor 代码**保留不删**——`AppDrawer`/`MainActivity` 仍引用 `R.bool.show_editor_entries`，删了会编译失败。但 **release 三包仍然都要发**（1.0.5/1.0.6 都是 full+lite+tiny）。
- 纯口径改动建议把**两种模式都过一遍**；截图/dump 落 `tools/out/`（已 gitignore），`uiautomator dump` + 正则取 `bounds` 定位控件。
- 站点资料链接由 `tools/add_station_links.py` 维护（百度百科走卡片接口、维基走 MediaWiki API 并校验城市）：`--check` 校验失效、`--cached-only` 离线复用缓存。百度词条页直连返回 403，不要用 HTTP 状态码判活。

### 发版
版本号在 `app/build.gradle.kts` 的 `defaultConfig`（`versionCode` 加一、`versionName` 改三位）。三包命名 `MetroAndroid-<版本>-<flavor>.apk`，tag 用 `v<版本>`。

**本机没有 `gh` CLI**，用 `tools/release.py`——它从 Git 凭据管理器取 token 调 REST API：
```bash
python tools/release.py --tag v1.0.7 --name "v1.0.7 一句话" --notes-file tools/out/notes.md --dry-run
python tools/release.py --tag v1.0.7 --name "v1.0.7 一句话" --notes-file tools/out/notes.md
```
`--dry-run` 会校验凭据、APK 是否齐、versionName 与 tag 是否对得上，不创建任何东西。正文写清楚「改了什么口径」而不是「改了哪个文件」。release 用的是本机 debug keystore（换电脑发版要把 `~/.android/debug.keystore` 带走）。

---

## 10. 待清理与已知遗留

- **梅塘站落在底图范围外**：`basemap.bbox` 上界 22.8198，梅塘纬度 22.845，未来模式该站背景是空白。修法是把 bbox 放开后重出瓦片，但 2026-12 试过一版重出的瓦片**与现有覆盖范围/观感对不上**（212 块 vs 218 块、197 块哈希全不同），没敢替换。要动就单独开一版，先对比观感。
- `GraphicsViewUtils.isColorBright`、`ic_moon` 已无调用点，可删。
- `DataCache.lineSegmentedMap` 暂无消费方（标签已改用 `LineTagUtils`），保留作「现在口径」数据源。
- `MainActivity` 约 1750 行，用户确认不再大改，后续只做最小改动。
- README 里「四城/五城」口径不一，统一为五城（北上广深 + 合肥）。

---

## 11. 变更记录（压缩，完整叙述见 git 历史）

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
