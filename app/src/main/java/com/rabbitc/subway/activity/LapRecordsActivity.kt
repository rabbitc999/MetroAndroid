package com.rabbitc.subway.activity

import android.content.Intent
import android.os.Bundle
import android.text.Editable
import android.text.TextWatcher
import android.view.LayoutInflater
import android.view.View
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import com.google.gson.Gson
import com.rabbitc.subway.R
import java.util.Locale

/** 分段记录：独立页面查看、搜索、修改和删除实测分段，界面由 XML 定义。 */
class LapRecordsActivity : AppCompatActivity() {
    companion object {
        const val EXTRA_ROWS = "rows"
        const val EXTRA_RESULTS = "results"
        /** 每页展示的记录数（见 AGENTS.md 分页规范） */
        const val PAGE_SIZE = 20
    }

    private val gson = Gson()
    private var rows: MutableList<LapRow> = mutableListOf()
    private val inputs = mutableMapOf<Int, EditText>()
    private lateinit var searchInput: EditText
    private lateinit var listContainer: LinearLayout
    private var currentPage = 0

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        title = "分段记录"
        val json = intent.getStringExtra(EXTRA_ROWS).orEmpty()
        rows = runCatching {
            gson.fromJson(json, Array<LapRow>::class.java).toMutableList()
        }.getOrDefault(mutableListOf())

        setContentView(R.layout.activity_lap_records)
        findViewById<TextView>(R.id.editorTitle).text = title
        findViewById<View>(R.id.editorBackBtn).setOnClickListener { finish() }

        searchInput = findViewById(R.id.lapSearchInput)
        listContainer = findViewById(R.id.lapListContainer)
        searchInput.addTextChangedListener(object : TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) = Unit
            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) = Unit
            override fun afterTextChanged(s: Editable?) = render()
        })
        findViewById<View>(R.id.lapSaveBtn).setOnClickListener { save() }
        findViewById<View>(R.id.lapCancelBtn).setOnClickListener { finish() }
        render()
    }

    private fun render() {
        collectVisible()
        inputs.clear()
        listContainer.removeAllViews()
        val query = searchInput.text.toString().trim()
        val visible = if (query.isEmpty()) rows
        else rows.filter { it.title.contains(query, ignoreCase = true) }
        if (visible.isEmpty()) {
            val empty = TextView(this).apply {
                text = "没有匹配的记录"
                gravity = android.view.Gravity.CENTER
                setPadding(0, 48, 0, 48)
            }
            listContainer.addView(empty)
            return
        }
        // 分页：每页 PAGE_SIZE 条，底部显示页码条
        val totalPages = (visible.size + PAGE_SIZE - 1) / PAGE_SIZE
        if (currentPage >= totalPages) currentPage = totalPages - 1
        val start = currentPage * PAGE_SIZE
        val pageRows = visible.subList(start, minOf(start + PAGE_SIZE, visible.size))
        val inflater = LayoutInflater.from(this)
        for (row in pageRows) {
            val card = inflater.inflate(R.layout.item_lap_record, listContainer, false)
            card.findViewById<TextView>(R.id.lapRowTitle).text = row.title
            card.findViewById<TextView>(R.id.lapRowMeta).text =
                "累计 ${String.format(Locale.ROOT, "%.3f", row.cumulativeMillis / 1000.0)} 秒 · 样本 ${row.index + 1}"
            val input = card.findViewById<EditText>(R.id.lapRowSecondsInput).apply {
                setText(String.format(Locale.ROOT, "%.3f", row.seconds))
                contentDescription = "修改 ${row.title} 的秒数"
            }
            inputs[row.index] = input
            card.findViewById<View>(R.id.lapRowDeleteBtn).setOnClickListener {
                rows.removeAll { it.index == row.index }
                render()
            }
            listContainer.addView(card)
        }
        appendPageBar(inflater, currentPage, totalPages)
    }

    /** 在列表底部追加分页条（上一页 / 第 X / N 页 · 每页 20 条 / 下一页）。 */
    private fun appendPageBar(inflater: LayoutInflater, page: Int, totalPages: Int) {
        if (totalPages <= 1) return
        val bar = inflater.inflate(R.layout.item_page_bar, listContainer, false)
        bar.findViewById<TextView>(R.id.pageInfo).text =
            "第 ${page + 1} / $totalPages 页 · 每页 $PAGE_SIZE 条"
        bar.findViewById<View>(R.id.pagePrevBtn).setOnClickListener {
            if (currentPage > 0) {
                currentPage--
                render()
            }
        }
        bar.findViewById<View>(R.id.pageNextBtn).setOnClickListener {
            if (currentPage < totalPages - 1) {
                currentPage++
                render()
            }
        }
        listContainer.addView(bar)
    }

    private fun collectVisible() {
        for ((index, input) in inputs) {
            val seconds = input.text.toString().toDoubleOrNull() ?: continue
            rows.find { it.index == index }?.seconds = seconds
        }
    }

    private fun save() {
        collectVisible()
        val invalid = rows.firstOrNull { !it.seconds.isFinite() || it.seconds <= 0 }
        if (invalid != null) {
            Toast.makeText(this, "秒数必须大于零", Toast.LENGTH_SHORT).show()
            return
        }
        val results = rows.map { LapResult(it.index, it.seconds) }
        setResult(RESULT_OK, Intent().putExtra(EXTRA_RESULTS, gson.toJson(results)))
        finish()
    }
}
