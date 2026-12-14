<template>
  <div class="panel" v-loading="loading">
    <DashboardFilterBar :filter="filter" :source="source" @search="loadAll">
      <template #actions>
        <el-button :icon="Refresh" @click="loadAll">刷新</el-button>
      </template>
    </DashboardFilterBar>

    <div class="stat-grid">
      <StatCard :value="summary?.total_count ?? 0" title="监控点总数" :icon="Monitor" />
      <StatCard :value="summary?.high_count ?? 0" title="高风险" type="danger" :icon="CircleCloseFilled" />
      <StatCard :value="summary?.mid_count ?? 0" title="中风险" type="warning" :icon="WarningFilled" />
      <StatCard :value="summary?.low_count ?? 0" title="低风险" type="success" :icon="InfoFilled" />
    </div>

    <div class="grid-2">
      <SectionCard title="24 小时风险趋势" :icon="TrendCharts">
        <BaseChart :option="trendOption" height="300px" />
      </SectionCard>
      <SectionCard title="大类 × 风险等级" :icon="PieChart">
        <BaseChart :option="classOption" height="300px" />
      </SectionCard>
    </div>

    <SectionCard title="模块监控明细" :icon="Grid">
      <BaseChart :option="moduleOption" height="360px" />
    </SectionCard>

    <SectionCard title="实时预警" :icon="Bell">
      <el-table :data="alerts" size="small" stripe max-height="360">
        <el-table-column label="风险" width="90">
          <template #default="{ row }"><el-tag :type="riskTagType(row.risk_level)" size="small">{{ riskLabel(row.risk_level) }}</el-tag></template>
        </el-table-column>
        <el-table-column prop="trigger_time" label="触发时间" width="170" />
        <el-table-column prop="class_name" label="大类" width="90" />
        <el-table-column prop="module_name" label="模块" width="150" />
        <el-table-column prop="monitor_item_name" label="监控项" width="150" />
        <el-table-column prop="msg" label="告警内容" show-overflow-tooltip />
        <el-table-column label="状态" width="90">
          <template #default="{ row }">{{ row.state === 1 ? '已处理' : '待处理' }}</template>
        </el-table-column>
      </el-table>
    </SectionCard>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Bell, CircleCloseFilled, Grid, InfoFilled, Monitor, PieChart, Refresh, TrendCharts, WarningFilled } from '@element-plus/icons-vue'
import type { EChartsOption } from 'echarts'
import { coldchainApi, type DashboardFilter, type MonitorAlert, type MonitorModuleStat, type MonitorSummary, type MonitorTrendPoint } from '@/api/coldchain'
import { CHART, THEME } from '@/utils/echarts'
import { getErrorMessage } from '@/utils/error'
import BaseChart from '@/components/charts/BaseChart.vue'
import DashboardFilterBar from './DashboardFilterBar.vue'
import './panels.css'

/** 监控看板：对应 wmsx /monitor/kanban；风险等级 10 高 / 20 中 / 30 低 */
const filter = ref<DashboardFilter>({ warehouse_id: null, owner_id: null })
const loading = ref(false)
const source = ref<'mock' | 'holo' | null>(null)
const summary = ref<MonitorSummary | null>(null)
const trend = ref<MonitorTrendPoint[]>([])
const moduleStats = ref<MonitorModuleStat[]>([])
const alerts = ref<MonitorAlert[]>([])

const RISK: Record<number, { label: string; color: string; type: 'danger' | 'warning' | 'success' }> = {
  10: { label: '高风险', color: THEME.danger, type: 'danger' },
  20: { label: '中风险', color: THEME.warning, type: 'warning' },
  30: { label: '低风险', color: THEME.success, type: 'success' }
}
const riskLabel = (lv: number) => RISK[lv]?.label ?? `等级${lv}`
const riskTagType = (lv: number) => RISK[lv]?.type ?? 'info'

const REFRESH_MS = 5 * 60 * 1000 // 与 BI 抽取频率（5 分钟）对齐，不高于数据更新频率
let timer: number | undefined

async function loadAll() {
  loading.value = true
  const w = filter.value.warehouse_id
  try {
    const [s, t, m, a] = await Promise.all([
      coldchainApi.monitor.summary(w),
      coldchainApi.monitor.trend24h(w),
      coldchainApi.monitor.moduleStats(w),
      coldchainApi.monitor.realtimeAlerts(w, 50)
    ])
    summary.value = s
    trend.value = t
    moduleStats.value = m
    alerts.value = a
    source.value = s.source
  } catch (e) {
    ElMessage.error(getErrorMessage(e, '加载监控看板失败'))
  } finally {
    loading.value = false
  }
}

const axis = { axisLabel: { color: CHART.text } }
const valueAxis = { type: 'value' as const, splitLine: { lineStyle: { color: CHART.split } } }

const trendOption = computed<EChartsOption>(() => {
  const hours = [...new Set(trend.value.map(t => t.hour))]
  return {
    tooltip: { trigger: 'axis' },
    legend: { top: 0, textStyle: { color: CHART.text } },
    grid: { left: 50, right: 20, top: 40, bottom: 60 },
    xAxis: { type: 'category', data: hours, ...axis, axisLabel: { ...axis.axisLabel, rotate: 45, interval: 2 } },
    yAxis: valueAxis,
    series: Object.entries(RISK).map(([lv, meta]) => ({
      name: meta.label, type: 'bar', stack: 'x',
      data: hours.map(h => trend.value.find(t => t.hour === h && t.risk_level === Number(lv))?.count ?? 0),
      itemStyle: { color: meta.color }
    }))
  }
})

const classOption = computed<EChartsOption>(() => {
  const acc = new Map<string, number>()
  moduleStats.value.forEach(m => acc.set(m.class_name, (acc.get(m.class_name) ?? 0) + m.count))
  return {
    tooltip: { trigger: 'item' },
    legend: { orient: 'vertical', right: 0, top: 'middle', textStyle: { color: CHART.text } },
    series: [{
      type: 'pie', radius: ['40%', '70%'], center: ['40%', '50%'],
      data: [...acc.entries()].map(([name, value]) => ({ name, value })),
      label: { show: false }
    }]
  }
})

const moduleOption = computed<EChartsOption>(() => {
  const classes = [...new Set(moduleStats.value.map(m => m.class_name))]
  return {
    tooltip: { trigger: 'axis' },
    legend: { top: 0, textStyle: { color: CHART.text } },
    grid: { left: 60, right: 20, top: 40, bottom: 30 },
    xAxis: { type: 'category', data: classes, ...axis },
    yAxis: valueAxis,
    series: Object.entries(RISK).map(([lv, meta]) => ({
      name: meta.label, type: 'bar', stack: 'x',
      data: classes.map(c => moduleStats.value.filter(m => m.class_name === c && m.risk_level === Number(lv)).reduce((a, m) => a + m.count, 0)),
      itemStyle: { color: meta.color }
    }))
  }
})

onMounted(() => {
  loadAll()
  timer = window.setInterval(loadAll, REFRESH_MS)
})
onBeforeUnmount(() => { if (timer) window.clearInterval(timer) })
</script>
