package com.rabbitc.subway.jd.commute

import android.content.Context
import android.text.TextUtils
import com.rabbitc.subway.data.DataCache
import com.rabbitc.subway.utils.AmapGeo
import com.rabbitc.subway.utils.CoordinateUtils
import com.rabbitc.subway.utils.LocationHelper
import com.rabbitc.subway.utils.StationUtils

/**
 * 一条 JD 的通勤结论（含两端步行），供评分与详情页展示。
 *
 * [ok] 为 true 表示「家 → 公司所在站」的地铁行程算出来了；[cityMatched] 为 false
 * 表示 JD 城市与当前加载的地铁数据不一致，此时哪怕算出数值也不可信。
 */
data class JdCommute(
    val homeStation: String = "",
    val companyStation: String = "",
    val walkToStationMeters: Double = 0.0,
    val walkFromStationMeters: Double = 0.0,
    val metroMinutes: Double = 0.0,
    val totalMinutes: Double = 0.0,
    val transfers: Int = 0,
    val fare: Double = 0.0,
    val stationKm: Double = 0.0,
    val homeToCompanyKm: Double = 0.0,
    val routeDesc: String = "",
    val ok: Boolean = false,
    val cityMatched: Boolean = true,
    val message: String = "",
)

/**
 * JD ↔ 通勤解析器：把 JD 里的「城市·区·商圈」落到地铁站，再算家到该站的通勤。
 *
 * 落点策略（三级）：
 * 1. 高德 POI/地理编码（有 `amap_api_key` 时启用，最准）：`区+商圈` → 坐标 → 最近站；
 * 2. 站点名直配：商圈或区名里直接出现地铁站名（如「科技园」命中「高新园」以外的同名站）；
 * 3. 都失败则返回失败结论，由 UI 提示手填公司最近站（[resolveToStation]）。
 *
 * 住处侧沿用「通勤距离」页的 `commute_settings`（home_station / home_distance /
 * home_lon / home_lat），步行速度与膨胀系数也走同一套配置，保证口径一致。
 *
 * 网络与建图都有阻塞，**必须在后台线程调用**。
 */
class JdCommuteResolver(private val context: Context) {

    /** 公司落点：站名 + 直线距离 + 坐标（坐标可能为 NaN）。 */
    private data class Place(
        val station: String,
        val straightMeters: Double,
        val lon: Double,
        val lat: Double,
    )

    private data class Home(
        val station: String,
        val walkingMeters: Double,
        val lon: Double,
        val lat: Double,
    ) {
        val hasCoord: Boolean get() = !lon.isNaN() && !lat.isNaN()
    }

    // ==================== 对外入口 ====================

    /** 按 JD 的「城市·区·商圈」解析通勤。 */
    fun resolve(city: String?, district: String?, area: String?): JdCommute {
        val home = loadHome()
            ?: return JdCommute(message = "未配置住处：请到「设置 → 住处位置」填最近地铁站")
        val loadedCity = DataCache.getInstance().keyCity ?: ""
        val cityMatched = cityMatched(loadedCity, city)

        val place = resolveCompany(city, district, area)
            ?: return JdCommute(
                homeStation = home.station,
                cityMatched = cityMatched,
                message = if (cityMatched) "公司位置定位失败（高德无结果/额度用尽）：点「手填公司站」直接指定，或改用「手填分钟」"
                else "当前加载的是${loadedCity}地铁数据，JD 城市为${city.orEmpty()}：切城市、手填公司站，或直接用「手填分钟」",
            )

        if (!cityMatched) {
            // 城市不符时不强行套用本地路网，只回填公司站，供用户切城市后重算
            return JdCommute(
                homeStation = home.station,
                companyStation = place.station,
                walkFromStationMeters = place.straightMeters,
                cityMatched = false,
                message = "当前加载的是${loadedCity}地铁数据，JD 城市为${city.orEmpty()}；切换到对应城市后可重算",
            )
        }
        return combine(home, place)
    }

    /** 手动指定公司最近地铁站（POI 定位失败时的兜底，也用于人工修正）。 */
    fun resolveToStation(companyStation: String, straightMeters: Double = 0.0): JdCommute {
        val home = loadHome()
            ?: return JdCommute(message = "未配置住处：请到「设置 → 住处位置」填最近地铁站")
        val place = Place(companyStation, straightMeters, Double.NaN, Double.NaN)
        return combine(home, place)
    }

    // ==================== 内部实现 ====================

    private fun combine(home: Home, place: Place): JdCommute {
        val prefs = context.getSharedPreferences(PREFS_COMMUTE, Context.MODE_PRIVATE)
        val walkSpeed = AmapGeo.walkSpeed(prefs).toDouble()
        val inflate = AmapGeo.walkInflate(prefs).toDouble()

        // 住处侧：手填站优先，否则用 GPS 就近站
        var homeStation = home.station
        var walkTo = home.walkingMeters
        var homeLon = home.lon
        var homeLat = home.lat
        if (TextUtils.isEmpty(homeStation)) {
            if (!home.hasCoord) return JdCommute(message = "未配置住处：请到「设置 → 住处位置」填最近地铁站")
            val nearest = LocationHelper.findNearestStationGcj(homeLon, homeLat)
                ?: return JdCommute(message = "本地无站点坐标，无法定位住处最近站")
            homeStation = nearest.name
            walkTo = AmapGeo.inflateWalkMeters(nearest.distanceMeters, inflate.toFloat()).toDouble()
        }

        // 公司侧步行：直线 × 膨胀系数
        val walkFrom = if (place.straightMeters > 0)
            AmapGeo.inflateWalkMeters(place.straightMeters, inflate.toFloat()).toDouble()
        else 0.0

        // 家 → 公司直线距离（纯步行模式口径）
        val straightKm = if (homeLon.isNaN() || place.lon.isNaN()) {
            // 拿不到两端坐标时退化用站点里程，宁可保守也不编数字
            0.0
        } else {
            CoordinateUtils.haversineDistance(homeLon, homeLat, place.lon, place.lat) * inflate / 1000.0
        }

        val engine = CommuteEngine.create(context)
            ?: return JdCommute(
                homeStation = homeStation,
                companyStation = place.station,
                message = "本地没有可用的地铁数据（所在城市没地铁？）：用「手填分钟」直接填通勤时间",
            )

        val leg = engine.leg(homeStation, place.station)
        val walkMinutes = (walkTo + walkFrom) / walkSpeed.coerceAtLeast(1.0)

        // 家到公司总里程：优先真实直线距离，退化时用「步行 + 地铁里程」
        val totalKm = if (straightKm > 0) straightKm else walkTo / 1000.0 + leg.km + walkFrom / 1000.0

        return JdCommute(
            homeStation = homeStation,
            companyStation = place.station,
            walkToStationMeters = walkTo,
            walkFromStationMeters = walkFrom,
            metroMinutes = leg.minutes,
            totalMinutes = leg.minutes + walkMinutes,
            transfers = leg.transfers,
            fare = leg.fare,
            stationKm = leg.km,
            homeToCompanyKm = totalKm,
            routeDesc = leg.routeDesc,
            ok = leg.found,
            message = if (leg.found) "" else "两地之间未找到可用地铁路线",
        )
    }

    /** 公司落点：高德优先，失败退化到站名直配。 */
    private fun resolveCompany(city: String?, district: String?, area: String?): Place? {
        val cityName = normalizeCity(city)
        val key = apiKey()
        if (key.isNotEmpty()) {
            val query = buildString {
                if (!TextUtils.isEmpty(area)) append(area)
                else if (!TextUtils.isEmpty(district)) append(district)
            }
            if (query.isNotEmpty()) {
                val coord = try {
                    AmapGeo.resolveAddress(query, cityName, key)
                } catch (e: Exception) {
                    null
                }
                if (coord != null && coord.size >= 2) {
                    val nearest = LocationHelper.findNearestStationGcj(coord[0], coord[1])
                    if (nearest != null) return Place(nearest.name, nearest.distanceMeters, coord[0], coord[1])
                }
            }
        }
        // 站名直配：商圈/区名里出现的站名，取最长匹配
        val text = listOfNotNull(area, district).joinToString("")
        if (text.isNotEmpty()) {
            val hit = StationUtils.getActiveStationList()
                .filter { it.length >= 2 && text.contains(it) }
                .maxByOrNull { it.length }
            if (hit != null) {
                val c = DataCache.getInstance().stationCoords?.get(hit)
                return Place(hit, 0.0, c?.getOrNull(0) ?: Double.NaN, c?.getOrNull(1) ?: Double.NaN)
            }
        }
        return null
    }

    private fun loadHome(): Home? {
        val p = context.getSharedPreferences(PREFS_COMMUTE, Context.MODE_PRIVATE)
        val station = p.getString("home_station", "").orEmpty().trim()
        val meters = p.getString("home_distance", "").orEmpty().trim().toDoubleOrNull() ?: 0.0
        val lon = p.getString("home_lon", "").orEmpty().trim().toDoubleOrNull() ?: Double.NaN
        val lat = p.getString("home_lat", "").orEmpty().trim().toDoubleOrNull() ?: Double.NaN
        if (station.isEmpty() && lon.isNaN()) return null
        return Home(station, meters, lon, lat)
    }

    private fun apiKey(): String =
        context.getSharedPreferences("amap_settings", Context.MODE_PRIVATE)
            .getString("amap_api_key", "").orEmpty().trim()

    companion object {
        private const val PREFS_COMMUTE = "commute_settings"

        /** 去掉「市」「地铁」等后缀再比，兼容「深圳」「深圳市」「深圳地铁」。 */
        fun normalizeCity(raw: String?): String {
            var s = raw.orEmpty().trim()
            while (s.endsWith("地铁")) s = s.removeSuffix("地铁")
            while (s.endsWith("市")) s = s.removeSuffix("市")
            return s
        }

        /** JD 城市与当前加载城市是否一致；任一侧缺失时视为一致（不阻塞评分）。 */
        fun cityMatched(loadedCity: String?, jdCity: String?): Boolean {
            val a = normalizeCity(loadedCity)
            val b = normalizeCity(jdCity)
            if (a.isEmpty() || b.isEmpty()) return true
            return a == b
        }
    }
}
