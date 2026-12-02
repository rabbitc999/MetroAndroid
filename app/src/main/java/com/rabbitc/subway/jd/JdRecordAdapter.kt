package com.rabbitc.subway.jd

import android.content.Context
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import android.widget.BaseAdapter
import android.widget.TextView
import com.rabbitc.subway.R

/**
 * 档案列表适配器：一行一个 JD，右侧带评分与投递状态。
 *
 * 只读快照，数据变更由 [JdListActivity] 重新 [submit] 触发刷新。
 */
class JdRecordAdapter(private val context: Context) : BaseAdapter() {

    private val rows = ArrayList<JdRecord>()

    fun submit(list: List<JdRecord>) {
        rows.clear()
        rows.addAll(list)
        notifyDataSetChanged()
    }

    override fun getCount(): Int = rows.size

    override fun getItem(position: Int): JdRecord = rows[position]

    override fun getItemId(position: Int): Long = position.toLong()

    override fun getView(position: Int, convertView: View?, parent: ViewGroup?): View {
        val view = convertView
            ?: LayoutInflater.from(context).inflate(R.layout.item_jd_record, parent, false)
        val r = rows[position]

        view.findViewById<TextView>(R.id.itemJdTitle).text = r.title.ifBlank { "（未识别到职位名）" }
        view.findViewById<TextView>(R.id.itemJdSalary).text = r.salary
        view.findViewById<TextView>(R.id.itemJdCompany).text = buildString {
            val company = r.company
            if (company.isNotBlank()) append(company)
            val stage = JdUi.stageLabel(r.fields.companyStage)
            if (stage.isNotEmpty()) append(" ").append(stage)
            val scale = r.fields.companyScale
            if (!scale.isNullOrBlank()) append(" · ").append(scale)
            if (isEmpty()) append("（未识别到公司）")
        }
        view.findViewById<TextView>(R.id.itemJdLocation).text =
            r.location.ifBlank { "位置未识别" }
        view.findViewById<TextView>(R.id.itemJdScore).text = if (r.scoreTotal <= 0.0) {
            "未评分"
        } else {
            "${fmt(r.scoreTotal)} 分 · ${r.tier}"
        }
        val status = view.findViewById<TextView>(R.id.itemJdStatus)
        status.text = r.status
        status.visibility = if (r.status.isBlank()) View.GONE else View.VISIBLE
        return view
    }

    private fun fmt(v: Double): String =
        if (v == v.toLong().toDouble()) v.toLong().toString() else String.format("%.1f", v)
}
