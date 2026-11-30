# AGENTS.md

## 当前阶段

- UI 方案预览文件：`exports/2026-11-29/ui_mockup/qq_style_ui_plan.html`
- 2026-11-29 起按本文件方案完成全部界面重构，并经模拟器逐页截图验证。
- 2026-11-30 第一轮「间距与结构对齐」已分批完成（见下节），full/lite 双版本构建通过、模拟器逐页截图闭环。

## 实现约定（重要）

- 界面全部用 XML 布局定义，Java/Kotlin 只做逻辑绑定。
- Material3 主题下 `<Button>` 会被 inflate 成 MaterialButton，**必须用 `app:backgroundTint`**，`android:backgroundTint` 会被忽略（styles.xml 中同理用无命名空间的 `<item name="backgroundTint">`）。
- 颜色一律引用 `colors.xml` 的 QQ 色板（qq_blue / qq_blue_soft / qq_danger / qq_line / qq_field 等），布局与 drawable 中禁止硬编码色值。
- 语义色：主操作（保存/查询/计算）= qq_blue + 白字；次级操作（拍照/GPS/导出）= qq_blue_soft + qq_blue_dark 字；危险操作（删除/清空）= qq_danger。
- 列表行的「修改 / 删除」为**文字按钮**（蓝字 / 红字 + selectableItemBackgroundBorderless），不再是实心按钮；对应代码绑定用 `TextView` 而非 `Button`。
- 历史行程统计为**胶囊 mini-tag**（bg_tag_pill：软蓝底、深蓝字、11sp）。
- 查询结果与通勤计算结果为 **2×2 label+value 瓷片**（bg_summary_tile：qq_field 底、12dp 圆角、灰色小标签 + 加粗值，首个值用 qq_blue_dark 强调）。
- 备注 / 小作文文本块底色用 qq_field（bg 10dp 圆角），与设计稿 block-text 一致。
- 打卡导出为 Markdown（`CheckInMarkdownExporter` → `getExternalFilesDir(null)/Download`）。

## 间距与组件规范（对齐设计稿 v2，2026-11-30）

- 页面：灰色底 qq_page_bg，左右边距 12dp；二级页头部为浅蓝色块 `bg_head_bar`（返回 + 居中标题 20sp 粗体 qq_text + 右侧动作或占位）。
- 卡片：白底 `bg_rounded_card`，padding 12/14/10（上/左右/下），卡片间距 10dp。
- 区块标题：16sp 粗体 qq_text（QqSectionTitle），下边距 10dp。
- 搜索条：44dp 高、`bg_search_bar`（field 底、14dp 圆角）、hint muted。
- field-line：label（muted 14sp）左 + value（14sp）右，两端对齐；需拆分文本时，Java 里 setText 只设值不带「标签：」前缀（站点信息页、城市详情页已按此改造）。
- 全局组件样式已入 styles.xml：`QqCard / QqSectionTitle / QqChipButton(.Primary) / QqWideButton(.Secondary) / QqFieldLabel / QqFieldValue / QqRowTitle / QqRowSub / QqRowTime / QqMiniTag / QqSummaryTile(Label|Value)`。
- 共享 drawable：`bg_search_bar / bg_swap / bg_row_icon / bg_row_icon_drawer / bg_block_text / bg_summary_tile / bg_tag_pill`。
- 主界面点击左上角头像可开关右侧菜单（toggleMenu）。
- ⚠️ `QqSummaryTile` 自带 `layout_width=0dp + weight=1`，只能放在水平行容器中；单独放在垂直容器会被撑满整列高度。

## 2026-12-01 批次 AA：实测页「下一段」自动保存 + 自动开跑（已完成）

- 需求：「点击下一段时，先自动保存该段计时（除非保存过了），再切换下一段、清空计时并自动开始计时」。原来点「下一段」只是换测量对象，用户还得自己点「记录本段」再点「开始计时」，漏点就丢段。
- `MetroV2ViewModel.selectNextAndStart(selected)`（新）：①`canMark() && currentLapMillis() > 0` 时先 `markLap()` 把本段记进分段记录（`markLap()` 内部会 `clearTiming()` 停表归零；已经记过或一秒没跑就跳过，不会出现 0 秒记录）；②`target.value = selected` 切段；③`clearTiming()` + `Timing(started = elapsedRealtime(), offset = lastLapMillis)` 立刻重开表——`offset` 用最后一条记录的累计时间，保证整场实测的时间轴不倒退。返回是否顺手保存了上一段。
- `MetroV2Activity`：`下一段` 弹窗的 `setItems` 回调改调 `selectNextAndStart()`，并按返回值 Toast「已保存上一段，计时已开始」/「已切换到下一段，计时已开始」。⚠️ 这个 Activity 里没有 `snackbar()` 辅助方法（`activateCopy()` 里是局部变量），只能用 `Toast`。
- 手动「区间 / 换乘」与站点探测器选目标仍走 `selectAndStart()`：只保证「选完就有表在跑」，不会替用户记录上一段（那种场景用户是在中途改目标，自动记账有风险）。
- 验证：`assembleLiteDebug` / `assembleFullDebug` 均通过；用户在本机实测「下一段自动保存 + 自动开跑」流程无问题（2026-12-01 确认）。

## 2026-12-01 批次 Z：圆形头像 / 未来模式去灰 / 虚拟换乘按本线过滤 / 强制竖屏 / 标签按时间轴重算（已完成）

- 用户三点反馈：①头像要显示成正圆（截图里是方形）；②开未来模式后线路概览图不该再叠灰色，应显示线路本色；③广州 22 号线详情里出现了「建设六马路 ↔ 淘金（5分钟）」，这两个站都不在 22 号线上，应该忽略。
- ① 头像：`ImageView` 只能显示方形图。`styles.xml` 新增 `ShapeAppearanceOverlay.Circle`（`cornerFamily=rounded` + `cornerSize=50%`），三处头像改成 `com.google.android.material.imageview.ShapeableImageView` 并挂该 overlay：`activity_main.xml` 的 `imgTitleAvatar`(40dp) / `imgDrawerAvatar`(44dp)、`activity_edit_profile.xml` 的 `imgEditAvatar`(88dp)。Material 1.10.0 已引入，无需加依赖；`ShapeableImageView` 是 `ImageView` 子类，Activity 里的 `ImageView` 字段与 `setImageBitmap()` 调用不用改，用户自选头像的 Bitmap 一样会被裁成圆。⚠️ 不要用 `android:background` + `clipToOutline` 的老写法，`ShapeableImageView` 会自己裁剪 drawable，不依赖 outline。
- ② 未来模式去灰：`LineMapView.drawLines()` 原来无条件给 `dir.isFuture` 的方向叠一层 `qq_muted`，未来模式下整条线变灰，和「未来方向也算当前线网」的口径矛盾。改为 `if (dir.isFuture && !FutureMode.isEnabled())`，与 `buildContext()` 里「未来线路在未来模式关闭时不画」的判断对齐。现在模式下灰线区分保留（选「规划·开往 X」方向时概览图仍是灰线），未来模式下显示线路本色。
- ③ 虚拟换乘：`DirectionInfoActivity` 计算「虚拟换乘」瓷片时，把 `cache.getDirStations()` 里**全网络所有方向**的站点都塞进 `lineStations`，于是任何一条虚拟换乘都会挂在每条线路上。改为只收本线方向（`dirKey.startsWith(selectedLineId + "|")`）；`dirStations` 的键由 `GraphKeyUtils.makeDirKey()` 生成，就是 `线路ID|起点|终点`，前缀过滤成立。数据侧核对：`virtual_transfers` 只有一条（建设六马路 ↔ 淘金），建设六马路属 G13（未来方向）/G12，淘金属 G5，22 号线站点集不含二者。
- 模拟器复验（lite 包，1080×2400）：标题栏 / 抽屉 / 编辑资料三处头像像素测量均为 231×231 正圆（逐行宽度 76→231→0，上下对称）；未来模式开启时广州 22 号线、13 号线概览图为线路本色（22 号线棕 `#8B4513`、13 号线橄榄），「虚拟换乘」22 号线显示「无」、13 号线仍显示「建设六马路 ↔ 淘金 (5分钟)」；把 `app_settings.xml` 的 `future_mode` 改 false 重启后，选「规划 · 开往 新沙」方向概览图恢复灰线，确认原行为未被破坏（测完已恢复 true）。⚠️ 模拟器是 1080 宽，截图看 480 宽时坐标要 ×2.25 再 `input tap`，否则会点到相邻行（本次就误点成 24 号线）。
- `assembleLiteDebug` / `assembleFullDebug` 均通过。截图 `tools/out/z1_main_avatar.png`、`z2_drawer_avatar.png`、`z3_edit_profile.png`、`zc_line22_bottom.png`（22 号线虚拟换乘「无」+ 本色线）、`zg_line13_overview.png`（13 号线本色 + 虚拟换乘）、`zi_future_gray.png`（现在模式灰线回归）。
- 追加（同一轮后续，模拟器复验通过）：**现在模式彻底不出现未来方向**。①`DirectionInfoActivity.filterDirections()` 与 `chipDirs` 构建都加了 `if (dir.isFuture && !futureMode) continue;`——现在模式下线路详情不再出现「规划 · 开往 X」胶囊，总览列表里的「规划建设线路」段也随之消失（广州 13 号线现在就两个胶囊：开往 新沙 / 开往 天河公园）。②`LineMapView` 删掉 `futureLinePaint` 与灰色叠加分支，概览图只画当前运营线段、全部线路本色——原来给未来方向叠灰的「预览」方案整体取消（`buildContext()` 里那条「未来线路在未来模式关闭时不画」的跳过逻辑保留）。③整条线都还是规划的线路（北京 22 号线、广州 24 号线、佛山 4/11 号线）在现在模式下按定义没有运营方向，`filterDirections` 加兜底：`raw` 为空时退回规划方向，避免详情页整页空白；这类线路在地图页图例里本来就不显示。④虚拟换乘统计从「缓存里本线路所有方向的站点」改为「`mainDirs` 里实际展示的方向的站点」，于是现在模式下广州 13 号线的「建设六马路 ↔ 淘金」跟着未来方向一起消失，未来模式下正常显示——和屏幕上画出来的线段严格对齐。
- 追加：**全应用强制竖屏**。`AndroidManifest.xml` 的 27 个 `<activity>` 全部加 `android:screenOrientation="portrait"`（`<application>` 不支持该属性，只能逐个写；新增 Activity 必须记得加）。模拟器验证：把系统 `user_rotation` 设为 1（横屏）、`accelerometer_rotation` 设为 0 后启动应用，`dumpsys window` 仍是 `mDisplayRotation=ROTATION_0`、`w411dp h914dp port`，截图为 1080×2400 竖屏且排版无变形（`tools/out/zr_landscape_test.png`），测完已把模拟器旋转设置还原。
- 追加：**「分段运营 / 有交路」改为按当前时间轴重算**（用户指出广州 3 号线未来模式不该有「有交路」、12 号线不该有「分段运营」）。根因：数据层 `DataParser.isLineSegmented()` 只拿「非未来方向」算连通分量并缓存成 `lineSegmentedMap`，`DirectionInfoActivity.setupTagsAndLink()` 与 `LegendBuilder` 直接读缓存；「有交路」则是遍历 `lineInfo.direction` 时只跳过 `is_future`、没跳过 `is_future_removed`，于是未来模式下 3 号线仍把已撤销的 20 站支线（G3_1/G3_3）当成小交路。新增 `utils/LineTagUtils`：`visibleDirections()` 按模式剔除（现在模式去 `is_future`，未来模式去 `is_future_removed`，快车方向一律剔除），`isSegmented()` 用可见方向的相邻站边重跑 BFS 连通分量（环线补闭合边），`shortTurnStationSets()` / `hasShortTurn()` 统计站点数少于最长方向的可见方向。线路详情页的标签、`tvShortTurnCount` 小交路瓷片、地图图例 `LegendBuilder` 三处统一改用它；`DataCache.lineSegmentedMap` 保留原口径（现在模式语义）但不再用于标签。⚠️ `lineSegmentedMap` 现在没有消费方了，后续要判分段必须以 `LineTagUtils` 为准，不要再直读缓存。
- 模拟器复验（现状 → 未来）：广州 12 号线现在模式标签「含规划建设 + 分段运营」（G12_0~G12_3 是两段不连通的 9 站线段）→ 未来模式只剩「含规划建设」（G12_7/G12_8 贯通 25 站）；广州 3 号线现在模式「有交路」+ 小交路数量「1 条」→ 未来模式标签区为空、小交路数量「无」（方向只剩 29 站贯通线）。`assembleLiteDebug` / `assembleFullDebug` 均通过。



## 2026-12-01 批次 Y：内置地图精简为四城 + 格式与数据统一 + 文档整理（已完成）

- 用户四点要求：①Android 内置只保留北上广深；②四城 JSON 格式统一并补齐公司、运营时间、拥挤度等数据；③重写 README 并把开发者文档并进去后删掉；④完善 .gitignore，排除不必要的文件夹。
- ① 删除 `assets/map/` 下 成都/杭州/合肥/南京/武汉/西安 六份 JSON。代码里没有硬编码城市名（地图列表是扫 assets 得到的），删完不影响运行。
- ② 新增 `tools/unify_maps.py`（幂等，重复执行 md5 不变）：根级 25 个键四城同序；`operation_params` 补齐 5 项；`price` 统一 8 键；`transfer_types` 按本城实际 type 生成；`operator_companies` 补齐（京 4 家：北京地铁运营/京港地铁/京投轨道运营/京城地铁；沪 7 家：第一~第四运营 + 磁浮 + 申凯 + 上海域铁；穗 2 家：广州地铁/佛山地铁；深 2 家），含官网与热线；`open_times` 逐线首末班（北上广原本是 0 条）；`headway_rules` / `crowd_rules` 统一成 `{id, periods[]}` 嵌套结构（深圳 62/60 条扁平记录折叠成 16/32 条）；`days` 统一 3 字母小写；根级 `special_line_rules` 并入 `price.specialLines`；深圳补 `direction.id`（原数据方向无 id，拥挤度用「线路|起点|终点」索引）；四城 direction 字段集一致（含 `express_stops`）。
- ② 拥挤度缺口：缺规则的方向按「同线对向继承」补齐（京 12、沪 4、穗 12 个方向）；整条线都没规则的机场线/磁浮线/浦江线/22 号线/24 号线保持无规则，运行时按 1.0 平峰。⚠️ 不要给这些低客流专线编造拥挤系数。
- ③ 顺带修掉四个「数据到位却不生效」的旧 bug：
  - `TimeCalculator.getDayOfWeekString` 返回 `"Monday"`，而京沪穗数据写 `"mon"`，`days.contains()` 永远为假 —— 三城拥挤度和行车间隔一直按默认值（1.0 / 120 秒）算。新增 `utils/DayOfWeekUtils`（统一取前 3 字母比较，`mon` 与 `Monday` 都兼容），`TimeCalculator` 与 `DirectionInfoActivity` 共用。
  - `DirectionInfoActivity` 遍历 `open_times` 命中即 `break`，`line_id` 为 null 的全局记录排前面会把线路专属时间盖掉 → 改为「线路记录优先，其次全局兜底」。
  - `DataParser.parsePrice` 只读 `price.specialLines`；根级 `special_line_rules` 虽然被 Gson 解析进 `MetroData` 却从不进缓存，首都机场线 25 元、磁浮线 50 元这类特殊票价完全不生效。新增 `applyRootSpecialLineRules()` 做回退。
  - 发车间隔规则用「完全落在运营时段内」过滤：磁浮线首班 06:45 而间隔规则从 06:00 开始，被整条丢掉，界面显示「无数据」→ 改为区间重叠判断。
- 城市详情页两处排版：运营公司标签被长文本挤成 0 宽（原 label 带 weight、value 用 wrap_content）→ label `wrap_content`、value `0dp + weight=1`；特殊线路表同一线路多条规则各占一行（北京大兴机场线出现 3 行）→ 按线路合并，显示全程票价或最高附加费。
- 验证：四城城市详情（里程、公司、特殊票价）、北京房山线与上海磁浮线线路详情（运营时间、发车间隔、拥挤度）逐项截图核对。⚠️ 模拟器时区是 GMT，19:35 查拥挤度会正确显示「无数据」，把时间调到 18:20 才落在晚高峰（1.50×）。数据完整性核对：站点数/换乘数/方向序列与改动前完全一致（455/416/465/354 站，53/144/88/200 条换乘）。`assembleFullDebug`、`assembleLiteDebug` 均通过。截图 `tools/out/unify_*.png`。
- ③ README 重写：合并开发者文档的架构、分包职责、数据流、路径规划、编码约定与扩展指南，修正原文过期信息（包名写成 `com.embed2026`、6 个城市、以 `.bmetro` 为主、Android 8.0、8 个 Activity 等）；新增「内置地图」表与「约定与口径」两节；`MetroView 开发者文档.md` 已删除。
- ④ `.gitignore` 重写（原文件注释是 GBK 乱码）：补 `.android-debug-artifacts/`、`exports/`、`tools/out/`、`__pycache__/`、`node_modules/` 等；并把 `.android-debug-artifacts`（36 个）、`.idea`（11 个）、`tools/android_debug_mcp/__pycache__` 从索引里摘掉。`git ls-files -i -c` 确认没有已跟踪文件被新规则误伤。

## 2026-12-01 批次 X：城市详情页起终点改悬浮球 + README 截图精简（已完成）

- 用户要求「城市详情界面如果有路线，也是显示悬浮窗」：城市详情页原来在标题栏下面常驻一行起终点（`StartEndBar` 的 `selectionRow`），现在和线路详情页（批次 P）统一，改成右下角可拖动的悬浮 Tip 球。
- `activity_city_info.xml`：根节点由 `ScrollView` 换成 `FrameLayout`（`fitsSystemWindows` 与底色提到根节点），内部仍是原来的 `ScrollView`；末尾追加 `DragTipView`（40dp、`bg_tip_bubble`、`layout_gravity="top|end"`、`marginTop=64dp`、`marginEnd=12dp`、`alpha=0.88`、默认 `gone`），与 `activity_direction_info.xml` 完全一致。`StartEndBar` 保留（只有返回箭头 + 「城市详情」标题，起终点行不再写值所以自动隐藏）。
- `CityInfoActivity`：新增 `DragTipView tipBubble`；`updateStartEndDisplay()` 从「往 StartEndBar 写两组站名」改成「起点或终点任一非空 → `VISIBLE`，都为空 → `GONE`」；新增 `showStartEndTip()`，点击 Toast「起点 → 终点 / 起点：X / 终点：Y / 尚未设置起终点」；`openStationLineDetailActivity()` 不再从控件读站点（那一行已不显示，控件里永远是「未选择」），改读本页字段 `startStation` / `endStation`。⚠️ 字段来源仍是 `MainActivity` 打开本页时按输入框非空与否写入的 extras，所以「输入框为空但会话里还留着上次路线」时不会误报有路线。
- 模拟器复验：国贸→东门（1 号线，0.6 km / 12 分 / 2 元）后进城市详情，右上角浮出小球，点击 Toast「国贸 → 东门」，可拖到页面中部（`input swipe` 后位置跟随）；把起终点清空再进本页，小球不出现（`gone`），标题栏下面也没有空的起终点行。`assembleFullDebug` / `assembleLiteDebug` 均通过。截图 `tools/out/city_4.png`（有路线）、`city_5.png`（Toast）、`city_6.png`（拖动后）、`city_16.png`（无路线，无小球）。
- README 截图按用户要求「仅有一些重要的截图即可」精简为 3 张一行（路线查询 / 路线详情 / 线路地图），放在「## 截图」用 HTML 表格 `<img width="230">` 排一行；`image/` 下 6 张过期图（`main_view.jpg`、`line_view.jpg`、`path_view.jpg`、3 张 `Screenshot_2026-06-*`）已删，换成 `query.png` / `route_detail.png` / `map.png`（由模拟器 lite 包实拍）。旧图仍在 Git 历史里，需要回滚可 `git checkout` 取回。

## 2026-12-01 批次 W：地图切换、历史页动画与线路状态提示（已完成）

- 用户本轮反馈 6 点：①选择地图单击后直接切换并回主界面；②历史行程卡片回主界面不要动画；③站点列表不要显示当前线路自身；④深圳 2/8 共线不显示，删除城市判断逻辑；⑤广州 11 号线「广州火车站」未开通，计时区间需合并；⑥线路详情里未开通线路加提示卡、不可换乘线路用下划线+灰底。
- ① `MapManageActivity` 单击地图项改为 `DataLoader.loadMapByName()` → `RouteSession.clearRoute()` → `FLAG_ACTIVITY_CLEAR_TOP|SINGLE_TOP` 启动 `MainActivity` 并 `finish()`；长按仍用于选择并弹出重命名/删除菜单，导出提示与卡片文案同步改为「长按选中 / 单击切换」。`MainActivity.onResume` 检测到 JSON 变化会重建线路图。
- ② `TripHistoryActivity` 卡片回传后 `startActivity()` / `finish()` 都调用 `overridePendingTransition(0, 0)`，从底部 tab 进入时等同于页签切换，不再走 Activity 默认转场动画；有调用方的 `setResult` 分支也 suppression。
- ③ `DirectionInfoActivity.attachTransferInfo()` 过滤 `lid.equals(selectedLineId)`，站点列表只展示其他线路，深圳 2/8 贯通这类「另一条线」仍保留。
- ④ `map.js` 删除 `if (city === '上海')` 城市特判及 `serviceSegments(directions, city)` 的 city 参数，改为通用识别线路名含 `/` /「共线」/「贯通」的共享线路；恢复共线/贯通叠加层（琥珀色粗虚线 / 橙色细虚线）。数据字段保留原文用于识别，界面展示名去掉「共线」「贯通」字样，深圳显示为「2号线/8号线」。
- ⑤ 广州地铁数据把「广州火车站」在 `G11` 上标为 `pending`，路径图自动跳过该站，广州火车站→梓元岗不会走 11 号线直达。`MetroV2ViewModel.targets(RUN)` 跳过未开通站点作为端点，并把被未开通站隔开的相邻可测站合并为一个计时区间（梓元岗 + 未开通广州火车站 + 流花 →「梓元岗 → 流花」）。
- ⑥ 参考 Git 历史版本恢复站点状态卡：当前站状态为 pending/closed 时在站点行追加红色「未开通」卡；不可换乘标签改为灰底 + 下划线（历史版本是灰底 + 删除线），同时兼容当前站点自身不可换乘的情况。`assembleFullDebug` 与 `assembleLiteDebug` 均通过。
- 追加修正：展示名统一去掉「共线」「贯通」字样（`TextMatchUtils.cleanLineDisplayName` / `map.js cleanLineDisplayName`），原始 `line.name` 仍用于共线识别；深圳 2/8 显示为「2号线/8号线」。
- 追加修正：`DirectionInfoActivity.effectiveDirectionTerminal()` 与 `MetroGraph.buildDirectionDisplay()` 都从方向末端向前找最后一个可运营站；深圳 13 号线显示「开往 深圳湾口岸」而不是「开往 东角头」。`MetroGraph` 同时修正反向方向从 `endIdx` 开始搜索，而不是固定从列表末尾开始。
- 真机验证：选择地图页单击「广州地铁.json」后栈顶立即回到 `MainActivity` ✓；深圳地图图例正常显示共线线路 ✓；通过抽屉切换到深圳/广州均留在主界面 ✓。验证中途真机 ADB 连接断开，历史行程动画、未开通卡和不可换乘下划线的最终视觉复核未完成；代码已按上述口径落地并能编译。
- 追加修正（模拟器复验通过）：`item_station_line.xml` 的 `llStatus` 默认 `gone`，原代码只 `addView()` 没改回 `visible`，导致「未开通」标签被父容器隐藏；现在每次复用行先清空并 `GONE`，命中 pending/closed 时再 `VISIBLE`。深圳 13 号线前三站已显示红色「未开通」卡。
- 追加修正（模拟器复验通过）：方向终点回退不能调用受未来模式影响的 `isClosed()` / `isFutureStation()`，否则未来模式开启时 `pending` 会被当成可通行，`开往` 仍显示数据终点。新增 `StationUtils.isUnavailableStatus()` 仅按原始 pending/closed 判断，`DirectionInfoActivity.effectiveDirectionTerminal()` 与 `MetroGraph.buildDirectionDisplay()` 均改用它；深圳 13 号线现在显示「开往 深圳湾口岸」。未来模式只影响路径规划，不改变实际运营终点展示。
- 追加修正（模拟器复验通过）：线路测量也要排除未开通区间。原 `MetroV2ViewModel.targets(RUN)` 只查方向站点对象的 `lines/status`，但深圳/广州地图把状态写在全局 `stations[].lines[].status`，因此过滤从未命中。新增 `MetroV2.closedStations(root)` 建立「线路ID → 未开通站名」索引；RUN 目标同时兼容全局状态、方向站点 `status`、内嵌 `lines[].status`。未开通站不再作为端点，被隔开的相邻可测站合并成一个目标（石鼓 + 西丽高铁站(pending) + 高新北 →「石鼓 → 高新北」），连续尾部未开通站不生成目标（深圳湾口岸之后的潮汐公园/歌剧院/东角头全部消失）。测量分组终点也改为最后一个可运营站（`开往 深圳湾口岸`），线路展示名统一清掉「共线」「贯通」。
- 追加修正（模拟器复验通过）：抽屉「选择地图」不再先弹城市列表对话框，改为直接启动 `MapManageActivity`；地图页右上网格入口原本就直跳该 Activity。
- 追加修正（模拟器复验通过）：线路详情的方向胶囊不再按逆序/同站集去重。`DirectionInfoActivity` 的总览列表仍用 `filterDirections()` 去重，避免重复展示整批站点；方向选择和每个方向的站点列表改用未去重的 `chipDirs`（仅过滤快车），因此深圳 1 号线同时显示「开往 罗湖」「开往 机场东」，20 号线同时显示「开往 机场北」「开往 会展城」。
- 追加修正（模拟器复验通过）：修复「从地图页选择地图后回主界面再点地图仍显示旧图」。根因是底栏切换会 `finish()` 当前顶层页，从地图页进「选择地图」时任务栈里残留旧 `MapViewActivity`；原 `switchMapAndReturnMain()` 用 `CLEAR_TOP|SINGLE_TOP` 回主界面时 MainActivity 早已被 finish、并不在栈中，只会新建一个压在旧地图页之上，之后点「地图」时 `BottomNavHelper` 又用 `CLEAR_TOP|SINGLE_TOP` 复用旧实例，只走 onResume 不走 onDataReady，于是仍显示上一张城市地图（先点「查询」会清掉旧页，所以才要绕一圈）。两层修复：`MapManageActivity.switchMapAndReturnMain()` 改用 `NEW_TASK|CLEAR_TASK|NO_ANIMATION` 清空任务栈，保证只剩全新 MainActivity；`MapViewActivity` 新增 `mapJsonSnapshot`，`onResume()` 比对 `DataCache.getJsonData()`，发现变化则 `rebuildAfterMapSwitch()` 清掉旧高亮/起终点/路径后原地重建，作为防御层覆盖任何残留复用。模拟器按用户路径复现：地图页 → 右上网格 → 北京地铁 → 主界面直接点「地图」，图例立即显示「1号线/八通线」「4号线/大兴线」等北京线路（截图 `238_map_switch_beijing.png`），任务栈仅一个 MapViewActivity 实例；Full/Lite Debug 构建均通过。
- 追加修正（模拟器复验通过）：抽屉里的「高德 API Key」入口改名为「系统设置」，图标由钥匙 `ic_key` 换成齿轮 `ic_settings`，并从原位置（站点探测器之后）移到抽屉滚动列表最后（「关于作者」之后）。保留 `amapKeyBtn` 的 id 与点击绑定，仍跳转 `SettingActivity`（内含 API Key + 未来模式）。截图 `239_drawer_system_setting.png`。
- 追加修正（模拟器复验通过）：新增方向标记 `is_future_removed`，表示「该方向当前仍在运营、但未来会被撤销/拆除」，与 `is_future`（未来才开通）对称。广州 3 号线支线（天河客运站方向）的 `G3_1`（海傍→天河客运站）和 `G3_3`（天河客运站→海傍）在 `广州地铁.json` 中加 `"is_future_removed": true`。①数据层：`Direction` 新增 `isFutureRemoved` 字段（`@SerializedName("is_future_removed")`）。②规划层面：`MetroGraph.parseLines()` 在未来模式开启时跳过该方向（`dir.isFutureRemoved && FutureMode.isEnabled()`），因为未来模式下这条支线已不存在，不参与路径规划建图。③界面标识：`DirectionInfoActivity` 顶部标签增加「含将撤销方向」，方向胶囊/当前方向显示「将撤销 · 开往 X」前缀。模拟器复验：广州 3 号线详情顶部显示「含将撤销方向」，方向胶囊显示「将撤销 · 开往 天河客运站」「将撤销 · 开往 海傍」（截图 `240_line3_future_removed.png`）。注意测试时内部副本 `files/maps/广州地铁.json` 优先于 assets，需同步更新设备副本才能看到新键。
- 追加修正（模拟器复验通过）：`map.js` 支持「现在模式 / 未来模式」双模式渲染，未来模式显示未来的图像、现在模式显示现在的图像。①`map.js` 新增全局 `futureMode`（由 `loadDataFromAndroid(json, mode)` 的第二参数 `'future'`/`'now'` 注入）与统一可见性判断 `isDirectionVisible(dir)`：`is_future` 方向仅未来模式显示、`is_future_removed` 方向仅现在模式显示，其余方向恒显示；`rawDirections` 每条带 `visible` 标记。②该标记贯穿 `serviceSegments`、`activeStationSet`（在营站点集合）、`stationData.isFutureOnly`（只属于不可见方向的站点不绘制）、`pathData`（线路绘制）与 `mergedLines`（图例合并），保证图例与地图一致。③`SubwayMapView.JS_INJECT_DATA` 增加模式参数，`injectData()` 按 `FutureMode.isEnabled()` 传 `'future'`/`'now'`；`MapViewActivity` 新增 `mapFutureModeSnapshot`，`onResume()` 检测到模式切换则重新 `loadDataAndBuildGraph()` 注入并重绘（建图本身也受未来模式影响）。模拟器复验：现在模式 `241_map_now_mode.png`、未来模式 `242_map_future_mode.png`，两图线路区域存在明显差异（规划线路在未来模式绘出）；Full/Lite Debug 构建通过。
- 追加修正（模拟器复验通过）：线路详情的双模式展示口径对齐。①删除「含将撤销方向」标签（现在模式不再显示该标签，未来模式撤销方向已隐藏，也不需要）；方向胶囊去掉「将撤销 · 」前缀，现在模式下方向正常显示为「开往 天河客运站」「开往 海傍」。②未来模式下 `chipDirs` 与 `filterDirections()` 均排除 `is_future_removed` 方向（广州 3 号线支线在天河客运站方向消失），同时保留 `is_future` 方向并以「规划 · 开往 X」显示未来线路（广州 8 号线实测出现「规划 · 开往 滘心/江府/莲花/万胜围」）。③未来模式下站点行不再显示红色「未开通」标签，`transferEnable` 强制为 true、`isClosed` 恒为 false，换乘标签全部恢复彩色可点、不再有灰底 + 下划线，点击也不再提示「该换乘暂缓开通」。现在模式保持原样（未开通标签、不可换乘灰底下划线仍显示）。模拟器复验：现在模式 `243_now_mode_line3.png`（3 号线无「含将撤销方向」标签、方向正常显示「开往 天河客运站」）、`247_now_mode_line11.png`（广州 11 号线广州火车站仍显示红色「未开通」，换乘标签灰底+下划线，确认现在模式未回退）；未来模式 `244_future_mode_line3.png`（撤销方向消失）、`245_future_mode_stations.png`（「未开通」出现次数为 0，换乘标签恢复彩色可点）、`246_future_mode_line8_dirs.png`（8 号线显示「规划 · 开往 滘心/江府/莲花/万胜围」未来方向）；Full/Lite Debug 构建通过。

- 追加修正（模拟器复验通过）：`app/src/main/assets/map/广州地铁.json` 按 `metro-lang/samples/guangzhou.m` 的 `%IF SHOW_FUTURE_LINES` 段改成「现在 / 未来」双时间轴，覆盖所有有延长计划的线路（8 / 10 / 12 / 13 / 18 / 22），不再只做 8 号线。①每条线路新增一个未来贯通方向对 `<线路>_7`（正向）与 `<线路>_8`（反向），把 `.m` 里用 `MERGE` 拼出来的整线写成一条 `is_future` 方向：8 号线 江府→莲花（40 站）、10 号线 西塱→天河客运站（18 站）、12 号线 浔峰岗→大学城南（25 站）、13 号线 朝阳→新沙（34 站）、18 号线 兴中→花城街（28 站）、22 号线 番禺广场→机场北(T2)（18 站）。②被贯通方向取代的现有分段方向标 `is_future_removed: true`（G8_0/G8_1、G10_0/G10_1、G12_0~G12_3、G13_0/G13_1、G18_0/G18_2、G22_0/G22_1），未来模式既不显示也不参与建图。③只服务延长段的 `is_future` 分段方向（G8_3~G8_6、G12_4/G12_5、G13_2/G13_3、G18_3~G18_6、G22_3/G22_4）已并入贯通方向，直接从 JSON 删除。④新增区间的距离优先复用已有相邻站数据，缺的按 `DISTANCE AUTO` 口径（R=6371.0088 球面距离）现算，10 号线的 杨箕东—天河路—石牌桥 即为新算区间。⑤3 号线支线（G3_1/G3_3）此前已标 `is_future_removed`，与 `.m` 的 `DIRECTION_DELETE G3_1 G3_3` 一致。复验：现在模式 8 号线方向为「开往 万胜围 / 开往 滘心」，未来模式只剩「规划 · 开往 莲花 / 规划 · 开往 江府」，方向站点数 28 → 40；3 号线未来模式只剩「开往 机场北(T2) / 开往 海傍」。截图 `251_map_now_mode_guangzhou.png`、`252_map_future_mode_guangzhou.png`。
- 追加修正（模拟器复验通过）：里程口径统一为「一轴一数」，不再把「已开通 X km · 规划 Y km」拼在一行。①`LegendBuilder`：现在模式写现在的里程，未来模式写未来（含延长段）的里程；现在还没开工的线路没有「已开通」可言，只写「规划 X km」（24 号线、佛山 4 号线、佛山 11 号线）。②地图图例（`buildLegendItems(cache, false)`）在现在模式仍不列纯规划线路，与地图不画它们保持一致；未来模式按未来里程判断。③`DataParser.parseLines` 的「含未来总里程」改为跳过 `is_future_removed` 方向，`NetworkMileage.total(data, futureTimeline)` 同样按时间轴筛方向（未来视图含 `is_future`、不含 `is_future_removed`）。于是 3 号线未来里程 71.7 → 65.3 km（支线撤销后少了 体育西路—天河客运站 一段），广州未来总里程 1119.6 → 1113.1 km（原先把「现在独有的支线」和「未来 10 号线的新走向」重复计入了未来）。④`DirectionInfoActivity` 的现在/未来长度瓷片共用同一份数据，自动跟随。截图 `248_now_mode_line_mileage.png`（3 号线 71.7、24 号线「规划 31.8」）、`249_future_mode_line_mileage.png`（3 号线 65.3、24 号线 31.8）、`250_city_total_mileage.png`（819.3 / 1113.1）。
- 追加修正（模拟器复验通过）：`app/src/main/assets/map/北京地铁.json` 按 `metro-lang/samples/beijing.m` 的 `%IF FUTURE_NETWORK` 段补齐未来线网，做法与广州一致（编译未来块 → 被取代的现有方向标 `is_future_removed` → 未来才有方向标 `is_future` → 两轴合进同一份 JSON）。北京的实质变更是 **13 号线拆分**：现在 `13 号线` = 东直门→西直门（U 形，16 区间 37.4 km）、`18 号线` = 马连洼→天通苑东（10 区间 17.2 km）；未来 `13 号线`（13A）= 东直门→马连洼（14 站 28.2 km）、`18 号线`（13B）= 车公庄→天通苑东（19 站 28.3 km）。①`B13_0`/`B13_1`、`B18_0`/`B18_1` 标 `is_future_removed`；② 被贯通方向取代的半截 `is_future` 桩 `B13_2`/`B13_3`（龙泽→马连洼）、`B18_2`/`B18_3`（车公庄→龙泽西）直接删除，否则未来轴会与贯通方向重复计里程；③ 新增 `B13_7`/`B13_8`（东直门↔马连洼）、`B18_7`/`B18_8`（车公庄↔天通苑东）两对 `is_future` 贯通方向；④ 未来 18 号线新增换乘 `龙泽西 B13↔B18 同台`、`西直门 B2/B4↔B18`、`东直门 B2↔B18`、`东直门 B18↔SD 出站`、`大钟寺 B12↔B18 出站`、`西二旗 B18↔CP 同台`（老换乘表里只登记了旧 13 号线，不改的话未来模式西直门/东直门/大钟寺/西二旗 换乘全断）。⑤ 其余在 `%IF FUTURE_NETWORK` 里 `LINE_DELETE` 的线路（B1 福寿岭 + 支线、B3 曹各庄北、B19 生命谷、B22 平谷）现有 JSON 已是「主段 + 支线/延伸段」建模，等于 `.m` 里把两段接成贯通方向的写法，脚本逐段校验通过后不再改动。
- 新增工具 `tools/build_beijing_map.py`：解析 `.m`（现在块 + `%IF FUTURE_NETWORK` 块）→ 从现有 JSON 复用真实里程（`.m` 里 `DISTANCE AUTO` 与长度对不上的错位数组按 R=6371.0088 球面距离补算）→ 重建被替换线路的方向 → 补换乘 → 输出报告 `tools/out/beijing_rebuild_report.txt`。脚本**幂等**：重复执行会先删掉自己上次生成的 `_7`/`_8` 方向再按同样规则重建，产物字节一致（md5 `32d58e25…`）。⚠️ `.m` 里未来 18 号线的方向 id 误写成 `B13_2`/`B13_3`（复制粘贴），脚本按「块内第一条非 REV 方向」取站序，不依赖 id。⚠️ `.m` 里 B1_2/B3_2/B19_2 的 `DISTANCE [..]` 数组长度与站数不符（是整条线的球面距离），一律忽略改走球面距离。
- 复验（北京，模拟器）：现在 823.4 km / 未来 940.1 km，与脚本按 `NetworkMileage` 口径算出的 823.4 / 940.1 完全一致。现在模式 西直门→龙泽 = 13 号线直达 7 站 0 换乘 / 15.4 km / 5 元；未来模式同 OD = 18 号线 西直门→龙泽西（10 站）+ 13 号线 龙泽西→龙泽（1 站），1 次换乘 / 16.3 km / 5 元。现在模式 车公庄→天通苑东 走 6 号线 + 17 号线（1 次换乘 25.2 km）；未来模式 = 18 号线直达 18 站 0 换乘 / 28.3 km / 5 元。线路列表：现在 13 号线 37.4 / 18 号线 17.2 / 3 号线 13.3 / 22 号线「规划 76.4 km」，未来 13 号线 28.2 / 18 号线 28.3 / 3 号线 19.0 / 22 号线 76.4。牛街→广安门内 虚拟换乘回归通过（0 元 / 0 换乘 / 提示「出站步行约 6 分钟即可到达，无需乘车」，无空乘车卡）。截图 `.android-debug-artifacts/final/253~258_beijing_*.png`（现在/未来各一张 西直门→龙泽、车公庄→天通苑东、线路列表）、`259_beijing_city_mileage.png`（823.4 / 940.1）、`260_beijing_virtual_transfer_regression.png`。
- ⚠️ 里程核对口径：`NetworkMileage.total` 的「同一区间只算一次」只在方向声明了 `via_directions`（共线共轨）时才跨线合并，北京/广州都没有这种声明，所以实际等于「同一线路内同一站对取最大值后逐线相加」——同一站对出现在两个方向时取 **max** 而不是先出现的那个（B2 环线 复兴门—长椿街 1.03/1.05 就差在这里）。写核对脚本时按这个口径才能和界面数字对上。
- 追加修正（模拟器 + 真机复验通过）：**地图不再画黄色共线叠加层**。用户两次反馈「共线地图不加粗」「不要显示黄线」——根因是 `map.js` 16b 的共线叠加层按线路名判定（名字里带 `/`「共线」「贯通」就算共线），于是 `1号线/八通线`、`4号线/大兴线`、深圳 `2号线/8号线` 整条线被盖一层 `#FFC107` 黄色虚线。①先试的是把线宽从 2.0 / 1.6 降到 0.45 / 0.35（主线才 0.8~1.0），仍把整条线染成金色（取色验证：横断面 12 px 里 11 px 是金色，只剩 1 px 红边）；②最终方案：`serviceSegments()` 删掉「按线路名识别共线」的整段逻辑，只保留 `via_directions` 声明的**真正借道**区段，用橙色 `#FF7043` 0.22 细虚线标出（比主线细得多，不改线的颜色和粗细）。线路名里的「/」「共线」「贯通」字样仍会在图例/线路名里保留，信息不丢，只是不再画在线上。
- 追加修正（模拟器复验通过）：**地图不画「空站点」**。`map.js` 第 11 步的 `stationData` 原来只过滤 `isFutureOnly`，站点表里那些「有坐标但没有任何方向引用」的站会渲染成一个孤零零的灰点 + 灰字（北京截图里的 香山 / 国家植物园 / 万安 / 茶棚 / 颐和园西门）。现在过滤条件改成 `!d.isFutureOnly && d.dirKeys.length > 0`。北京共隐藏 14 个：西郊线 5 个（香山、国家植物园、万安、茶棚、颐和园西门）、京雄城际 5 个（雄安站、雄安航站楼、雄州、霸州开发区、永清临空）、陶然桥、东小口、大学、金融岛。副作用是好的：地图自动适配的范围不再被最南边的雄安站撑开，全图更聚焦（截图 `264_map_no_orphan_stations.png`）。⚠️ `getCoord()` 会用 `stationData.find()` 兜底找坐标，所以过滤条件必须是「没有任何方向引用」——有方向引用的站一律保留，否则线路会断。
- 追加修正（真机复验通过）：`深圳地铁.json` 新增虚拟换乘 **老街 ↔ 东门**（1/3 号线 ↔ 5 号线，步行 3 分钟，`security_check: false`）。老街→东门 走纯步行：0 元 / 0 换乘 / 0.0 km，提示「出站步行约 3 分钟即可到达，无需乘车」；湖贝→国贸 会在东门下车步行到老街换 1 号线，按两段独立计费 4 元（1 次换乘 / 1.3 km / 13 分）。截图 `261_sz_laojie_dongmen_walk.png`、`262_sz_virtual_transfer_segments.png`。
- 追加修正（真机复验通过）：查询页「附近站点」的底色调整。用户先要求「附近站点需要背景偏浅灰色」，做成整块灰底后纠正为「卡片是白色，但是附近站点的泡泡应该是灰色」——最终：外层仍是白卡（`QqCard`），**只有站点气泡**用新增的 `bg_card_gray`（`qq_field` #F1F2F4 + 12dp 圆角）。`item_near_favorite_route.xml` 同时被「收藏路线」复用，所以不能在布局里改，改在 `MainActivity.showNearbyStations()` 里 `card.setBackgroundResource(R.drawable.bg_card_gray)`，收藏那边保持白底。截图 `263_nearby_stations_gray.png`（中间态，整块灰）、`265_nearby_bubble_gray.png`（最终，白卡 + 灰泡泡）。
- 追加修正（真机复验通过）：**默认头像改成 App 图标**（兔子在列车窗里）。①`drawable/ic_avatar.xml` 原来是自己画的「米黄圆 + 棕色小人」，删掉；②新增 `drawable-xxxhdpi/ic_avatar.png`，直接由 `mipmap-xxxhdpi/ic_launcher_round.webp` 转 PNG 得到，布局与 `MainActivity` 里 4 处 `@drawable/ic_avatar` 引用不用动；③注意别拿 `drawable/ic_launcher_foreground.xml` 去拼——那是 Android Studio 模板残留（绿色 #3DDC84 + 白色方块图标），真正在用的 launcher 图标是 `mipmap-anydpi-v26/ic_launcher.xml` 里 `@color/ic_launcher_background` + `@mipmap/ic_launcher_foreground`（webp）那套，拼错了会得到和桌面图标完全不同的图案。截图 `266_default_avatar_app_icon.png`。



## 2026-12-01 批次 V：真机启动闪退修复（头像临时 URI 失效）（已完成）

- 用户反馈：手机端刚进入软件即闪退；真机 `998f7aff` 的 logcat 定位为 `java.lang.SecurityException: Calling uid ( 10390 ) does not have permission to access picker uri: content://media/picker_get_content/0/com.android.providers.media.photopicker/media/1688`，调用栈落在 `MainActivity.bindProfileViews()` → `MainActivity.onResume()`。
- 根因：`ProfileStore` 把相册/照片选择器返回的临时 `content://` URI 存进 SharedPreferences（旧 key `profile_avatar_uri`）。应用更新/重装后 URI 授权失效，`ImageView.setImageURI()` 在 `onResume()` 再次读取时抛 `SecurityException`。
- 修复：`ProfileStore` 改为把头像字节流复制进 `getFilesDir()/profile_avatar.jpg`，只保存内部文件路径（新 key `profile_avatar_path`）；`loadAvatar(Context)` 用 `BitmapFactory` 解码并返回 `Bitmap`，文件不存在/损坏/旧坏值会自动 `clearAvatar()`；`save()` 复制失败时保留旧头像，绝不写回坏 URI。解码带 `inSampleSize` 采样，最长边限制 512px，避免大图 OOM。
- 调用方同步改造：`MainActivity.bindProfileViews()` 与 `EditProfileActivity` 都改为 `ProfileStore.loadAvatar(this)` + `setImageBitmap()`，不再 `Uri.parse()` / `setImageURI()`；无头像时回退 `R.drawable.ic_avatar`。
- 真机回归：`pm clear` 后安装新包，经权限页进入主界面，logcat 无 `FATAL EXCEPTION`；另注入旧字段 `profile_avatar_uri` 的无效 picker URI 后冷启动，栈顶仍为 `MainActivity`、无 `SecurityException`，旧字段未被误读；再注入新 key `profile_avatar_path` 的无效 URI，冷启动后该 key 被自动清除、回退默认头像且不崩溃。`assembleFullDebug` 与 `assembleLiteDebug` 均通过（Lite 重跑时需把本机 `JAVA_HOME` 指向 JDK 根目录而不是 `bin` 目录）。
- 同批真机回归跨页链路（确认头像修复未影响会话同步）：线路详情长按设「莘庄 → 外环路」后返回地图，日志顺序为 `highlightLinesFromAndroid([])`（清图例高亮）→ `drawPathFromAndroid(莘庄,外环路)`，地图实际显示红色路径；底栏切「查询」自动回填起终点与 1.4 km / 7 分 / 0 次换乘 / 3 元结果；再切回「地图」路径与悬浮 Tip 起终点保持；从地图 Tip 点「路线详情」正常展示分段，全程无 `AndroidRuntime` 异常。截图：`final/213_sync_map_after_query.png`。
- ⚠️ 约定：不要再把任何 `content://` URI 持久化到 SharedPreferences；相册/拍照结果必须在授权有效期内复制进应用内部存储，之后再从本地文件读取。

## 2026-12-01 批次 U：图标改兔子 + 地铁图风格（已完成）

- 用户提供 lepus-logo 参考图，要求沿用其风格重新生成：奶油色兔子 / 深蓝毛边粗描边 / 粉色内耳 / 大眼睛。
- 用 ImageGen **图生图**（image1 = 参考图，input_fidelity=high）生成 1024×1536 竖版：兔子坐在蓝色地铁车头里，外圈深蓝地铁线路 + 站点圆点，浅蓝背景；同样裁中间 1024×1024 去掉右下角水印（`logo_rabbit_square.png`）。
- 重新生成全密度 mipmap（ic_launcher / round / foreground 108dp 安全区 66dp），背景色保持 #EAF5FC；`assembleFullDebug` 通过，装机后清启动器缓存验证抽屉里已是兔子地铁图标（`rebuild/212_rabbit_drawer.png`）。

## 2026-12-01 批次 T：应用图标重新生成（已完成）

- 旧图标是 Android Studio 默认的机器人 + 绿色网格背景（`#3DDC84`），换成地铁主题的蓝色列车图标。
- 生成方式：ImageGen 出 1024×1536 竖版（图标居中、四周留白），用 PIL 裁中间 1024×1024 正方形——右下角的「AI生成」水印落在裁切区外，成品无水印。原图与成品在 `.android-debug-artifacts/logo/`。
- 图标主体：蓝色圆角地铁列车笑脸 + 深蓝线路弧线与站点圆点 + 橙色微笑，浅蓝渐变背景，与 App 的 QQ 蓝（#0096D6）/ 浅蓝（#EAF5FC）配色一致。
- 落地：重新生成 mipmap-mdpi/hdpi/xhdpi/xxhdpi/xxxhdpi 的 `ic_launcher.webp`(48~192dp) / `ic_launcher_round.webp` / `ic_launcher_foreground.webp`(108dp，主体缩到 66dp 安全区)；`values/ic_launcher_background.xml` 从 #FFF3E4 改为 #EAF5FC。自适应图标定义（`mipmap-anydpi-v26/ic_launcher.xml`）不用改。
- ⚠️ 坑：装机后桌面/抽屉可能仍显示旧机器人图标，是 launcher 图标缓存；`am force-stop` 启动器不够，需 `pm clear com.google.android.apps.nexuslauncher` 重建缓存（模拟器验证：抽屉里已是新图标，外围圆形是启动器自身的 adaptive 遮罩，不是应用背景）。
- 验证截图：`rebuild/211_app_drawer2.png`（抽屉新图标）、`logo/logo_square.png`（裁切成品）。

## 2026-11-30 第一轮重构（已完成）

- 新增 `values/dimens.xml`：统一页面 12dp、卡片 padding 12/14/10、卡片间距 10dp、标题栏 56dp、列表行 44dp、抽屉行 50dp、按钮 40/44dp 等全部尺寸。
- `styles.xml` 补齐 `QqCard`（含 marginBottom 10dp）、`QqHeadBar`、`QqHeadTitle`、`QqBackIconButton`（40dp 箭头图标）、`QqHeadAction`、`QqDrawerRow`；`MetroPrimaryButton / MetroSecondaryButton` 改为软蓝填充无描边。
- 批量归一化 35 个布局：23 个卡片容器改为 `style="@style/QqCard"`，旧的「白色卡片包标题行」8 处改为浅蓝通栏标题栏，「返回」文字按钮统一改为 40dp 箭头图标，页面根 padding 16dp → 12dp。
- `StartEndBar` 增加 `titleText` 属性，为城市详情 / 线路详情 / 路线详情 / 地图等 5 页补齐浅蓝标题栏；`metro_editor_header.xml` 由白色 MaterialCardView 改为浅蓝通栏标题栏，覆盖分段记录 / 审核 / 探测器 / API Key / 编辑实测等页；`activity_edit_profile.xml` 同步。
- 抽屉列表重做为设计稿的 50dp 图标行（30dp 图标 + 深色文字 + 右箭头、无分隔线），`MainActivity` 对应字段类型由 `Button` 改为 `View`。
- 全部 `MaterialCardView` 统一白底 / 无阴影 / 无描边 / 12dp 圆角 / 10dp 间距；城市详情票价表由深蓝底+红字改为软蓝表头+深蓝数值，去掉 emoji。
- 工具页根背景统一 qq_page_bg，`MetroV2Activity` 与 `MetroEditorUi.applyWindowInsets` 去掉 16dp 四周内边距（导致标题栏不通栏）。
- ⚠️ 坑：LinearLayout 中**负 margin 会被忽略**，通栏标题栏必须靠「父容器左右 padding=0 + 子元素 12dp 外边距」实现，不要用 `layout_marginStart="-12dp"`。

## 2026-12-01 批次 A：线路详情多卡 + 2 列瓷片（已完成）

- `activity_direction_info.xml` 由「一张长卡片 + 标签：值纵列」重写为设计稿 09 的 8 张卡片：线路名+标签、方向选择、方向信息、站点列表、线路信息、技术参数、线路概览图、资料链接。
- `styles.xml` 新增 `QqCardTitle / QqMetaRow / QqTileRow / QqTile / QqTileWide / QqSummaryTileValue.Accent / QqLineTag / QqCompactIndex / QqCompactName`；新增 `bg_map_area.xml`、`bg_compact_index.xml`、`item_line_tag.xml`。
- ⚠️ `QqTileWide` 必须 `layout_width=match_parent` 且**不带 weight**；`QqTile`（继承 `QqSummaryTile`）只能放在水平 `QqTileRow` 中，两个半宽 tile 各留 4dp 外边距凑 8dp gap。
- `DirectionInfoActivity`：所有 `setText` 改为只设「值」（标签在 XML）；发车间隔格式化为「X 分 Y 秒」；拥挤度/功率/制动/限速/虚拟换乘去前缀；方向信息（当前方向、方向站点数、站点总数）随方向切换联动；方向切换后重算 ListView 高度。
- 方向胶囊在终点相同时用起点区分（「经 虹桥火车站 · 开往 基隆路」），「当前方向」瓷片仍显示简短「开往 X」。
- 站点列表改紧凑行（32dp、序号 01 补零、软蓝序号块、无状态标签、换乘彩色小胶囊）；资料链接改 30dp 图标 + 标题 + 副标题 + 右箭头行。
- Java 动态 UI 的 `Color.BLACK / WHITE / GRAY / LTGRAY / DKGRAY` 与 `GradientDrawable` 硬编码色全部收敛到 QQ 色板与 XML drawable。
- full/lite 构建通过，模拟器逐屏截图闭环：`rebuild/30_line_v1.png` ~ `41_line10_future.png`。

## 2026-12-01 批次 C-1：地图 / 选择地图 / 收藏管理（已完成）

- 地图页 `activity_map.xml` 重写为设计稿 02：func 标题栏（左「地图」+ 右网格入口）、44dp 搜索胶囊（按线路名实时过滤图例）、地图信息卡内「重置路线 / 路线详情」两个软蓝 chip、线路图例卡统一 `QqCardTitle`。`MapViewActivity` 增加网格入口 → 选择地图、路线详情按钮、图例搜索过滤。
- ⚠️ 坑：`fitsSystemWindows` 必须放在**根容器**上；只放在内部 ScrollView 时，根里的 `QqHeadBar` 会从 y=0 开始被状态栏遮挡。
- 选择地图 `activity_map_manage.xml` 重写为设计稿 07：通栏标题「选择地图」、导入/导出收进文件卡顶部、刷新 / 文件数 / 电脑同步收进文件卡底部、编辑 v2 地图 / 现场计时独立按钮卡、底部说明。新增 `item_map_file.xml`（30dp 图标 + 文件名 + 副标题），`MapAdapter` 选中高亮由硬编码 `0xFFCCCCCC` 收敛到 `qq_blue_soft`。
- 收藏管理 `activity_favorite_routes.xml` 重写为设计稿 13：搜索胶囊、收藏路线卡（XML 行 `item_favorite_route.xml`：30dp 星标 + 标签 + 起终点副标题 + 右箭头）、修改收藏路线卡（三条 field-line）。`FavoriteRoutesActivity` 增加搜索过滤（保留 `visibleIndices` 映射真实下标）、选中回填编辑卡、行布局改 inflate XML。
- full/lite 构建通过，模拟器逐页截图闭环：`rebuild/42_map_v2.png` ~ `48_map_manage_rows.png`。

## 2026-12-01 批次 C-2：分段记录 / 审核地图修订 / 覆盖预览（已完成）

- `activity_lap_records.xml`（设计稿 19）与 `activity_review_changes.xml`（20）改为：卡外 44dp 搜索胶囊 + 单卡列表（分页条仍在列表容器内）+ 卡外并排主/次 chip 按钮。行布局 `item_lap_record.xml` / `item_review_change.xml` 由「白卡 + 实心大按钮」改为 44dp 紧凑行（红色「删除」文字按钮、灰底秒数输入、底部分割线）。
- 覆盖与打卡预览（设计稿 17）由 `MetroTools.showCoverage()` 代码堆 `TextView/MaterialButton` 的 AlertDialog，改为 `dialog_coverage.xml` + `item_coverage_progress.xml`：统计瓷片（已测区间 / 复测）、图例 meta、地图容器、各线路测量进度列表直接展开（不再套第二层对话框）。
- ⚠️ Kotlin/Java 文件在 `com.rabbitc.subway.*` 子包内使用 `R` 时必须显式 `import com.rabbitc.subway.R;`（MetroTools.kt、CoverageMapView.kt、LineMapView.java 均踩过）。
- full/lite 构建通过，截图：`rebuild/49_lap_records_v2.png` ~ `53_final_station_info.png`。

## 2026-12-01 批次 D：代码生成视图与硬编码色收敛（已完成）

- 站点探测器 / 高德 API Key 已是 XML 页面；主界面 ⭐ 等 emoji 已清除（全仓扫描无残留）。
- 批量把 `Color.WHITE / BLACK / GRAY / LTGRAY / DKGRAY` 与 `0xFF999999 / 0xFFEEF2F7` 收敛到 QQ 色板：RouteDetailActivity、StationInfoActivity、LineLegendAdapter、StationListAdapter、LineMapView、CoverageMapView、CityInfoActivity、CheckInDetailActivity、AddCheckInActivity。
- 保留：`LegendBuilder` 中 `Color.parseColor(colorStr)` / 默认 `#999999` 属于地图数据自带线路色，不是 UI 硬编码色。

## 2026-12-01 批次 E：覆盖预览全屏化 / 地图编辑实测页 XML 化 / 打卡与通勤收尾（已完成）

- 覆盖与打卡预览（设计稿 17）由 `MetroTools.showCoverage()` 的 AlertDialog 改为独立 `CoverageActivity`（`activity_coverage.xml`）：浅蓝通栏标题 + 统计卡（已测区间整宽深蓝瓷片 / 复测半宽瓷片 / 图例与操作 meta）+ 200dp 地图块 + 各线路测量进度卡。抽屉与「地图工具」入口都经 `showCoverage()` 跳 Activity；`dialog_coverage.xml` 已删除。
- `CoverageMapView` 的 `Color.rgb()` / `MaterialColors` 收敛到 `qq_coverage_measured / qq_coverage_repeated / qq_coverage_checkin / qq_field`，改用 `ContextCompat.getColor` 消除弃用警告。
- 地图编辑与实测（设计稿 18）`activity_metro_v2.xml` 重写为四张 `QqCard` + `QqCardTitle` 图标标题 + `QqMetaRow` 说明 + 半宽 `QqChipButton(.Primary)` 按钮；`metroSelectionHint` 常驻、`metroSelectionLabel` 选中后单行显示「线路 · 区间 · 地图原值」。`MetroEditorUi` 删掉全部代码生成 View 方法（card/button/header/searchField），只保留 `dp()` 与 `applyWindowInsets()`。
- 新增 `ic_clipboard.xml`（剪贴板轮廓）：`ic_note` 是非零填充路径，在小图标位会显示成蓝色实心方块；地图编辑「测量对象」与打卡「导出本月」都换成了轮廓图标。
- 站点打卡页（设计稿 10）补「当前定位」卡（附近站点 → StationDetectorActivity；手动输入 → AddCheckInActivity + `EXTRA_FOCUS_MANUAL` 自动滚到手动补卡区）；打卡记录 / 导出打卡卡统一 `QqCardTitle` 图标标题，新增「共 N 条打卡记录」meta，导出按钮加矢量图标。`activity_add_check_in.xml` 同步 QQ 化并去掉被忽略的负 margin。
- 通勤距离（设计稿 12）修通栏标题栏（根 padding=0 + 卡片各自 12dp 外边距，替代 `layout_marginStart="-12dp"`），三卡统一图标标题，输入改 field-line + 分割线，计算结果改「整宽距离 + 用时/换乘 + 票价半宽」瓷片；`item_route_segment.xml` 由内嵌白卡改为紧凑行并清除 `#888` 硬编码色。
- 批量计算 `activity_commute.xml` 重写：通栏标题栏、参数卡、软蓝表头 + 深蓝字的结果表、44dp 紧凑行（`item_station_row.xml`）、「导出 CSV」去掉 ⬇ 文字符号改 `ic_download`；`CommuteActivity` 状态色收敛到 `qq_blue_dark / qq_danger`。
- 城市详情「未来总里程」改为整行（`cityFutureRow`）控制可见性：`totalFuture <= 0` 或与当前里程一致时整行 `GONE`，不再只隐藏值而留下「只有标签的空瓷片 + 一行空白」。
- full/lite 构建通过，逐页截图闭环：`rebuild/54_coverage_activity.png` ~ `66_city_future_hidden.png`。
- ⚠️ 坑：`am start -n com.rabbitc.subway/.activity.CheckInActivity` 会被 Android 12+ 的 `exported=false` 拦截（SecurityException）；验证二级页必须走抽屉导航，不能从 shell 直接启动。
- ⚠️ 坑：`QqChipButton` 默认 `layout_width=0dp + weight=1`，放到「输入框 + 按钮」的水平行时必须在标签里覆盖 `android:layout_width="wrap_content"` 与 `android:layout_weight="0"`，否则按钮会占半行。
- ⚠️ 坑：`ic_note` / `ic_clipboard` 这类 compound drawable 必须给 `app:drawableTint`；`ic_note` 的非零填充路径会渲染成纯色方块，小尺寸下不可用。

## 2026-12-01 未来模式（新增功能）

- 新增 `utils/FutureMode.java`：全局开关，状态存 `SharedPreferences("app_settings")` 的 `future_mode`；读取结果静态缓存，`setEnabled()` 同步刷新。新增 `MetroApp.java`（Application）在进程启动时 `init`，`MainActivity` / `BaseActivity` / `AmapKeyActivity` 也会幂等 init，保证系统恢复的二级页读到正确值。Manifest 已声明 `android:name=".MetroApp"`。
- `MetroGraph.parseLines` 由「无条件跳过 `dir.isFuture`」改为「仅在开关关闭时跳过」；`StationUtils.isFutureStation` 在未来模式直接返回 false，`isClosed` 把 `pending`（暂缓开通）视为可通行。
- 设置入口与高德 API Key 同页：`activity_amap_key.xml` 新增「未来模式」卡（`SwitchCompat` + 状态 meta），`AmapKeyActivity` 读写开关，开启时提示「返回查询页重新规划即可生效」。
- `MainActivity` 新增 `graphFutureMode` 快照：`onResume` 检测开关变化后执行 `clearPath / clearResults / buildMetroGraph`，并按新规则重建站点候选（关闭后未来站点从候选消失，已填的起点/终点自动清空）。
- 验证（广州地图，临时切换后已切回上海）：关闭时无法规划；开启后「广州北站 → 纪念堂」直达 **24 号线**（17 站 / 46 分 / 31.8 km / 7 元 / 0 换乘）；关闭后起终点自动清空并提示重新选择。截图 `rebuild/67_future_mode_off.png` ~ `73_restore_shanghai.png`。
- ⚠️ 数据约定：`lines.*.direction[].is_future = true` 表示远期规划方向。广州数据里 `G24`（24 号线）两个方向均为 `is_future`、无已开通方向，可直接作为未来模式的回归用例。

## 2026-12-01 批次 F：状态栏同色 / 底栏去胶囊 / 表格与文案收尾（已完成）

- **状态栏与浅蓝标题栏连成一片**：Android 15（API 35）+ targetSdk 35 强制 edge-to-edge 后，`android:statusBarColor` 与 `Window.setStatusBarColor()` 全部失效，状态栏区域露出 `windowBackground`（#F5F6F8），于是「系统状态栏一段灰 + 浅蓝标题栏一段」。做法改为不再依赖系统 API：
  - 新增 `utils/StatusBarBackdrop.java`，在 `MetroApp` 里 `registerActivityLifecycleCallbacks`，每个 Activity 的 `onActivityResumed` 向 `android.R.id.content` 顶部盖一条 `qq_head` 色带，高度取「状态栏 ∪ 刘海」inset 并集（只取 statusBars 会在有挖孔的设备上留一条灰边）。
  - 色带不拦截触摸、不参与无障碍；所有页面根布局统一 `fitsSystemWindows="true"` 把内容让到状态栏下方，色带只覆盖空白区。
  - 顺带删掉 `MetroEditorUi`（`applyWindowInsets` / `dp` 已无人使用）：`MetroV2Activity` / `CoverageActivity` / `AmapKeyActivity` / `LapRecordsActivity` / `ReviewChangesActivity` / `StationDetectorActivity` 六个页面改为根布局 `fitsSystemWindows="true"`，`MetroV2Activity` 的 IME insets 监听也去掉（decor 自己处理 adjustResize）。
  - ⚠️ 坑：色带**不能**在 `onActivityCreated` 里加。`AppCompatDelegateImpl.setContentView` 内部先 `removeAllViews()` 再塞页面，onCreate 期间加进去的 View 会被清掉（表现为「明明 addView 成功，布局后 children 只剩 1」）。
  - ⚠️ 坑：`values-night/themes.xml` 里同名 style 是**整体替换**而不是逐项合并。原来夜间只声明了 `Base.Theme.Subway`（只有 `windowLightStatusBar`），等于夜间把主题色全丢了；现已改为只覆盖 `Theme.Subway`（parent 指向 values 里完整定义的 `Base.Theme.Subway`）。改完必须重启 App 复验夜间，不要用切换瞬间的截图判断（重建过程中抓图会拍到标题栏未绘制的一帧）。
- **底栏选中态去掉胶囊底色**：Material3 `BottomNavigationView` 的 active indicator 默认取 `colorSecondaryContainer`（未设时是 M3 基线紫色，就是截图里那块淡紫胶囊）。新增 `QqBottomNavIndicator`（`Widget.Material3.BottomNavigationView.ActiveIndicator` + `android:color=@android:color/transparent`），`bottom_nav.xml` 用 `app:itemActiveIndicatorStyle` 引用，选中只靠蓝色图标 + 文字。
- **批量计算表去掉彩色块**：`StationListAdapter` 删除 `applyCellStyle`（旧版每格刷白底 + 绿/黄/红渐变），数值列改用 `item_station_row.xml` 里定义的配色（路费列 `qq_blue_dark` 粗体），`tvDistance` 不再重复赋值两次。
- **打卡页文案去前缀**：`tvLocationStatus` 定位成功只显示「31.23042, 121.47370」，失败只显示原因；`tvNearbyTitle` 空态不再重复「附近站点」标题。
- full/lite 构建通过，截图：`rebuild/87_checkin.png`（打卡）、`rebuild/88_amap_key.png`（未来模式卡）、`rebuild/89_coverage.png`、`rebuild/90_editor.png`、`rebuild/91_lap_records.png`、`rebuild/95_batch_done.png`（表格数值列）、`rebuild/106_final_main.png` / `107_map_tab.png`（状态栏同色 + 底栏无胶囊）。

## 2026-12-01 批次 G：间距 / 起终点栏 / 历史行程 / 关于页（已完成）

- **查询卡底部「死白」**：根因是「规划模式」外面套了 `HorizontalScrollView + fillViewport`，里面的 `LinearLayout` 又用 `layout_marginTop` 做间距，滚动容器被测得比内容高约 44dp。现在两组按钮直接平铺进卡片（去掉 HScrollView），间距改成卡片的 `paddingTop`。卡片高度 567px → 450px。同批删掉了折叠网格 `strategyGridLayout` 上的 `rowCount="3"`（`GridLayout` 会按固定行数预留高度）。
- **地图信息卡紧凑**：`StartEndBar` 的选择行 `paddingTop` 6dp → 2dp、站名 14sp → 13sp、箭头 16sp → 12sp、提示块 padding 8dp → 6dp 且 12sp → 11sp；地图卡里按钮行 8dp → 6dp、地图 10dp → 8dp。提示文案从两行缩成一行。
- **历史行程点一下就「闪退」**：该页同时是底部导航的 tab，从底部进入时没有调用方等结果，`setResult + finish()` 等于直接关页。现在 `getCallingActivity() == null` 时改为 `Intent(MainActivity).addFlags(CLEAR_TOP|SINGLE_TOP) + putExtras(行程)` 显式带回主界面；`MainActivity` 把回填逻辑抽成 `applyTripHistorySelection(Intent)`，`onActivityResult` / `onNewIntent` / `onCreate` 末尾统一调用。
- **起终点行「未选择 → 未选择」**：`StartEndBar` 新增 `app:alwaysShowSelection`（默认 false，只有 `activity_map.xml` 打开）。城市详情 / 线路详情 / 方向详情 / 路线详情在两端都没选站点时整行 `GONE`，选中任一端才出现；同时清掉了这几个布局里的 `app:startText="体育西路"` 之类占位文案（会在首帧闪一下再被覆盖）。`getStartStation()` / `getEndStation()` 现在把空串也当作未选中。
- **站点列表标起点/终点**：`DirectionInfoActivity` 的站点行在站名后、换乘线路标签前插入「起点」/「终点」胶囊（`qq_blue_soft` 底 + `qq_blue_dark` 字，10sp），和站名同一行，长列表里能直接定位。
- **打卡记录带底色**：`item_checkin_record.xml` 的 `?attr/colorSurface` 改成新增的 `bg_record_tile`（`qq_field` + 12dp 圆角），每条记录在白卡里能分出层次。
- **记录本段不再自动换段**：`MetroV2ViewModel.markLap()` 删掉 `target.value = suggestedNext`，记录后停留在当前测量对象，换段交给「下一段」按钮。
- **关于页独立化**：新增 `AboutActivity` + `activity_about.xml`（标题栏 + 作者卡 + 相关链接卡），删掉 `dialog_about.xml`；`MainActivity.showAboutAuthorDialog()` 只负责跳转，外链逻辑（GitHub / `bilibili://` 回退网页）搬到 AboutActivity。版本号从 `PackageManager` 读（本项目没开 `buildConfig` 生成）。
- ⚠️ 坑：`QqFieldValue` 只是 `wrap_content + gravity=end`，放进 `QqFieldLine` 时必须自己补 `android:layout_width="0dp"` 与 `layout_weight="1"`，否则标签和值会挤在左边粘在一起。
- ⚠️ 坑：`HorizontalScrollView` 一旦去掉 `fillViewport`，里面 `layout_width=0dp + layout_columnWeight` 的 `GridLayout` 会塌成几十像素宽；反过来保留 `fillViewport` 又会被子 View 的 `margin` 撑高。要紧凑就别用它，直接平铺。
- 验证截图：`rebuild/113_main_compact.png`（查询卡）、`114_map_compact.png`（地图卡）、`118_city_info_fixed2.png`、`127_line_info.png`（无「未选择」行）、`121_endpoint_tag.png`（起点/终点胶囊）、`123_checkin_bg.png`（记录底色）、`124_record_nojump.png`、`126_about_fixed.png`、`119_trip_restore.png`（历史行程回填）。

## 2026-11-30 批次 S：跨页会话同步 + 线路详情自动高亮 + 线路名城市前缀（已完成）

- 用户反馈三个断点：①查询→底栏「地图」信息不传递；②地图选点→底栏「查询」不回填；③线路详情选完站点返回地图不自动高亮。
- ①②的根因：底栏三页互跳走 `CLEAR_TOP` 且 intent 不带 extras（批次 L 有意为之），页面重建后状态全丢。新增 `utils/RouteSession`（进程级单例，进程存活期间共享）：`syncQuery`（查询页产出，起终点+结果+完整节点+站名列表）、`syncStations`（地图选点/线路详情回传）、`syncPath`（地图拿到外部路径）、`clearRoute`（地图重置）。⚠️ `QueryResultData` 是 MainActivity 的 private 内部类，改为 `public static` 才能被 utils 包引用；`RouteSession.syncQuery` 不要摸它的私有字段，path 节点由调用方显式传入。
- 查询页：`renderResult()` 里统一 `syncQuery(data.start, data.end, data, result.path)`（applySingleResult / restoreTripResult 都经它）；`onCreate` 末尾若输入框为空且会话有结果，恢复输入框并 `renderResult(session.getLastResult())`（不重复写行程历史）。
- 地图页：`restoreStateFromIntent()` intent 缺失时逐项兜底读会话（起终点 / path_stations / path_nodes），末尾把本页状态回写；选点、重置、清除、线路详情回传各分支都同步会话。
- ③的根因：`handleLineDetailResult()` **方法末尾在 `highlightPath()` 画完线之后又调了一次 `mapView.highlightLines(Collections.emptySet())`**——JS 端 `highlightLinesFromAndroid([])` → `setAllMode()` → `tempLineGroup.selectAll("*").remove()`，刚画的路线立即被抹掉（logcat 里同一毫秒先 `drawPathFromAndroid 收到` 后 `清除高亮`）。删掉这次多余的调用即可；开头的清除保留（解除图例高亮态）。
- 模拟器全链路验证：查询回填→底栏地图自动画线✓；地图→底栏查询输入框与结果区完整恢复✓；长按图例进线路详情→站点长按设起点/终点→返回地图自动画出红线并缩放✓。

## 2026-11-30 批次 R：线路名/所属城市补默认城市（空串 city 回退 keyCity）（已完成）

- 用户反馈：线路详情页「广州地铁（默认城市）的线路不显示所属城市」。
- 根因：JSON 里默认城市线路的 `city` 字段是**空串**而不是 null，`lineInfo.city != null` 判断失效 → ①「所属城市」瓷片 `tvCity` 显示空白；②线路名 `selectedLineDisplayName` 走 `city.equals(keyCity) ? baseName : city+baseName` 也不加前缀，整页看不出城市归属。
- 修复（两处）：`DirectionInfoActivity.loadBasicLineInfo()` 把 city 空串也回退 `keyCity`，并让线路名一律带城市前缀（`baseName.contains(city)` 时才不加，防重复）；`MetroGraph.parseLines()` 的 `lineCityMap` 回退改为 `keyCity`（原来是硬编码"广州"，且空串会绕过 null 判断）。
- 模拟器验证：2 号线名称卡显示「上海2号线」（rebuild/204_line_city_fixed.png）。

## 2026-11-30 批次 Q：地图页「重置路线 / 路线详情」收进悬浮 Tip 弹窗（已完成）

- 需求：地图页「地图信息」卡里的「未选择 → 未选择」起终点行和「重置路线 / 路线详情」两个按钮删掉，与线路详情页一样改成可拖动悬浮 Tip（批次 P 的 `DragTipView`），点击时弹窗。
- `activity_map.xml` 根布局改为 `FrameLayout`（fitsSystemWindows 挪到根上），地图信息卡只留标题 + 地图；新增 `mapTipBubble`（top|end，marginTop 64dp / marginEnd 12dp，恒显——它现在承载功能入口，不像线路详情那样按需显隐）。
- `MapViewActivity`：删掉 `startEndBar` 字段与全部 `showHint/setStartStation/setEndStation` 调用；悬浮球点击弹「路线信息」对话框——正文列出起点/终点（没设就提示长按选点），按钮「重置路线」（走原 `onBlankLongClick()` 的确认清除流程）和「路线详情」（抽成 `openRouteDetail()`）。原 `clearBtn` / `btnRouteDetail` 监听一并删除。
- ⚠️ 顺手修掉一个**一直存在的崩溃**：地图页把「站名列表」（`path_stations`）直接当 `EXTRA_PATH` 传给 `RouteDetailActivity`，而 `MetroGraph.getRouteSegments()` 里 `GraphKeyUtils.parseNode()` 对不含 `|` 的纯站名做 `substring(0, lastIndexOf)` 直接 `StringIndexOutOfBoundsException`（StringIndexOutOfBounds: begin 0, end -1）。老按钮同样会崩，只是从没被人点过。修复：`MainActivity.showMapBtn` 额外传 `path_nodes`（完整节点列表），`MapViewActivity` 存进 `incomingPathNodes`，进路线详情优先用它；`RouteDetailActivity` 对缺 `|` 的节点兜底 Toast「无法解析路径分段」并退出，不再崩溃。
- 模拟器全链路验证：查询页回填（人民广场 → 世纪大道）→ 抽屉「查看地图」→ 地图画出路线 → 悬浮球弹窗显示起点/终点 → 点「路线详情」→ `topResumedActivity=RouteDetailActivity`，详情页正常渲染（2 号线 5 站 / 13.8 分钟）。
- ⚠️ 注意：底栏三页互跳（批次 L）不带 extras，所以从查询页点底栏「地图」进来是空白地图；带起终点必须走抽屉「查看地图」。悬浮球弹窗里没数据时会提示「请先查询或选择起终点」。
- 验证截图：`rebuild/185_map_bubble.png`（行和按钮已删 + 悬浮球）、`186_map_dialog.png`（空状态弹窗）、`190_map_dialog_final.png`（含起终点弹窗 + 地图路线）、`194_detail_from_dialog.png`（弹窗进详情成功）。

## 2026-11-30 批次 P：线路详情起终点行改悬浮 Tip + 去掉标题栏下白边（已完成）

- 需求：线路详情页顶部「起点 → 终点」那一整行选择栏删掉，只留一颗**可拖动的小悬浮 Tip**，点击时才用 Toast 提示起终点。
- 新增 `widget/DragTipView`：40dp 软蓝圆球（`bg_tip_bubble` + `ic_info`，alpha 0.88），`onTouchEvent` 里区分「拖动」和「点击」——位移超过 `scaledTouchSlop` 判为拖动，`setX/setY` 跟手并被 clamp 在父容器范围内；未超阈值抬起即回调 `onTipClick`。`ACTION_DOWN` 时 `requestDisallowInterceptTouchEvent(true)` 防止被滚动容器抢走。
- `activity_direction_info.xml` 根布局改为 `FrameLayout`（ScrollView + 悬浮球兄弟节点），起终点数据不再喂给 `StartEndBar`（`setStartStation/setEndStation` 调用删除），起终点行自动整行 GONE；`updateStartEndDisplay()` 改为控制悬浮球显隐——两端都没设置时球也不显示；点击球的 Toast 文案按「都有 → `A → B` / 只有起点 / 只有终点 / 都没有」四种拼。
- ⚠️ 白边根因：`StartEndBar` 的**白底背景会覆盖子 View 的 margin 区域**，而 `QqHeadBar` 样式自带 `layout_marginBottom=12dp`。以前有起终点行（白底）盖住看不出来；行 GONE 后这 12dp 就变成浅蓝标题下的一条白边。修复在 `StartEndBar.updateSelectionVisibility()` 里同步把 headBar 的 `bottomMargin` 收成 0（行可见时恢复原值），城市详情/地图等所有隐藏起终点行的页面一并受益。实测 headBar 与 bar 边界完全重合（`[0,128][1080,286]`）。
- 悬浮球初始位置 `layout_gravity=top|end`，`marginTop=64dp / marginEnd=12dp`，正好落在第一张卡片右上角；拖到页面任意位置后 uiautomator 实测 bounds 仍在父容器内。
- 模拟器验证：Toast 弹出「人民广场 → 世纪大道」；拖动后球停在松手位置；无起终点时（直接从城市详情空状态进入）球不出现。
- 验证截图：`rebuild/180_whiteband_fixed.png`（白边消失）、`182_toast.png`（Toast）、`183_drag.png`（拖动后）。

## 2026-12-01 批次 O：路线详情页与其他详情页统一 + 站点列表去分割线（已完成）

- 问题：`activity_route_detail.xml` 把 `StartEndBar` 包在 `QqCard` 里，标题栏变成「12dp 边距的白色圆角卡 + 内嵌浅蓝头」，而城市详情 / 线路详情 / 方向详情都是**浅蓝通栏贴边**；列表又被 `QqCard(含 padding) → LinearLayout(padding 4dp) → ListView(paddingHorizontal 4dp)` 三层缩进，站点行比同页其它内容多缩 8dp 以上。
- 标题栏：`StartEndBar` 移出卡片，直接挂在页面根 `LinearLayout` 下，`android:background="@color/white"` + `layout_marginBottom="@dimen/card_gap"`，与 `activity_direction_info.xml` 完全同构（浅蓝头通栏，下面接起终点行）。
- 列表：去掉两层 4dp 包裹，`ListView` 直接放卡片内；补 `站点列表` 卡片标题（`QqCardTitle` + `ic_list`），与线路详情站名卡一致。
- 页面骨架统一到同一套 token：卡片 `layout_marginStart/End = @dimen/page_margin`、根部 `paddingBottom = @dimen/page_padding_bottom`、`ScrollView` 开 `fillViewport`；同时修掉根 `LinearLayout` 在 `ScrollView` 里写 `0dp + layout_weight=1` 的无效写法。
- `item_route_station.xml` 重写：`HorizontalScrollView` 换普通 `LinearLayout(match_parent)`——旧版内层 `wrap_content` + `layout_weight` 弹性位把内容撑宽后，里程被切掉（实测显示成「3.1 分钟 (0.0 km」）。新结构：**定宽 40dp 软蓝序号签**（`bg_compact_index`，与线路详情站点列表同一套）+ 站名 `weight=1` `maxLines=2` + 右对齐时刻列（minWidth 56dp）+ 右对齐里程列（minWidth 58dp）。序号签定宽是关键，否则「换乘 / 等待」两字签会把站名挤得每行起始位置都不一样。
- 序号签不再用代码里 `GradientDrawable` 现拼实心蓝+白字，改为 `setBackgroundResource(R.drawable.bg_compact_index)` + `qq_blue_dark` 字；行内硬编码色（`?attr/colorSurface`、`#888`、`#000`、`?attr/colorSurfaceVariant`）全部换成 `white` / `qq_muted` / `qq_text` / `qq_line`。
- 分段标题行（行程开始 / 线路名）里原来用 px 写死的 16/48/2 全部改成 `dp()` 换算（标题 14sp、色条 4×14dp 圆角、横线 1dp），换密度不会再粗细不一。
- 用户反馈「分割线每列很奇怪」→ `ListView` 的 `divider` 改 `@null`、`dividerHeight=0dp`，行间只用行距分隔；分段标题行自带「横线—标题—横线」的段分隔语义，去掉行线后反而更清楚。
- 验证截图：`rebuild/161_route_detail_now.png`（改前：白卡标题栏 + 里程被切）、`165_route_top.png`（通栏标题栏 + 卡片标题）、`166_no_divider.png`（去分割线）、`167_bottom.png`（列表底部完整）。

## 2026-12-01 批次 N：历史行程标题栏搜索框居中（已完成）

- `activity_trip_history.xml` 的头部同样从 `LinearLayout(weight)` 换成 `RelativeLayout`：标题 `alignParentStart`、`清空` `alignParentEnd`、搜索框 `match_parent + layout_marginStart/End = @dimen/head_search_inset_wide(100dp)`。
- 这一页的约束比地图页紧：左侧是 4 字标题（16dp 内边距 + 4 × 20sp ≈ 96dp），所以留白必须给到 100dp 才不压字；右侧「清空」只有约 38dp，于是搜索框最终只有约 141dp 宽（实测 413~866px）。
- 因此 hint 从「按起点、终点或模式查询历史行程」缩短为「搜索行程」——141dp 里放得下约 7 个 14sp 汉字，原来那句会截断（第一版实测就被切到「按起点、终点或」）。
- 若以后要保留完整 hint，只能把标题栏拆成两行（标题 + 清空一行、搜索整宽一行），单行居中放不下。
- 实测：搜索框中心 639.5，屏幕中心 640；输入过滤、清空按钮均正常。
- 验证截图：`rebuild/157_hist_head.png`（截断版）、`158_hist_final.png`（最终）。

## 2026-12-01 批次 M：底栏按钮按下不再「跳一下」（已完成）

- 现象：点底栏三个 tab 换页时，被点的那个按钮会跳一下。根因不是页面转场（批次 L 已经关掉），而是底栏 item 自己的**按下涟漪 + 选中态视图动画**：三个 tab 是三个 Activity，手指按下到换页之间只有几十毫秒，涟漪刚扩散一帧就被新页面替换，看着就像按钮抖了一下。
- 处理（都在 `BottomNavHelper.attach()` 里）：`nav.setItemRippleColor(TRANSPARENT)` 关掉按下涟漪；`nav.setSelectedItemId()` 之后再 `settleItemAnimations(nav)`，在 `nav.post` 里对所有 item 及其子 View 调 `animate().cancel()` + `jumpDrawablesToCurrentState()`，把可能还在跑的缩放/位移动画直接推到终态。
- 三页的底栏 item 坐标实测完全一致（emulator：`[0,2127][360,2337]` 等），不是页与页之间错位导致的跳动。
- 验证：长按底栏按钮 0.8 秒截帧，按钮下没有任何灰色高亮/涟漪；三页循环切换正常、选中态正确、无 crash。
- ⚠️ 坑：`adb shell settings put global animator_duration_scale 10` 做完慢速动画排查后**一定要改回 1**，否则整台手机会像卡住。

## 2026-12-01 批次 L：底栏三页切换去掉转场动画（已完成）

- `BottomNavHelper.onItemSelected()` 里给启动 Intent 加 `FLAG_ACTIVITY_NO_ANIMATION`，并在 `startActivity` 之后立刻 `disableTransition(activity)`：API 34+ 走 `overrideActivityTransition(OVERRIDE_TRANSITION_OPEN/CLOSE, 0, 0)`，低版本走 `overridePendingTransition(0, 0)`。
- 两个都要做：`FLAG_ACTIVITY_NO_ANIMATION` 只管新页面进入，旧页面退出（`finish()` 之后）的动画得靠 `override*Transition` 置 0，否则查询 ↔ 地图 ↔ 历史行程 之间还会看到旧页面滑出的残影。
- 注意别把这条改动带到「历史行程里选中一条记录回查询页」那条路径（`TripHistoryActivity` 用 `CLEAR_TOP|SINGLE_TOP` 带 extra 回 `MainActivity`），那里是有方向感的跳转，保留默认动画更自然。
- 验证：三页循环切换（查询 → 地图 → 历史行程 → 查询）全程在同一个 task（t6636）内，无重复实例，选中态正确；连拍 6 帧未捕捉到过渡中间帧。

## 2026-12-01 批次 K：地图页标题栏搜索框居中（已完成）

- `activity_map.xml` 的 head func 从 `LinearLayout` 换成 `RelativeLayout`：标题「地图」`alignParentStart`、网格按钮 `alignParentEnd`、搜索框 `match_parent + layout_marginStart/End = @dimen/head_search_inset(64dp)`。左右留白相等，搜索框中心才真正落在标题栏中心；原来用 `layout_weight="1"` 时，左边只被「地图」二字（约 40dp）挤、右边被 40dp 图标挤，视觉上偏右。
- 64dp 的取值：左侧 16dp 内边距 + 「地图」2 字约 40dp = 56dp，右侧 40dp 图标 + 16dp 内边距 = 56dp，取 64dp 两侧各留 8dp 缝，既不压字也不压图标。
- 同时显式写了 `android:layout_marginBottom="0dp"`：`QqSearchField` 自带 `layout_marginBottom=card_gap(10dp)`，放进标题栏会把输入框顶高、垂直方向不居中。
- 实测：搜索框灰色底 x=261~1018，中心 639.5，屏幕中心 640。
- 验证截图：`rebuild/150_map_head_center.png`。

## 2026-12-01 批次 J：方向详情标签与方向胶囊排版（已完成）

- **没有标签就不显示标签**：`DirectionInfoActivity.setupTagsAndLink()` 删掉了「无」占位胶囊，改成 `lineTagsContainer.setVisibility(tags.isEmpty() ? GONE : VISIBLE)`。之前的「无」胶囊会白占一行，把线路名和下方说明顶开。
- **方向选择横向排列 + 自动换行**：`directionChipContainer` 由 `LinearLayout(vertical)` 换成已有的 `com.rabbitc.subway.widget.FlowLayout`，字段类型同步改成 `FlowLayout`；`item_direction_chip.xml` 去掉自带的 `layout_marginBottom`（横向/行间距统一由 FlowLayout 的 `horizontalSpacing` / `lineSpacing`（各 8dp）负责，否则会双重间距）。18 号线三个方向现在是「两个一行 + 一个换行」。
- 验证截图：`rebuild/148_dir_chips_flow.png`（18 号线：有标签 + 三胶囊两行）、`149_no_tags.png`（9 号线：无标签时整行消失且不留空隙）。

## 2026-12-01 批次 I：方向详情示意图加背景线路与换乘黄点（已完成）

- **背景线路 50% 淡显**：`LineMapView`（方向详情页 `DirectionInfoActivity` 的「线路概览图」）现在以**当前显示线路**的经纬度范围为区域（含原有 10% 外边距），把落在这块区域内的其他线路用 50% 透明度画在底下，当前线路仍然不透明压在最上层。区域判定不用外接矩形近似，而是「任一站点落在区域内」或「任一相邻站点连线与区域相交」（`crossesRegion` + 跨立实验），长站距的线路横穿时也不会漏。
- **换乘站黄点**：当前线路上的换乘站（`stationLineStatusMap` 里同一站点挂了 ≥2 条非 closed 线路）画黄点（`#FFC107`，半径 7px）+ 2px 白圈打底，压在彩色线路上也看得清。
- **正反方向去重**：`dirStations` 里同一条线路的正向和反向站点序列互为倒序，按「线路 ID + 站点集合排序后拼接」去重，只画一条，避免同一条线画两遍显得更粗更深。
- **未来线路**：未来模式关闭时，整条都是规划线路的方向不进入背景层，与规划逻辑一致。
- ⚠️ 坑：`Paint.setColor()` 会把颜色里的 alpha 一起写进去，`setAlpha(128)` 之后再 `setColor()` 会被重置成 255。半透明必须按色值现拼：`Color.argb(128, Color.red(c), Color.green(c), Color.blue(c))`。第一版就是因为这个原因，所有背景线路都是实色的。
- ⚠️ 坑：方向详情页（`DirectionInfoActivity`）的标题也是「线路详情」，和 `LineInfoActivity` 很像；「线路概览图」卡片在这一页**最下面**，要滑到底才看得到，别抓错页。
- 验证截图：`rebuild/144_dir_info_1.png`、`146_dir_map_alpha.png`（1 号线：绿线加粗 + 其余淡显 + 9 个黄点）、`147_branch_line.png`（6 号线支线：区域小、只带出两条淡显线路）。

## 2026-12-01 批次 H：标题栏直角 / 记录后自动停表 / 取消夜间 / 设置页改名（已完成）

- **标题栏底部改直角**：`bg_head_bar` 去掉了 `bottomLeft/RightRadius=16dp`。原来照抄设计稿 `.head { border-radius:0 0 16px 16px }`，但那是画在 360px 手机壳里的；真机上标题栏左右直通屏幕边缘，底部一圆就在两侧各切出一个灰底缺口，看着像渲染错误（底部导航是整条直角通栏，现在两处一致）。实测改完 x=0 到 x=1079 的蓝→灰分界都在 y=286，四角齐平。
- **记录本段后自动停表并归零**：`MetroV2ViewModel.markLap()` 末尾直接调 `clearTiming()`。注意 `clearTiming()` 不是把 `Timing` 清零，而是 `Timing(elapsed = 最后一条记录的累计时间)`：界面上「当前计时」回 00:00，但整场实测的累计时间轴不回退（分段记录页的「累计 X 秒」才不会倒退）。`lastLapMillis` 同步设为该累计值，下一段计时仍从 0 起算。
- **计时按钮文案**：`MetroV2Activity` 的 `timer.text` 判据从 `it.elapsed > 0` 改成 `model.currentLapMillis() > 0`。否则记录完（内部 elapsed 仍等于累计值、当前段为 0）会显示「继续计时」，看着像没清空。
- **主蓝按钮禁用态**：新增 `res/color/qq_primary_button_bg.xml` / `qq_primary_button_text.xml`（禁用 → `qq_line` 底 + `qq_muted` 字），挂到 `QqChipButton.Primary` 与 `QqWideButton`。之前 `backgroundTint` 是纯色，按钮 `isEnabled=false` 也照旧亮蓝，禁用了看不出来；也不能退成软蓝，会和次级按钮撞色。
- **彻底取消夜间模式**：
  - 删掉整个 `res/values-night/`（`colors.xml` + `themes.xml`）。
  - `Base.Theme.Subway` 的 parent 从 `Theme.Material3.DayNight.NoActionBar` 改成 `Theme.Material3.Light.NoActionBar`，并加 `android:forceDarkAllowed=false`（防系统强制反色）。
  - `MetroApp.onCreate()` 里 `AppCompatDelegate.setDefaultNightMode(MODE_NIGHT_NO)`，系统切深色也不变。
  - 删掉 `MetroTools.chooseTheme()` / `MetroTools.applyTheme()`，抽屉里「白天 / 夜晚」行与底部「夜间」格一并删除（底部只剩 设置 / 关于）。
  - `SubwayMapView.onPageFinished` 固定注入 `dataset.theme = 'light'`，不再按 `night_mode` 判断。
- **设置页改名**：`activity_amap_key.xml` → `activity_setting.xml`，`AmapKeyActivity` → `SettingActivity`（文件、类名、Manifest、`MainActivity` 引用同步），页面标题改为「设置」。抽屉里原有的「高德 API Key」行仍指向这一页。
- 验证截图：`rebuild/131_night_device_main.png`（系统深色下仍是浅色）、`132_drawer_nonight.png`（抽屉无夜间入口）、`133_setting_page.png`（设置页 + 直角标题栏）、`135_editor_corner.png`（编辑页四角齐平）、`136_timing_running.png` → `137_after_record.png`（记录后 00:00 / 开始计时）、`138_crop.png`（记录本段置灰）、`139/140`（历史行程 / 地图页浅色）。

## 剩余对齐增量（后续迭代）

- 覆盖预览地图为自绘 View（双指缩放 / 单指拖动已保留），线路几何为示意图而非真实底图。
- `GraphicsViewUtils.isColorBright` 随 `applyCellStyle` 一起失去调用点，可择机删除。
- `ic_moon` 随夜间入口一起失去引用，可择机删除。

## UI 设计目标

参考 QQ 的界面语言，不参考紫色 Material 配色：

- 单一蓝色强调色
- 浅灰页面背景
- 白色无边框卡片
- 信息密度适中
- 标题栏为纯色块，不用渐变
- 图标全部使用 Android vector drawable，不用 emoji，不用文字符号充当图标
- 保留原有地铁应用功能与卡片式内容组织

## 配色规范

| 用途 | 色值 |
| --- | --- |
| 主色 / 选中态 | `#12B7F5` |
| 主色按压 / 深蓝 | `#0096D6` |
| 浅蓝容器 | `#E1F4FF` |
| 标题栏纯色块 | `#EAF5FC` |
| 页面背景 | `#F5F6F8` |
| 卡片背景 | `#FFFFFF` |
| 主文字 | `#1A1A1A` |
| 次要文字 | `#8A8A8A` |
| 分割线 | `#ECECEC` |
| 危险操作（qq_danger） | `#E24B4A`（暗色 `#F06560`） |

只做浅色配色：不提供深色模式，也不跟随系统深色（见批次 H）。

## 间距规范

- 卡片内边距：上/左右约 14–16dp，底部 12dp
- 卡片间距：10dp
- 列表行高：56dp
- 字段行上下间距：8dp
- 底部三栏高度：66dp
- 卡片圆角：12–16dp
- 不使用描边；不使用明显阴影

## 全局结构

### 底部三栏

三个顶层页面：

1. 查询
2. 地图
3. 历史行程

底部三栏只在顶层页面显示；二级页面隐藏底栏，只保留返回按钮与标题。

### 右滑菜单

- 菜单从屏幕右侧滑出，使用 `DrawerLayout` + `Gravity.END`
- 不提供菜单按钮，不通过标题点击打开
- 打开方式仅为用户右滑
- 抽屉内容：
  - 顶部资料卡：头像、名称、编辑入口
  - 功能列表：城市详情、站点信息、选择地图、站点打卡、通勤距离、收藏管理、站点探测器、高德 API Key、覆盖与打卡预览、地图编辑与实测
  - 底部：设置、关于

### 标题栏

- 状态栏与标题栏使用同一个纯色浅蓝色块 `#EAF5FC`
- 不使用渐变
- 查询页：左侧头像 + 居中标题「地铁线路规划器」
- 地图页：左侧标题「地图」+ 右侧网格入口
- 历史行程页：居中标题「历史行程」
- 二级页面：左侧返回箭头 + 居中标题
- 标题层级略突出：加粗、字号比正文大，但不使用阴影或渐变

## 卡片规范

- 全部卡片纯白、无边框
- 不使用 `stroke`
- MaterialCardView 使用 `strokeWidth=0dp`、低/零 elevation
- 统一圆角 12–16dp
- 卡片之间不强行拉伸；内容不足时允许页面留白

## 个人资料设置

头像和名称必须可设置：

- 右滑菜单资料卡显示当前头像与名称
- 资料卡提供「编辑」入口
- 菜单列表提供「编辑资料」
- 编辑资料页支持：
  - 更换头像
  - 修改名称
  - 保存
- 数据建议保存在 `SharedPreferences`，例如 `user_profile`
- 默认名称：`小兔糖糖_OvO`
- 默认头像：应用兔子图标

## 关于作者

关于作者界面保留作者信息，并增加链接：

- GitHub：`https://github.com/rabbitc999/MetroEditor`
- B 站空间：`https://space.bilibili.com/291318539`

### B 站跳转策略

安装哔哩哔哩客户端时可以直接跳转：

1. 优先尝试：
   - URI：`bilibili://space/291318539`
   - 包名：`tv.danmaku.bili`
2. 若客户端未安装或无法解析该 Intent，则回退到网页：
   - `https://space.bilibili.com/291318539`

Android 11+ 需要在 `AndroidManifest.xml` 中声明 `<queries>` 才能可靠查询客户端包名；这一步属于后续实现阶段，本轮不改代码。

## 界面清单

方案预览需覆盖以下界面：

### 顶层页面

1. 查询
2. 地图
3. 历史行程
4. 右滑菜单展开态

### 地图与线路

5. 城市详情
6. 站点信息
7. 选择地图
8. 路线详情
9. 线路详情

### 线路详情补充

一条线路可能包含多个方向（上行 / 下行 / 支线），线路详情页必须按"线路级 + 方向级"两层组织信息：

- 方向选择：线路详情顶部提供方向切换器（胶囊按钮列表，如"主线 · 开往 番禺广场 / 主线 · 开往 天河客运站 / 支线 · 开往 机场北"），选中态用 QQ 蓝强调
- 方向级信息（随所选方向切换）：当前方向终点、方向站点数、运营时间、当前 / 最大 / 最小发车间隔、小交路数量、限速区间、该方向的站点列表
- 线路级信息（所有方向共用）：线路名称、线路标签（主线 / 支线 / 快车等）、所属城市、开通时间、最高速度、编组信息、线路总长度、未来长度、当前 / 上限 / 下限拥挤度、运行功率、制动加速度、虚拟换乘、线路概览图、资料链接
- 支线的站点列表与主线的站点列表相互独立，按各自方向单独给出站序
- 概览图建议用虚线区分支线走向
- 切换方向时方向信息与站点列表联动刷新，线路级信息保持不变

线路详情页不能丢掉旧版信息，但不要把所有字段挤在一张长卡片里。应按信息类型分成独立卡片：

- 方向选择：方向切换器
- 方向信息：当前方向、方向站点数、运营时间、当前 / 最大 / 最小发车间隔、小交路数量、限速区间
- 线路信息：所属城市、开通时间、最高速度、编组信息、线路总长度、未来长度、当前 / 上限 / 下限拥挤度
- 技术参数：运行功率、制动加速度、虚拟换乘
- 线路概览图：保留地图容器，可压缩展示（虚线表示支线）
- 资料链接：保留维基百科等来源入口
- 站点列表：独立紧凑列表，随方向切换

概览、方向、线路、技术信息建议使用两列小卡片瓦片，而不是一长串 label/value 行；重要字段可以横向占满一行并用蓝色强调。

站点列表使用紧凑列表，不使用大图标卡片：

- 序号 + 站名 + 右侧换乘线路标签，共三部分
- 站名下方不放状态标签（换乘站/常规站/快车停靠站/未开通等状态文字一律不显示）
- 行高明显低于普通列表卡片（单行，约 32px）
- 换乘线路标签保留颜色、可点击语义
- 长按设点、点击换乘站跳转的交互说明必须保留

### 城市详情补充

城市详情页内容必须与旧版一致，不能删减，包含三张卡片：

- 城市信息：城市名称、线路数、目前总里程、未来总里程、文件版本、更新日期、运营公司
- 计价规则：里程分段票价表（可上下滑动查看完整规则），样式上使用分隔行列表
- 线路列表：每行 = 线路颜色色块（支持多色块）+ 线路名称 + 线路长度 + 标签（支线/环线等），点击查看详情、长按进入线路详情页

### 打卡 Markdown 保存

打卡记录必须支持导出为 Markdown 文档保存：

- 站点打卡页提供"导出打卡"卡片：导出格式固定为 Markdown（.md），显示最近导出的文件名，提供"导出全部"与"导出本月"两个操作
- 导出内容包括站点、日期、时间、备注与照片列表
- 新增打卡的备注输入框标注"支持 Markdown"，导出文档时保留加粗、列表等 Markdown 格式
- 导出文件命名建议：`打卡记录_YYYY-MM.md`

### 构建与实现约定

- 构建命令：`JAVA_HOME="C:/Program Files/Android/Android Studio/jbr" ./gradlew.bat assembleDebug -x lint`（环境变量 JAVA_HOME 指向无效的 jdk-22/bin，必须显式覆盖）
- 界面一律用 XML 布局与 drawable 定义，Java/Kotlin 代码只做 findViewById 与逻辑绑定，禁止在代码里 new View 或硬编码样式/颜色
- 菜单仅右滑打开（DrawerLayout + Gravity.END），标题与任何按钮不再绑定菜单开合
- 底部三栏已全量接入：`BottomNavHelper.attach(activity, selectedId)`，查询（MainActivity）/ 地图（MapViewActivity）/ 历史行程（TripHistoryActivity）三个布局都 include `bottom_nav`，切换为 CLEAR_TOP + SINGLE_TOP 跳转
- 手势导航设备右缘滑动默认触发系统返回：MainActivity 已通过 `setSystemGestureExclusionRects` 声明右缘 24dp×200dp 排除区（系统上限 200dp，超出会被整体忽略），保证右滑开菜单优先
- Material3 下给按钮样式设色必须用无命名空间的 `backgroundTint`（`<item name="backgroundTint">`），`android:backgroundTint` 会被忽略
- 分段记录与审核地图修订列表已实现分页（PAGE_SIZE=20，`item_page_bar.xml` 页码条），打卡记录 Markdown 导出见 `CheckInMarkdownExporter`
- 方向选择器：`DirectionInfoActivity` 后台为每个方向渲染独立站点列表（LoadResult.directionDisplayLists），多于一个方向时显示 `directionSelectorCard` 胶囊切换行

## 视觉扁平化与列表规范

- 整体扁平化：卡片圆角 12px、内边距收紧；列表行高约 44px；列表图标 30px；色块/标签缩小
- 长文本输入（打卡备注、小作文等）不使用左右分栏的 label/value 行：标签独立一行在上方，输入内容用占满整行的灰色圆角文本块展示
- 分段记录与审核地图修订的记录列表必须分页显示：每页 20 条，列表底部显示页码条（上一页 / 第 X / N 页 · 每页 20 条 / 下一页）
- 选择地图等界面的操作按钮（导入/导出/刷新/电脑同步/编辑 v2 地图/现场计时）使用小号胶囊按钮并收进对应卡片内，不使用占满整行的大按钮堆叠

### 各界面内容对齐旧版

新 UI 重新设计视觉，但各界面内容必须与旧版一致，不能删减功能与字段：

- 查询页：起终点输入 + 交换；策略两行（最短时间 / 最少换乘 / 更多选项 → 收藏路线 / 最不拥挤 / 随机路线 / 最短距离 / 氪金路线 / 自定义权重）；收藏路线（长按管理标签，点击填入查询）；附近站点（点击填起点、长按填终点）；查询结果统计（用时 / 距离 / 换乘 / 票价）+ 温馨建议 + 高德导航；乘车路线分段 + 路线详情按钮
- 历史行程：按起点、终点或模式搜索；行内容 = 起终点 + 日期时间 + 模式 + 统计标签（公里 / 分钟 / 换乘 / 票价）+ 删除；点击整行回填查询
- 地图页：地图信息（长按选点）+ 重置路线 + 路线详情；线路图例（多色块 + 标签 + 长度，长按进线路详情）
- 站点信息：站点名称、坐标（经纬度）、所属线路（彩色标签）、换乘线路（A ↔ B）、站点状态、虚拟换乘、无障碍设施、收藏信息、打卡信息
- 路线详情：摘要统计（用时 / 距离 / 换乘 / 票价）+ 分段卡片 + 步骤化站点列表（进站 / 等待 / 发车 / 下车 / 换乘 / 出站，含时间与公里数）
- 站点打卡：操作（任务链 / 清空 / 新增）、记录行（城市 + 站名 + 时间 + 日期 + 备注 + 修改/删除）、导出打卡（Markdown）
- 新增打卡：站名（城市）、打卡日期（点击修改）、备注（支持 Markdown）、小作文（加粗 / 斜体 / 标题）、照片（添加多图 / 拍照 / 清空图片）
- 通勤距离：住处位置（或输入家最近地铁站 + 步行距离 + 使用当前 GPS 获取）、公司位置、计算结果统计 + 分段、批量计算（序号 / 站点 / 距离 / 时间 / 路费表 + 导出 CSV）
- 收藏管理：收藏行（标签（起点 → 终点））、点击修改/删除、长按上移/下移/修改/删除、编辑字段（起点站 / 终点站 / 标签可选）
- 多站点任务链：起终点 + 选择中间待打卡站点 + 生成任务链；步骤卡片（线路分段 + 打卡此站按钮）
- 站点探测器：搜索半径（米，1–50000）+ 开始探测；结果行 = 站名 + 距离 + 选择站点 / 站点打卡
- 高德 API Key：说明文案、Key 输入（密码模式）、当前状态、保存 / 清空
- 覆盖与打卡预览：已测区间统计（含复测）、图例（蓝线已测 / 紫线复测 / 橙点打卡）、地图、各线路测量进度列表
- 地图编辑与实测：测量对象（区间 / 换乘，含地图原值）、当前计时（开始 / 停止 / 清空 / 记录本段 / 下一段）、记录与审核（分段记录 / 审核并保存地图）、地图工具（覆盖与打卡预览 / 站点探测器）
- 分段记录：搜索（线路 / 方向 / 站名）、行 = 序号 + 区间 + 累计秒数 + 样本数 + 可编辑秒数 + 删除、保存修改 / 取消
- 审核地图修订：搜索、变更行 = 线路 · 区间 + 默认 → 实测值（中位数/样本）+ 区间范围 + 次数 + 采用值、启用所选 / 取消
- 选择地图：导入 / 导出、文件列表（[已保存] / [内置] 前缀，单击选中、长按重命名/删除）、刷新、电脑同步（IP + 端口）、编辑 v2 地图 / 现场计时

### 打卡与行程

10. 站点打卡
11. 新增打卡
12. 通勤距离
13. 收藏管理
14. 多站点任务链

### 工具与设置

15. 站点探测器
16. 高德 API Key
17. 覆盖与打卡预览
18. 地图编辑与实测
19. 分段记录
20. 审核地图修订
21. 关于作者
22. 头像与名称设置

## 后续实现前检查

- 清理或完成当前源码中的底部导航半成品
- 替换紫色主题为 QQ 蓝
- 移除卡片描边
- 接入底部三栏与右滑菜单
- 实现个人资料设置
- 实现关于作者的 GitHub / B 站跳转
- 构建 full / lite
- 在模拟器逐页截图验证
