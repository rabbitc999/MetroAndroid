# 07 · 手绘几何（layout）扩展方案

> 目标：让 `app/src/main/assets/map/<城市>地铁.json` 在**保持全部路由语义**的前提下，
> 能携带一份手绘线网几何，由 App 自己画；没带几何的图仍按现有算法画。
>
> 前置结论：**格式自研，不迁就任何第三方编辑器**。但导入工具会从现有手绘图
> （Metro Editor 导出）生成这套字段——手抄 400 多站不现实。

## 1. 两条铁律

**铁律一：语义层不动。**
`stations[]` / `lines{}` / `direction[]` / `station[].next` / `transfers` 等字段
一个都不改、不重排。新增字段全部是可选的 `layout`，`MetroGraph` 解析时完全无感知。
理由：几何错了顶多难看，语义错了会算错路、算错票价。

**铁律二：一套坐标系，二选一，不混用。**
经纬度等比投影得到的是「画面坐标」，手绘得到的是「世界坐标」，两者之间**没有**可靠的换算
（手绘图会为了排布拉伸）。所以判定粒度是**整个文件**：

| 文件状态 | 模式 | 坐标来源 |
|:---|:---|:---|
| 无顶层 `layout` | **投影模式**（现状） | `stations[].lon/lat` → `xScale/yScale` |
| 有顶层 `layout` | **手绘模式** | `stations[].layout.x/y`，恒等映射 |

不存在"一半手绘一半投影"的文件。某个城市没有手绘图？那份文件就别加 `layout`。

## 2. 字段设计

全部 snake_case，与既有 `key_city` / `platform_coord` 一致。

### 2.1 顶层 `layout`（可选，存在即开启手绘模式）

```jsonc
"layout": {
  "version": 1,
  "view": { "width": 6000, "height": 8000 },   // 可选；缺省由几何 bounds 推出
  "station": { "radius": 5, "stroke_width": 1.5, "fill": "#FFFFFF" },
  "label":   { "size": 12, "halo": 0.34, "weight": 600 },
  "line":    { "width": 10, "corner_radius": 30, "inner": 0.3, "casing": true },
  "basemap": { "provider": "none", "opacity": 0.72 }   // none | osm | amap | gray
}
```

- `station` / `label` / `line` 是**默认值**，供下级省略时取用。
- `view` 只影响"全图"时的画幅和留白，不影响几何。建议留，否则每次 fit 的构图会随几何变化。

### 2.2 `stations[i].layout`

```jsonc
{ "name": "罗湖", "lon": 114.11332, "lat": 22.528647,
  "layout": {
    "x": 4183, "y": 5405,
    "name_pos": { "x": 4202, "y": 5404 },
    "name_size": 12,
    "name_anchor": "start"
  } }
```

| 字段 | 必填 | 缺省 |
|:---|:---|:---|
| `x` / `y` | **是**（手绘模式） | — |
| `name_pos` | 否 | `{x, y - radius - size * 0.9}`，即现有"正上方居中"口径 |
| `name_size` | 否 | `layout.label.size` |
| `name_anchor` | 否 | `"middle"` |

`lon/lat` **保留**，路由、距离校验、地理检索都还要用。`x/y` 只是画图用的另一套值。

### 2.3 `lines[id].layout`

```jsonc
"layout": {
  "width": 10,
  "corner_radius": 30,
  "pattern": "default",       // default | railway | fastline | dashed
  "dash": null,               // "20 20"，仅 dashed / fastline 生效
  "inner": 0.3,               // 内芯占线宽比例，railway 用 0.8
  "closed": false,
  "z": 0                      // 同色共线时的压盖顺序，大者在上
}
```

### 2.4 `direction[i].layout.path`

这是整套扩展的核心：一条方向的可绘制折线。

```jsonc
"direction": [
  { "id": "SZ1_0", "start": "罗湖", "end": "机场东",
    "station": [ { "name": "罗湖", "next": 1.2 }, { "name": "国贸", "next": 0.98 } ],
    "layout": {
      "path": [
        { "ref": "罗湖" },                      // 引用站点坐标
        { "x": 4222, "y": 5482, "r": 30 },      // 自由拐点
        { "x": 4260, "y": 5520, "r": 30 },
        { "ref": "国贸" }
      ]
    }
  }
]
```

**点的两种形态**，二选一：

- `{"ref": "站名"}` —— 取该站 `layout.x/y`。方向语义（未来模式过滤、区间高亮、点击选站）
  全部依赖站序，所以**每个站都必须以 `ref` 出现一次**，不能省。
- `{"x": .., "y": .., "r": 30}` —— 站间拐点，`r` 可省（缺省取 `line.layout.corner_radius`）。

**同序约束**：`path` 中所有 `ref` 依次拼起来，必须与 `station[].name` **完全一致**。
这是唯一一条硬校验，`unify_maps.py` 会拦。

### 2.5 覆盖差异：必须先解决的现实问题

北京实测（路由 JSON vs 手绘图）：

| 项 | 数量 |
|:---|:---|
| 路由数据站点 / 线路 | 455 站 / 27 线 |
| 手绘图站点 / 有效线 | 428 站 / 34 线 |
| 两边都有 | 410 |
| **仅路由有**（手绘没画） | **45**（上清桥南、东小口、云岗、保福寺…多为未开通站） |
| 仅手绘有（无路由语义） | 17（亦庄 T1 有轨电车、林翠桥、朱房北…） |

那 45 个站在手绘模式下**没有坐标就画不出来**。解法不是运行时混用两套坐标，
而是**在导入工具里一次性把它们投影进世界坐标**：

1. 用手绘图里「同时有经纬度和 x/y」的站点做最小二乘标定，得到
   `(lon,lat) → (x,y)` 的仿射关系（北京实测残差中位数 0.79 单位，画布尺度几千，够用）；
2. 缺坐标的站按标定算出一个 `layout.x/y` 写进文件；
3. **产物里只有一套坐标**，铁律二不受影响。

反过来，那 17 个"只有图、没有数据"的站不导入、不绘制——画出来也点不了、算不了路。

### 2.6 坐标基准：两份手绘图实测都是 Web Mercator

用「同时有 `latLng` 和 `x/y` 的节点」做最小二乘标定，对比两种投影：

| 数据 | 裸经纬度拟合残差（中位） | **墨卡托拟合残差（中位）** | x / y 轴比例 |
|:---|:---|:---|:---|
| 港深（3530 点） | 2.2 单位 | **0.87 单位** | 502410.8 / 502409.5 |
| 北京（554 点） | 0.79 单位 | **1.16 单位** | 333744 / 333800 |

结论：x、y 两轴比例一致到 6 位有效数字，**不是"近似等比"，是同一套 Web Mercator 投影**。
这带来两个直接后果：

1. 站点补齐（§2.5）用墨卡托公式反推即可，残差 < 1.2 单位，肉眼看不出。
2. **可以挂真实底图**：在线瓦片本身就是 Web Mercator，把瓦片的经纬度范围过一遍同一个
   仿射变换就能严丝合缝贴上，不需要任何纠偏。`tools/netmap/viewer.html` 已实测
   OSM（WGS84）完全对齐。

注意坐标系差异：OSM 是 WGS84，与数据基准一致；高德/腾讯是 GCJ-02，直接叠会整体偏半个
街区。按视图中心算一次 `wgs2gcj` 偏移、整层平移即可（城市尺度内误差只有几米）。

还有一个坑：**高德瓦片自带地铁线和站点圆点**，`style=7` 和 `style=8` 都有，官方没有
"去地铁"的开关。实测叠上去会和自己的线网画成双线。两种处理：

- 整层灰度化（`grayscale` + 轻微提亮），把它自带的线路压成道路级别的灰底纹；
- 或直接换不含地铁的底图（Esri Light Gray Canvas：无键、无地铁、无注记）。

## 3. 回退规则（对应"path 不存在就走默认算法"）

| 情形 | 行为 |
|:---|:---|
| 文件无 `layout` | 完全走现状：lon/lat 等比投影 + Catmull-Rom 平滑 + 固定线宽 1.2 |
| 有 `layout`，方向**有** `path` | 手绘折线 + 圆角，**不做平滑**（45° 图被平滑就毁了） |
| 有 `layout`，方向**无** `path` | 该方向站点 `x/y` 直连，按 `corner_radius` 倒角 |
| `path` 与 `station[]` 站序不一致 | 忽略 `path`，降级为上一行，debug 日志告警 |
| `path` 里 `ref` 的站缺 `layout.x/y` | 跳过该点；若因此导致同序断裂 → 整条降级 |
| `line.layout` 缺字段 | 逐项回落 `layout.line` → 内置常量 |

换句话说：**path 是可选增强，缺了也有画得出来的一版**，不会白屏。

## 4. 渲染改造点（`app/src/main/assets/map.js`）

| 位置 | 现状 | 改法 |
|:---|:---|:---|
| `xScale/yScale`（约 L374） | `scaleLinear([minLon,maxLon] → [margin,size-margin])` | 手绘模式改成恒等 `v => v`；`size` 取 `view` 或 bounds；y 不再翻转 |
| `getCoord(name, lineId)`（约 L443） | 平台坐标 → 投影 | 手绘模式直接返回 `station.layout` |
| `generateSmoothPoints(pts, …)`（约 L527） | **一律** Catmull-Rom | 有 `path` 跳过平滑；无 path 用新增的 `roundedPath(pts, r)` |
| `strokeWidth: 1.2`（约 L545） | 固定线宽 | 取 `line.layout.width`，按 zoom 归一 |
| 站名（约 L830） | `x=d.x, y=d.y-LABEL_BASE_SIZE`，`middle` | 读 `name_pos/name_size/name_anchor`，补白色描边光晕 |

**额外必须加的一趟**：先给所有线画白色底描边，再统一上色，最后画站点。
否则两条同色线路共走廊时，后画那条的白底会把先画的线咬掉一道缝——这个坑在 viewer 里踩过。

**圆角还有两个收敛条件**（否则放大后像一串假虚线）：

1. 半径 clamp 到相邻段长的 45%；
2. 转向角 <10°（`cos > 0.985`）的折点直接连线，不 `arcTo`。手绘导出里直线段上也会
   每 20~40 单位打一个 `r=30` 的点，硬倒角会在相邻圆弧之间留缝。

## 5. 与路由 / 编辑器的隔离

| 环节 | 处理 |
|:---|:---|
| `MetroData` 等 Gson POJO | 未知字段自动忽略，**不加也能跑**；要用时再补 `Layout` POJO + `@SerializedName("layout")` |
| `MetroV2.forRouting` | 只做 link 数组、`formation` 拼接等归一化，**不要碰 `layout`**，原样透传 |
| `MetroV2.editableCopy` | **必须保留 `layout`**，否则编辑器保存一次手绘几何就没了 |
| `MetroGraph` | 零改动 |
| `tools/unify_maps.py` | 加 `check_layout()`：站序一致、坐标齐全且非 NaN、bounds 合理、`r` 非负 |
| `tools/calibrate_city.py` 等 | 全部只看 `next`/时间，不受影响 |

## 6. 导入工具（必需，否则没人愿意手抄）

`tools/import_layout.py`：读手绘图 JSON → 把几何写进 `<城市>地铁.json` 的 `layout`。

1. **站匹配**：先按站名精确；再按经纬度 200 m 内就近；剩余的落进 `layout_map.json` 人工表。
2. **线匹配**：按颜色最近邻（容差 28，两边是同一套色值只是写法不同）+ 站序 Jaccard 重合度取最高。
3. **方向装配**：对每个 `direction`，按 `station[]` 顺序在手绘折线上取点，站间拐点自动插值成
   `{"x","y","r"}`，站位置换成 `{"ref"}`。
4. `--check` 只校验不写盘；`--city 北京` 单城处理。

## 7. 验收

- 四城 `python tools/unify_maps.py --check` 通过；
- `MetroV2RoutingTest` 无回归（几何与路由解耦，理论上零影响）；
- 手绘模式下截图与 `tools/netmap/` 的成品图几何一致（同一份数据、两套渲染，逐段比对）；
- 没加 `layout` 的城市（上海、以及保持现状的广州）渲染结果**逐像素不变**。

## 8. 已知不做 / 后续

- **站名避让**：手绘模式仍完全尊重 `name_pos`，不做碰撞检测。密集换乘区是唯一观感短板，单独排期。
- **手绘图里多出来的站**（亦庄 T1 等 17 站）：不导入、不绘制。它们没有方向、没有区间距离，画出来只会是死点。
- **换乘站多平台坐标**：现在一站一个点。若某线在换乘站需要独立位置，再扩 `stations[].lines[].platform_layout`（与现有 `platform_coord` 同构）。
- **水位/边界/文字标注**：现有顶层 `zones` 等字段语义不同，不借用；真需要再单开 `layout.terrain[]`。

## 9. 工作量粗估

| 步骤 | 内容 | 量级 |
|:---|:---|:---|
| A | `map.js` 双模式 + 圆角折线 + casing 分层 | 中（约 200 行改动，风险集中在 `xScale` 一处） |
| B | `check_layout()` 校验 | 小 |
| C | `tools/import_layout.py` 导入器 | 中（站/线匹配是主要不确定性） |
| D | POJO + `MetroV2` 透传（为编辑器保存） | 小 |

先做 A + B 就能看图；C 决定能不能真正落地一份城市。
