package com.rabbitc.subway.adapter;

import android.annotation.SuppressLint;
import android.view.LayoutInflater;
import android.view.View;
import android.view.ViewGroup;
import android.widget.BaseAdapter;
import android.widget.TextView;

import com.rabbitc.subway.R;
import com.rabbitc.subway.data.StationValue;

import java.util.List;

/**
 * 批量查询结果列表适配器：把「序号 / 站名 / 距离 / 时间 / 路费」填进紧凑表行。
 * <p>
 * 配色统一由 {@code item_station_row.xml} 定义（数值列用主蓝强调），适配器不再逐格染背景色：
 * 旧版「绿→黄→红」渐变块与 QQ 单色强调色体系冲突，也和 44dp 紧凑表行的观感不搭。
 * </p>
 */
public class StationListAdapter extends BaseAdapter {

    // ---------- 成员变量 ----------
    private final List<StationValue> data;

    // ---------- 构造方法 ----------
    /**
     * 构造批量查询结果列表适配器。
     *
     * @param data 站点价值数据列表，按价值/票价/距离等指标排序后的结果
     */
    public StationListAdapter(List<StationValue> data) {
        this.data = data;
    }

    // ---------- BaseAdapter 实现 ----------
    /**
     * 返回数据列表的总条目数。
     *
     * @return 站点数据列表的大小
     */
    @Override
    public int getCount() {
        return data.size();
    }

    /**
     * 获取指定位置的站点数据对象。
     *
     * @param position 列表位置索引
     * @return 对应位置的 {@link StationValue} 对象
     */
    @Override
    public Object getItem(int position) {
        return data.get(position);
    }

    /**
     * 获取指定位置的条目 ID。
     *
     * @param position 列表位置索引
     * @return 位置索引作为条目 ID
     */
    @Override
    public long getItemId(int position) {
        return position;
    }

    /**
     * 创建或复用列表项视图，根据位置对应的站点数据显示排名、站名、距离、时间、路费。
     *
     * @param position    列表位置索引
     * @param convertView 可复用的旧视图，可能为 {@code null}
     * @param parent      父视图容器
     * @return 填充了数据的列表项视图
     */
    @SuppressLint("DefaultLocale")
    @Override
    public View getView(int position, View convertView, ViewGroup parent) {
        if (convertView == null) {
            convertView = LayoutInflater.from(parent.getContext())
                    .inflate(R.layout.item_station_row, parent, false);
        }

        StationValue item = data.get(position);

        TextView tvIndex = convertView.findViewById(R.id.tvIndex);
        TextView tvStation = convertView.findViewById(R.id.tvStation);
        TextView tvDistance = convertView.findViewById(R.id.tvDistance);
        TextView tvValue = convertView.findViewById(R.id.tvValue);
        TextView tvTime = convertView.findViewById(R.id.tvTime);

        tvIndex.setText(String.valueOf(position + 1));
        tvStation.setText(item.station);
        tvDistance.setText(String.format("%.1f", item.distance));
        tvTime.setText(String.format("%.1f", item.time));
        tvValue.setText(String.format("%.1f", item.fare));

        return convertView;
    }
}
