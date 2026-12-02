package com.rabbitc.subway.jd.parse

import kotlinx.serialization.Serializable

/**
 * 个人信息配置：招呼语/简历定制的数据源，可 JSON 持久化（profile.json）。
 *
 * 招呼语「附加个人信息」= 从 [strengths]/[projects]/[workExperience] 按 JD 方向
 * 挑选事实；偏好行业/标签用于附加分与 AI 强调重点；求职期望喂给字段匹配评分。
 */
@Serializable
data class UserProfile(
    // 基本信息
    val name: String = "小兔糖糖_OvO",
    val phone: String = "199-6623-6803",
    val email: String = "rabbitc999@outlook.com",
    val major: String = "计算机科学与技术",
    val degree: String = "本科",
    val graduationYear: Int = 2026,
    val github: String = "rabbitc999",
    /** 工作经验年数（简历头部 workyears，可自定义，如「应届」「1 年」）。 */
    val workYears: String = "应届",
    // 求职期望（喂给字段匹配评分 match 口径）
    val expectCity: String? = "深圳",
    val expectSalary: String? = "10-20K",
    val expectExperience: String? = "1-3年",
    val expectEducation: String? = "本科",
    val expectKeywords: String? = "嵌入式",
    // 偏好行业 / 标签
    val preferredIndustries: List<String> = listOf("智能硬件", "消费电子", "机器人"),
    val preferredTags: List<String> = listOf("双休", "五险一金", "带薪年假"),
    // 个人优势（简历「个人优势」段，按方向排序由 AI 决定）
    val strengths: List<String> = listOf(
        "MCU平台与驱动：熟悉 STM32、ESP32-S3 等 Cortex-M 平台；能用 C/C++ 和 FreeRTOS 开发，也了解 RT-Thread、CMSIS-RTX5/6 等实时系统；写过 USART/SPI/I2C/CAN 驱动和 DMA 空闲中断收发；能读寄存器定位时序和电平问题。",
        "RTOS与实时性：熟悉 FreeRTOS 的任务划分、优先级与时间片、中断与临界区管理；在 STM32H7 和 K230 双核平台上，按实时性把雷达采集、PID 控制和视觉解析拆成不同任务。",
        "Linux应用与交叉编译：Qt/C++ 跑在 RK3566 的 Debian 上；交叉编译和 systemd 部署写成脚本一条命令跑完。",
        "编译器与工具链：写过解析器生成器 HareParse（支持 9 种目标语言与 16 种分析模式），配套语言 Lepus 与 8086 风格多核虚拟机 Hydra86。",
        "技能标签：C, C++, Python, Rust, Qt, FreeRTOS, STM32, Linux, Git",
    ),
    // 项目集（招呼语/简历按 JD 挑选 1~3 个）
    val projects: List<ProjectFact> = ProjectFact.defaults(),
    // 工作经历
    val workExperience: List<WorkEntry> = listOf(
        WorkEntry(
            company = "深圳市叁生造物科技有限公司",
            role = "嵌入式助理工程师",
            period = "2026年08月 - 2026年11月",
            summary = "产品软件方向，独立负责触摸屏 HMI 和切片软件适配两条线；2026 年 11 月公司经营终止、团队解散，属非个人原因离职。",
        ),
    ),
    // 教育
    val educationEntries: List<WorkEntry> = listOf(
        WorkEntry(
            company = "安徽新华学院",
            role = "计算机科学与技术 · 本科",
            period = "2022年09月 - 2026年07月",
            summary = "主修：单片机原理及应用(94)、C 语言程序设计(96)、数字逻辑电路(84)；TI 杯电子设计大赛安徽省二等奖、CMC 数学竞赛安徽省三等奖；软考程序员。",
        ),
    ),
    // 招呼语方向素材（可覆盖；key = direction）
    val directionFacts: Map<String, List<String>> = mapOf(
        "embedded" to listOf(
            "在校做的是 STM32H7 双核智能车：FreeRTOS 上按实时性拆任务，DMA 双缓冲加环形 FIFO 做到 115200bps 和 426800bps 两路零丢包，控制周期 80ms 以内，27 类路标识别。",
            "实习时独立做过 3D 打印机的触摸屏 HMI：Qt/C++ 跑在 RK3566 的 Debian 上，Qt 5.15 连 WebSockets 一起交叉编译，systemd 服务化上机，八种语言。",
        ),
        "compiler" to listOf(
            "自己写过解析器生成器 HareParse：一份文法生成词法器、解析器和可构建工程，支持 9 种目标语言与 16 种分析模式，默认 C++17 + IELR(1)，每次生成附冲突明细。",
            "配套做了一门语言 Lepus 和一个 8086 风格多核虚拟机 Hydra86：分层依赖由脚本强制单向，产物是单个可执行文件。",
        ),
        "ai" to listOf(
            "做过一个本地优先的 AI 应用（Android + 本地 SQLite），服务端不保存聊天记录；另外用 MCP 和 Skill 工具链把 AI Agent 接到硬件调试器上，让它能直接读目标板状态。",
            "写过 AGENTS.md 约束 AI 的改动边界：HareParse 里定死文法必须完整、禁止用大正则糊弄词法、解析驱动必须内嵌进生成物，34 万行代码按这三条约束产出。",
        ),
        "backend" to listOf(
            "项目里用 Spring MVC 写过接口，MyBatis 写数据层；自己实现过一个注解驱动的后台框架 ipage：给实体字段标注解，靠反射解析出表结构、关联关系和聚合字段，自动生成 SQL 和 HTML 表单、表格，做过成绩管理和宿舍管理两套系统。",
            "Swing 桌面端做过物流管理系统，事件监听和主界面是我写的；代码习惯是先想清楚数据结构和接口再动手，有一份 36 页的设计文档能拿出来看。",
        ),
        "general" to listOf(
            "在校做的是 STM32H7 双核智能车：FreeRTOS 按实时性拆任务，两路串口零丢包，控制周期 80ms 以内，27 类路标识别。",
            "实习时独立做过 3D 打印机的整机触摸屏：Qt/C++ 跑在 RK3566 的 Debian 上，交叉编译和 systemd 部署写成脚本一条命令跑完。",
        ),
    ),
    val directionClosing: Map<String, String> = mapOf(
        "embedded" to "如果岗位偏固件或驱动这块，我能直接聊；偏 Linux 应用我也做过。",
        "compiler" to "如果岗位偏编译器前端或工具链，前面那块能直接展开。",
        "ai" to "如果岗位偏 Agent 落地或工具链，我手上这套能拿来说。",
        "backend" to "如果岗位看的是工程能力和学习速度，这块能聊；",
        "general" to "如果岗位偏固件或者 Linux 应用，两边我都能聊。",
    ),
) {
    /** 项目集条目。 */
    @Serializable
    data class ProjectFact(
        val name: String,
        val summary: String,
        val points: List<String>,
        val tags: List<String> = emptyList(),
        val repo: String? = null,
    ) {
        companion object {
            /** 默认项目集（源自主简历，全部真实数字，不编）。 */
            fun defaults() = listOf(
                ProjectFact(
                    name = "STM32H7 多任务智能车主控",
                    summary = "双核异构主控（STM32H7 + K230）的毕业设计智能车。",
                    points = listOf(
                        "FreeRTOS 按实时性划分雷达采集、PID 控制、无线接收、视觉解析等任务",
                        "DMA 双缓冲 + 环形 FIFO + 空闲中断：与 K230（115200bps）及激光雷达（426800bps）零丢包并发通信",
                        "融合激光雷达与 IMU 航向角做位置式 PID 四轮差速自主避障，控制周期 < 80ms",
                        "27 类路标准确识别，毕业设计获评优秀",
                    ),
                    tags = listOf("STM32", "FreeRTOS", "MCU", "DMA", "PID", "嵌入式", "裸机", "单片机", "RTOS", "驱动"),
                    repo = "https://github.com/rabbitc999/STM32H7-SmartCar",
                ),
                ProjectFact(
                    name = "3D打印机触摸屏HMI适配",
                    summary = "主导的 Qt Widgets / C++ 整机触摸屏，主控 RK3566 跑 Debian Linux。",
                    points = listOf(
                        "通过 Moonraker 的 HTTP/WebSocket 和 Klipper 通信，界面每 2s 拉取温度/层数/进度/打印状态",
                        "命令区分提交/受理/设备确认三段，断线后停止刷新并提示数据过期",
                        "Shell 脚本串起 aarch64 交叉编译、打包、scp 上传与 systemd 服务重启",
                        "内置八种语言，配置用 TOML",
                    ),
                    tags = listOf("Linux", "Qt", "C++", "交叉编译", "systemd", "WebSocket", "嵌入式", "HMI"),
                ),
                ProjectFact(
                    name = "Klippy-Rust 配置层重构",
                    summary = "把主机侧 CFG 解析、配置读写和宏模板预渲染从 Python 迁到 Rust。",
                    points = listOf(
                        "CFG 配置文件 AES 加密；CFG 用 LALR(1) 解析器做语法分析",
                        "全程 Agent 开发，AGENTS.md 要求禁止 unwrap/panic，保证可恢复错误被处理",
                    ),
                    tags = listOf("Rust", "解析器", "LALR", "编译器", "词法", "语法分析"),
                ),
                ProjectFact(
                    name = "HareParse + Lepus + Hydra86",
                    summary = "解析器生成器 + 自设计语言 + 8086 风格多核虚拟机。",
                    points = listOf(
                        "一份文法生成词法器、解析器和可构建工程，支持 9 种目标语言与 16 种分析模式",
                        "默认 C++17 + IELR(1)，每次生成附冲突明细；分层依赖由脚本强制单向",
                    ),
                    tags = listOf("编译器", "AST", "LLVM", "代码生成", "DSL", "汇编", "链接器"),
                ),
                ProjectFact(
                    name = "本地优先 AI 应用 + Agent 工具链",
                    summary = "Android + 本地 SQLite 的 AI 应用（服务端不保存聊天记录）；MCP/Skill 把 AI Agent 接到硬件调试器上。",
                    points = listOf(
                        "Agent 可直接读目标板状态（调试器集成）",
                        "用 AGENTS.md 约束 AI 改动边界，34 万行代码按约束产出",
                    ),
                    tags = listOf("Agent", "LLM", "大模型", "MCP", "RAG", "prompt", "推理"),
                ),
                ProjectFact(
                    name = "Java 实训系统（ipage 框架）",
                    summary = "注解驱动的后台框架 ipage + 成绩管理/宿舍管理两套系统。",
                    points = listOf(
                        "给实体字段标注解，反射解析表结构、关联关系与聚合字段，自动生成 SQL 和 HTML 表单",
                        "Spring MVC 接口 + MyBatis 数据层；Swing 桌面物流管理系统",
                    ),
                    tags = listOf("Java", "Spring", "SpringBoot", "MyBatis", "Redis", "MySQL", "MVC", "微服务", "JVM"),
                ),
            )
        }
    }

    /** 工作/教育经历条目。 */
    @Serializable
    data class WorkEntry(
        val company: String,
        val role: String,
        val period: String,
        val summary: String,
    )
}
