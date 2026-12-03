# AGENTS.md

> 给在本仓库工作的 AI Agent / 协作者的执行手册。规则、口径、坑位保留细节；变更历史压成表（完整叙述见 git 历史与本文件旧版本）。
>
> **想知道「这个项目是怎么运转的」而不只是「该怎么改」，先看 `doc/` 知识库**：`doc/00-索引.md` 是入口（架构、数据流、算法、界面、工具链、接手清单共 7 篇）。

## 1. 项目与当前阶段

- 包名 `com.rabbitc.subway`，Android 地铁浏览与路径规划 App，是 Metro Editor 的**纯消费端**（只读地图数据，不做编辑）。
- minSdk 31 / target 35 / AGP 8.8.0 / Java 11 + 少量 Kotlin（实测页）。Gradle 一个模块 `:app`，两个 flavor：`full` / `lite`（lite 已停用出包，见 §7）。
- 内置北上广深四城地图（`assets/map/`），字段结构由 `tools/unify_maps.py` 统一（幂等）。
- 进度：QQ 风格 UI 全量重构完成（2026-11-29 起）→ 四城数据统一 + 双时间轴 + 竖屏锁定（2026-12-01）→ 当前阶段为口径打磨与实测页流程优化。

## 2. 硬规则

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

## 3. UI 规范

**配色**（只做浅色，不跟随系统深色）：主色 `#12B7F5` / 深蓝 `#0096D6` / 浅蓝容器 `#E1F4FF` / 标题栏 `#EAF5FC` / 页面底 `#F5F6F8` / 卡片 `#FFFFFF` / 主文字 `#1A1A1A` / 次文字 `#8A8A8A` / 分割线 `#ECECEC` / 危险 `#E24B4A`。

**间距**（`values/dimens.xml`）：页面边距 12dp、卡片 padding 12/14/10、卡片间距 10dp、标题栏 56dp、列表行 44dp、抽屉行 50dp、按钮 40/44dp、卡片圆角 12–16dp；无描边、无阴影。

**结构**：底部三栏（查询 / 地图 / 城市详情，66dp，仅顶层显示）；抽屉从右侧滑出，顶部资料卡（头像+名称+编辑）→ 功能列表（城市详情、站点信息、选择地图、站点打卡、通勤距离、收藏管理、站点探测器、覆盖与打卡预览、地图编辑与实测、历史行程）→ 底部（设置、关于）；标题栏为纯色浅蓝块、无渐变，二级页左返回箭头 + 居中标题。

**组件**：统一用 `QqCard / QqCardTitle / QqSectionTitle / QqChipButton(.Primary/.Secondary) / QqFieldLabel / QqFieldValue / QqTileRow / QqTile / QqSummaryTile(Label|Value) / QqMiniTag / QqRowTitle`；共享 drawable `bg_rounded_card / bg_search_bar / bg_summary_tile / bg_tag_pill / bg_tip_bubble / bg_card_gray`。

## 4. 数据与展示口径（最容易改错的地方）

- **双时间轴**：`is_future`（未来才开通）与 `is_future_removed`（现在有、未来撤销）互斥。现在模式只认非 `is_future`，未来模式只认非 `is_future_removed`；影响建图、里程、方向胶囊、线路标签、地图图例、`map.js` 渲染，改一处必须六处对齐。
- **现在模式不预览未来**：线路详情不出现「开往 X」胶囊，概览图只画运营段、全部线路本色（`LineMapView` 已删灰色叠加）。整条线都还没开通的规划线路（北京 22、广州 24、佛山 4/11）在列表为空时兜底展示规划方向，避免空白页。
- **线路标签按时间轴重算**：「分段运营 / 有交路」一律用 `utils/LineTagUtils`（`visibleDirections` / `isSegmented` / `hasShortTurn`），**不要直读** `DataCache.lineSegmentedMap`（那只是「现在」口径）。广州 12 号线现在分段、未来贯通；广州 3 号线现在有交路、未来支线撤销后归零。
- **里程**：`NetworkMileage`。只有方向声明 `via_directions`（借道共轨）才跨线合并同一区间，否则等价「同线同站对取 max 后逐线相加」——核对数字必须按这个口径。
- **运营时间**：线路专属记录优先，`line_id` 为空的全局记录兜底且排最后。**发车间隔**用「与运营时段区间重叠」过滤，不能用「完全落在时段内」。
- **拥挤度**：规则按方向键 `线路|起点|终点` 匹配，JSON 里写方向 `id`（如 `B1_0`），由 `buildDirectionIdMap` 映射；星期统一 3 字母小写，比较走 `DayOfWeekUtils`（兼容 `Monday`）。缺规则方向按同线对向继承，低客流专线（机场/磁浮/浦江/22/24 号线）不编造系数。
- **特殊票价**：数据统一写 `price.specialLines`，解析层对根级 `special_line_rules` 保留回退（`applyRootSpecialLineRules`）。
- **虚拟换乘有两套机制，别混用**：同名站出站换乘写 `transfers[]` 的 `type:"OUT"` 条目（如上海火车站 1↔3/4、木樨地 1↔16、湖贝 2↔5、深圳福田口岸 4↔10）；**异名站对**写 `virtual_transfers[]`（广州建设六马路↔淘金、北京复兴门↔太平桥、深圳岗厦↔岗厦北、黄埔电车「地铁香雪↔香雪」等）。虚拟换乘只统计当前模式下 `mainDirs` 实际经过的站点，否则每条线都会挂别人的虚拟换乘。上海官方 5 个虚拟换乘站（2026-12 口径：上海火车站/南京西路/虹桥2号航站楼/长清路/曹杨路）全部是同名站，全走 OUT。注意本项目把虚拟换乘一律按**两段独立计费**处理，与官方「30 分钟内连续计费」不同；同名站对（琶洲 8↔11、五羊邨 5↔10、湖贝等）在数据里已合并为同一站对象，无法表达成 virtual_transfers。
- **有轨电车（2026-12-02 新增 8 条）**：北京 XJ 西郊线（6 站）/YT1 亦庄T1（14 站+老观里暂缓）、上海 SJT1/SJT2 松江电车（T2 是环线，`is_loop`、B2 式双方向）、广州 THZ1 海珠（会展西 2025-05 起飞站、2026-07 预计恢复，历史里有 close/open）/THP1/THP2 黄埔、深圳 LH 龙华（Y 形主线+支线 4 方向）。全部 `special:true` 走 `specialLines` 扁平票价（松江/海珠/黄埔/龙华 2 元，西郊线/亦庄T1 3 元起 + ≥6km 4 元分段），无拥挤度规则（按 1.0 平峰），不走实测校准——**电车距离是 wiki 逐站里程或高德坐标直线 ×1.05 估算**，未经实测不要拿去对比里程口径。`open_times` 缺 LH/SJT（回退全局）。电车↔地铁换乘：同名站（巴沟、荣昌东街、松江体育中心、清湖、广州塔、万胜围）用 OUT 条目，异名站（地铁香雪/市民广场/地铁水西/地铁长平↔对应地铁站、新澜↔观澜）用 virtual_transfers。电车线路色是近似值（官方未公示或未确认），待校准。
- **运行/换乘时间校准**：`run_time_seconds` 与换乘 `time` 都遵循「基准 × 系数现算」（`base_*` + `*_calibration_factor`），用 `tools/calibrate_city.py` 维护，**禁止手改最终值**；实测段系数恒 1.0 不得覆盖。详见 `doc/03 §5`。
- **换乘标签也按时间轴**：线路详情的换乘胶囊与**站点信息页的「所属线路 / 换乘线路」**都用 `LineTagUtils.visibleLineIdsByStation()`（`servesStation()` 判定），该线路在当前模式下必须真的停靠本站才显示。否则广州 10 号线现在只到杨箕东、石牌桥却挂着「10号线」；未来 3 号线支线撤销后，石牌桥又反过来挂着「3号线」。索引按 `FutureMode` 快照缓存，模式变了自动重建。⚠️ 沪京穗三城 `stations[].lines` 是空数组（只有深圳填了），所以站点信息页的「所属线路」不能只读 `stationLineStatusMap`，必须以可见方向索引为主、状态表只用来取 operating/pending。
- **未开通站**：状态判断用 `StationUtils.isUnavailableStatus()`（只认原始 pending/closed，不受未来模式影响）；实测目标过滤用 `MetroV2.closedStations()`（兼容全局 `stations[].lines[].status`）。两种表达：**北京模式**（部分开通线含未开通站，如 B1 福寿岭、合肥 S1 的寿县段/新桥T1/五里墩）＝方向写全序站 + `stations[].lines[]` 标 `{id,start,end,status:"pending"}`——现在模式起终点禁行、`buildDirectionDisplay`/`effectiveDirectionTerminal` 自动把「开往 X」回退到最后一个非暂缓站、未来模式放行；history 侧配 `station_status deferred`（历史地图画空心圆车过不停、check_cities 终态通过）。**整线未开通**（北京 22、广州 24 等）用 `is_future` 方向。⚠️ 合肥 L6「市博物馆」曾只靠 history deferred、`stations[].lines` 为空导致现在模式仍可规划到，2026-12-02 已补 pending 条目——新增暂缓站两处都要写。
- **上海 13 号线西/东延伸（2026-12-02 新增，pending 模式）**：西延伸金运路→诸光路 5 站（纪翟路/芳乐路/季乐路/运乐路/诸光路，终点换乘 17 号线国家会展中心）、东延伸张江路→丹桂路 2 站（高科中路/丹桂路）。方向写全序站 + `stations[].lines` pending + history `station_status deferred`（2026-06-30 档）；dirKey 起终点更新为诸光路/丹桂路，「开往 X」自动回退金运路/张江路。距离直线 ×1.05 保留 2 位（S13 既有口径），西 9.92km / 东 3.91km。诸光路用道路锚点（NECC 旁，无在建 POI）。注入脚本 `tools/history/inject_sh_13_ext.py`（幂等：检查 dirKey 现状）。
- **深圳 15/22 号线（2026-12-02 新增，整线未来）**：仿北京 B22 模板（direction 全 `is_future`、无 history ops、canon 挂方向 id）。15 号线是**首条环线**：草绿 Pantone 376C ≈ #94C83D、32.21km/24 站（起止听海），用 B2 环线模式（松江 T2 同款：全环站表双方向、末站 next=闭合缺口、`is_loop:true`）；22 号线一期柠檬黄 Pantone 107C ≈ #FCD425、34.2km/21 站（上沙→黎光，2026-10 官方站名示意为准：红荔西/北环中学/横岭/油松/鹭湖北）。高德在建 POI 为主，红荔西/鹭湖北插值、北环中学/横岭用地面锚点；既有换乘站 12 座（坪洲/洪浪北/上沙/香梅北/民乐/民治/松元厦/铁路公园/四海/深大南/西丽高铁站/流塘）沿用既有坐标。SZ13 南延三站（潮汐公园/歌剧院/东角头）此前已按 pending+deferred 建好，无需再动。注入脚本 `tools/history/inject_sz_15_22.py`（幂等）。
- **深圳 10 号线东延 / 11 号线北延 / 6 号线支线北延（2026-12-03 新增，延伸段未来）**：三条都是既有线延伸，仿 SZ13 南延用「开通 2 方向 + `is_future` 未来 2 方向」表达（方向 id `_2`/`_3`），`stations[].lines` 标 `{id,start,end,status:"pending"}`，黄阁坑补 10↔16 换乘 `type:"PENDING"`。10 号线东延 6 站（双拥街→黄阁坑 9.8km 官宣，4 期口径站名龙平西路/龙平东路/油柑埔/官井头/大运城邦，2024 凤岗规划别名宏盈/沙岭/油甘埔写进 `otherNames`）；11 号线北延 1 站长安汽车站（深圳段 0.8km 无站，跨茅洲河到东莞接 3 号线）；6 号线支线北延 1 站梅塘（接东莞 1 号线，4.25km）。**坐标不再走「高德在建 POI」**（额度用光），改用免费无需 key 的 OSM：官方 `api.openstreetmap.org/api/0.6/map?bbox=` 按小块下载（单块 5 万节点上限，超了报 400）缓存到 `tools/out/osm/`（`tools/osm_fetch.py`，已 gitignore，约 47MB 可随时删），解析求交点用 `tools/osm_geom.py`、走廊里程剖面用 `tools/corridor_profile.py`；Overpass 只作补充且大 bbox 必超时、`nominatim` 在本机被 403。10 号线东延全部落在「东莞段沿龙平路敷设」的走廊上：宏盈路口/凤岗汽车客运站（龙平东路 137 号）/龙平路南岸村段（距天安深创谷约 1.0km）/官井头村委公交站/大运城邦公交站，站距 1.2~2.4km 均匀；`next` 用大圆距离（未乘 1.05，6 段合计 9.55km 对官宣 9.8km）。⚠️ 梅塘纬度 22.845 超出底图 bbox 上界 22.8198，未来模式该站落在无底图的空白处，重出底图时要放开 bbox。脚本 `tools/fix_sz_ext_future.py`（幂等，含断言）+ `tools/fill_ext_run_times.py`（未来方向被 `compute_run_times.py` 跳过，先复制一份把 `is_future` 临时翻成 false 再跑模型回填）。
- **合肥 S1 线（2026-12-02 新增）**：市域线 47.5km/14 站，2026-11-19 开通省中医院西区→新桥2号航站楼（10 站），寿县炎刘/寿县经开区/新桥1号航站楼（约 2028）/五里墩（约 2027）为 pending 未开通站。标志色「明茶褐」取近似 #9E8368（官方未发色号）；maxspeed 120、4B 编组；票价走全网里程计价（无 specialLines）；距离用高德 S1 站点 POI 直线（合计 47.6 ≈ 官方 47.5，寿县两未开通站取镇区/产业园锚点）；`open_times` 合肥全城为空，S1 不单独记。换乘：合肥西站↔3号线、五里墩↔2号线均为同名既有站，无需 virtual_transfers。注入脚本 `tools/history/inject_hf_s1.py`（幂等：S1 已存在即退出）。

## 5. 已知坑位（都踩过）

- **负 margin 被忽略**：通栏标题栏靠「父容器 padding=0 + 子元素 12dp margin」，不要写 `layout_marginStart="-12dp"`。
- `QqTile` / `QqSummaryTile` 自带 `0dp + weight=1`，只能放在水平行容器；`QqTileWide` 必须 `match_parent` 且不带 weight。
- `QqChipButton` 默认也是 `0dp + weight=1`，塞进「输入框 + 按钮」行要显式覆盖成 `wrap_content` / `weight=0`。
- `fitsSystemWindows` 必须放**根容器**，只放在内部 ScrollView 会让标题栏被状态栏遮挡。
- 状态栏色带（`StatusBarBackdrop`）**不能**在 `onActivityCreated` 里加：`setContentView` 会 `removeAllViews()` 把它清掉，只能在 `onActivityResumed`。
- `values-night/themes.xml` 里同名 style 是**整体替换**不是合并，覆盖时必须 `parent` 指回完整定义的 `Base.Theme.Subway`。
- `android:exported="false"` 的二级页不能用 `am start -n` 启动（SecurityException），验证要走抽屉导航。
- `ic_note` 是非零填充路径，小尺寸会渲染成实心方块，要用 `ic_clipboard` 这类轮廓图标。
- 换图标后启动器仍显示旧图：`am force-stop` 不够，需 `pm clear com.google.android.apps.nexuslauncher` 清缓存；真正生效的是 `mipmap-anydpi-v26/ic_launcher.xml` + `@mipmap/ic_launcher_foreground`，不是 `drawable/ic_launcher_foreground.xml`（模板残留）。
- 应用内地图副本 `files/maps/` 优先于 `assets/map/`，改数据后要同步推送设备副本才看得到新字段。
- `map.js` 站点过滤条件必须是「没有任何方向引用」（`dirKeys.length > 0`），因为 `getCoord()` 会用 `stationData.find()` 兜底，过滤过头会让线路断线。
- 地图共线/贯通不再画黄色叠加层，只有 `via_directions` 声明的真实借道用橙色细虚线标出。
- 方向站序里「终点站前一站」的 `next` 不能为空：`computeEdgeCost` 取不到距离会禁行，导致 A→B 可走、B→A 绕远（深圳 6 号线溪头→松岗、通新岭→科学馆曾踩过）。`MetroGraph.fillMissingReverseDistances()` 会从反方向兜底，`tools/unify_maps.py` 也会在有运行时间或反方向有距离时直接报错；数据侧仍应保持 `next` 完整。未开放站补距离时还要把 `stations[].lines` 标 `pending`（如北京福寿岭），否则当前模式会误开放。

## 6. 界面清单（现状，27 个 Activity）

| 分组 | 页面 | 内容要点（不可删减） |
|:---|:---|:---|
| 顶层 | 查询 `MainActivity` | 起终点+交换、策略两行（最短时间/最少换乘/更多选项）、收藏、附近站点、结果统计+建议+导航、分段路线 |
| 顶层 | 地图 `MapViewActivity` | 地图+长按选点、重置路线/路线详情（悬浮 Tip）、线路图例（长按看详情） |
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

## 7. 构建与验证

```bash
JAVA_HOME="C:/Program Files/Android/Android Studio/jbr" ./gradlew.bat assembleFullDebug -x lint
JAVA_HOME="C:/Program Files/Android/Android Studio/jbr" ./gradlew.bat assembleLiteDebug -x lint
```

- **lite flavor 已停用（2026-12-02）**：装机与日常验证一律用 `assembleFullDebug`，不要再用 `assembleLiteDebug` 出包。lite 的 flavor 代码（`show_editor_entries`、`build.gradle.kts` 里的 flavor 定义）**保留不删**——`AppDrawer`/`MainActivity` 等仍引用 `R.bool.show_editor_entries`，删了会编译失败；只是不再出 lite 安装包。将来若彻底删除，先把引用清理掉再动 flavor。

- 本机 `JAVA_HOME` 指向无效 JDK 时必须显式覆盖（指 jbr 根目录，不是 `bin`）。
- adb（Git Bash）：所有命令加 `MSYS_NO_PATHCONV=1`，否则 `/sdcard/x.png` 会被转成 Windows 路径；临时文件放 `tools/out/` 再 push（`/tmp` 不是真实路径）。
- 模拟器 1080×2400，按 480 宽的截图坐标点按要 ×2.25；时区是 GMT，验证拥挤度/发车间隔要用 `adb shell date 11301820` 之类调时间。
- 改动后至少跑：`assembleFullDebug` + 装机 → 进入对应页面截图/dump 核对；纯口径改动建议把两种模式（现在/未来）都过一遍。
- 截图与 dump 落在 `tools/out/`（已 gitignore），UI dump 定位控件用 `uiautomator dump` + 正则取 `bounds`。
- 站点资料链接由 `tools/add_station_links.py` 维护：百度百科走卡片接口、中文维基走 MediaWiki API 并校验城市，写入 `stations[].link`；`--check` 校验失效链接，`--cached-only` 可离线复用缓存。百度词条页直连对脚本返回 403，不要用 HTTP 状态码判活。

## 8. 变更记录（压缩，完整叙述见 git 历史）

| 日期 | 批次 | 内容 |
|:---|:---|:---|
| 11-29~30 | 重构 | 新增 `dimens.xml`；`styles.xml` 补齐 QQ 组件；35 个布局归一化（卡片/标题栏/抽屉行） |
| 11-30 | P | 线路详情起终点行改可拖动悬浮 Tip，修标题栏下白边 |
| 11-30 | Q | 地图页重置/路线详情收进悬浮 Tip；顺带修 `path_stations` 导致的路径详情崩溃 |
| 11-30 | R | 线路名与所属城市：空串 city 回退 `keyCity` |
| 11-30 | S | `RouteSession` 跨页会话同步；线路详情选点后地图自动高亮；线路名加城市前缀 |
| 12-01 | H | 标题栏直角、记录后自动停表、取消夜间模式、设置页改名 |
| 12-01 | I~O | 方向示意背景线路+换乘点、标签排版、搜索框居中、底栏动画与按压、路线详情统一、站点列表去分割线 |
| 12-01 | A | 线路详情拆 8 张卡 + 2 列瓷片 + 紧凑站点行 |
| 12-01 | C-1/C-2 | 地图/选择地图/收藏管理/分段记录/审核/覆盖预览重做；`R` 显式 import |
| 12-01 | D/E | 代码生成视图收敛到 XML，硬编码色收敛到色板；覆盖预览改独立 Activity |
| 12-01 | 未来模式 | 新增 `FutureMode`，`MetroGraph` 按开关建图，`MainActivity` 快照重建 |
| 12-01 | F/G | 状态栏同色带 `StatusBarBackdrop`、底栏去胶囊、表格与文案收尾、间距与关于页 |
| 12-01 | T/U | 应用图标换地铁蓝 → 兔子地铁风格（自适应图标） |
| 12-01 | V | 真机闪退修复：头像 `content://` URI 失效 → 改存 `filesDir` |
| 12-01 | W | 地图切换栈清理、历史页去动画、线路状态提示、共线/贯通处理、新增 `is_future_removed` |
| 12-01 | X | 城市详情改悬浮球；README 截图精简为 3 张 |
| 12-01 | Y | 内置地图精简为四城 + 数据统一（`unify_maps.py`）+ README 重写 + `.gitignore` 完善；修四个「数据到位却不生效」的 bug |
| 12-01 | Z | 圆形头像、未来模式去掉灰色叠加、虚拟换乘按本线过滤、强制竖屏、`LineTagUtils` 标签按时间轴重算 |
| 12-01 | AA | 实测页「下一段」自动保存本段 + 清零并自动开跑 |
| 12-01 | AB | 底栏第三格换城市详情、历史行程降为二级页并分页 20 条、换乘提示去图标、查询结果改 LinearLayout 容器（修高度少算一行）、广州补两对虚拟换乘、新增运行/换乘时间幂等校准工具 `tools/calibrate_city.py`、新增 `doc/` 知识库 |
| 12-02 | AC | 历史地图上线（抽屉入口 + 历史四城数据，见 doc/09）；地图页/城市详情页右滑抽屉（抽屉抽成 `include_drawer_panel` + `AppDrawer`）；`StartEndBar` 标题居中修对称占位；住处配置移入设置页、通勤页只填公司地址；地图页 ＋/− 缩放按钮删除 |
| 12-02 | AD | 换乘列表自动识别补全（线路预览图换乘点 + 路线详情站点行，`LineTagUtils` 索引口径）；悬浮 Tip 球换少女粉（#FFD9E8 底 + #F06292 图标）；设置页滚动条 + API Key 密码框；抽屉「选择地图」提首、删「关于作者」行；新增 `tools/route_planner.py`（规划算法 Python 全链路复刻 CLI，实测对齐 App）；**lite flavor 停用出包**（代码保留，见 §7） |
| 12-02 | AE | 四城历史核查修正（广州/合肥时间轴、上海逐线核查、北京通州站）；**新增 8 条有轨电车**（京 XJ/YT1、沪 SJT1/SJT2、穗 THZ1/THP1/THP2、深 LH，见 §4）+ 109 站（高德批量地理编码 `tools/geo_amap.py` + `tools/history/inject_trams.py`）；虚拟换乘补齐双机制（北京 2 对、深圳 4 对 + OUT 4 条、广州 OUT 4 条、上海曹杨路 OUT 4 条）；`unify_maps.py` 透传 `history`/`basemap` 并把四城 JSON 归一为 indent=2 |
| 12-02 | AF | **合肥 S1 线上线**（47.5km/14 站，市域 120km/h 4B，见 §4）：2026-11-19 开通省中医院西区→新桥2号航站楼 10 站，寿县段/T1/五里墩 pending（北京福寿岭模式 + history deferred，`tools/history/inject_hf_s1.py`）；顺带修 L6「市博物馆」现在模式可规划到的漏洞（补 `stations[].lines` pending） |
| 12-02 | AG | **深圳 15 号线（首条环线，B2 模式）+ 22 号线一期**整线未来注入（`tools/history/inject_sz_15_22.py`，见 §4）；北京 28 号线/M101 整线未来注入见 AF 同日；gen_events 补 XJ/YT1 对账日期 |
| 12-02 | AH | 上海 13 号线西延伸（5 站）+ 东延伸（2 站）pending 注入（`tools/history/inject_sh_13_ext.py`，见 §4） |
| 12-03 | AI | 深圳 20 号线口径修正：机场北之后的 11 站不算开通，拆成 5 站开通方向 + 16 站 `is_future` 全线（`tools/fix_sz20_open_status.py`，幂等 + 结构断言）；出 v1.0.5 |
| 12-03 | AJ | 深圳 13 号线南延修正（开通到深圳湾口岸 27 站 / 未来 30 站到东角头，西丽高铁站 `status:"pending"` 过站不停，`tools/fix_sz13_open_status.py`）；**深圳 10 号线东延 + 11 号线北延 + 6 号线支线北延**三条延伸段坐标与未来方向（`tools/fix_sz_ext_future.py`，坐标改用 OSM 免费源，见 §4） |

## 9. 待清理

- `GraphicsViewUtils.isColorBright`、`ic_moon` 已无调用点，可删。
- `DataCache.lineSegmentedMap` 暂无消费方（标签已改用 `LineTagUtils`），保留作「现在口径」数据源。
- 主界面 `MainActivity`（约 1750 行）暂不重构（用户确认不再大改），后续动它只做最小改动。
