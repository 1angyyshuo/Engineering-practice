import ReactECharts from "echarts-for-react";
import { Empty } from "antd";
import type { ChartConfig } from "../types";

export default function ChartRenderer({
  chart,
  rows,
}: {
  chart: ChartConfig;
  rows: any[][];
}) {
  if (!chart || chart.type === "table" || !rows?.length) {
    return <Empty description="无图表（表格视图）" />;
  }

  const colName = (i: number) => chart.columns[i]?.name;
  const findIdx = (field?: string) =>
    field ? chart.columns.findIndex((c) => c.name === field) : -1;

  let option: any = null;

  if (chart.type === "pie") {
    const nameIdx = findIdx(chart.axis.name?.field);
    const valIdx = findIdx(chart.axis.value?.field);
    const data = rows.map((r) => ({ name: String(r[nameIdx >= 0 ? nameIdx : 0]), value: Number(r[valIdx >= 0 ? valIdx : 1]) }));
    option = {
      title: { text: chart.title, left: "center" },
      tooltip: { trigger: "item", formatter: "{b}: {c} ({d}%)" },
      legend: { bottom: 0 },
      series: [{ type: "pie", radius: ["40%", "70%"], data }],
    };
  } else {
    const xIdx = findIdx(chart.axis.x?.field);
    const yFields = chart.axis.y?.map((y) => y.field) || [];
    const xLabels = rows.map((r) => String(r[xIdx >= 0 ? xIdx : 0]));
    const series = yFields.map((f) => {
      const yi = findIdx(f);
      return {
        name: f,
        type: chart.type === "line" ? "line" : "bar",
        smooth: chart.type === "line",
        data: rows.map((r) => Number(r[yi >= 0 ? yi : 1])),
      };
    });
    option = {
      title: { text: chart.title, left: "center" },
      tooltip: { trigger: "axis" },
      legend: { bottom: 0, data: yFields },
      grid: { left: 48, right: 24, bottom: 56, top: 48 },
      xAxis: { type: "category", data: xLabels, axisLabel: { rotate: xLabels.length > 6 ? 30 : 0 } },
      yAxis: { type: "value" },
      series,
    };
  }

  return <ReactECharts option={option} style={{ height: 360 }} />;
}
