<template>
  <div class="panel" v-loading="loading">
    <DashboardFilterBar :filter="filter" :source="source" @search="loadAll" />

    <div class="stat-grid">
      <StatCard :value="focus.today_need ?? 0" title="今日需完成" :icon="Flag" />
      <StatCard :value="focus.today_finished ?? 0" title="今日已完成" type="success" :icon="CircleCheck" />
      <StatCard :value="focus.overdue ?? 0" title="逾期任务" type="danger" :icon="Warning" />
      <StatCard :value="totalUnderQty" title="加工欠量" unit="件" type="warning" :icon="Minus" />
      <StatCard :value="totalOverQty" title="加工超量" unit="件" type="info" :icon="Plus" />
    </div>

    <div class="grid-2">
      <SectionCard title="加工任务统计（计划 vs 实际，按状态）" :icon="Histogram">
        <BaseChart :option="taskOption" height="320px" />
      </SectionCard>
      <SectionCard title="拆卸任务统计" :icon="Scissor">
        <BaseChart :option="splitOption" height="320px" />
      </SectionCard>
    </div>

    <div class="grid-2">
      <SectionCard title="温区任务分布" :icon="Cloudy">
        <BaseChart :option="zoneOption" height="300px" />
      </SectionCard>
      <SectionCard title="近 7 天任务趋势" :icon="TrendCharts">
        <BaseChart :option="trendOption" height="300px" />
      </SectionCard>
    </div>

    <SectionCard title="加工员产能" :icon="User">
      <el-table :data="operators" size="small" stripe>
        <el-table-column prop="user_name" label="加工员" />
        <el-table-column prop="task_count" label="任务数" />
        <el-table-column prop="qty" label="加工数量" />
      </el-table>
    </SectionCard>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { CircleCheck, Cloudy, Flag, Histogram, Minus, Plus, Scissor, TrendCharts, User, Warning } from '@element-plus/icons-vue'
import type { EChartsOption } from 'echarts'
import { coldchainApi, type DashboardFilter, type ProcessOverview } from '@/api/coldchain'
import { CHART, THEME } from '@/utils/echarts'
import { getErrorMessage } from '@/utils/error'
import BaseChart from '@/components/charts/BaseChart.vue'
import DashboardFilterBar from './DashboardFilterBar.vue'
import './panels.css'

/** 加工看板：对应 wmsx /dashboard/process/work（11 个接口归并为 /process/overview） */
const filter = ref<DashboardFilter>({ warehouse_id: null, owner_id: null })
const loading = ref(false)
const source = ref<'mock' | 'holo' | null>(null)
const data = ref<ProcessOverview | null>(null)

const focus = computed(() => (data.value?.focus ?? {}) as { today_need?: number; today_finished?: number; overdue?: number })
const operators = computed(() => (data.value?.operator_stats ?? []) as { user_name: string; task_count: number; qty: number }[])
const totalUnderQty = computed(() => (data.value?.task_stats ?? []).reduce((a, s) => a + s.under_qty, 0))
const totalOverQty = computed(() => (data.value?.task_stats ?? []).reduce((a, s) => a + s.over_qty, 0))

const STATE_LABEL: Record<number, string> = { 0: '初始', 10: '加工中', 20: '已加工', 30: '上架中', 40: '完成' }

async function loadAll() {
  loading.value = true
  try {
    const d = await coldchainApi.process.overview(filter.value.warehouse_id)
    data.value = d
    source.value = d.source
  } catch (e) {
    ElMessage.error(getErrorMessage(e, '加载加工看板失败'))
  } finally {
    loading.value = false
  }
}

const axis = { axisLabel: { color: CHART.text } }
const valueAxis = { type: 'value' as const, splitLine: { lineStyle: { color: CHART.split } } }

const taskOption = computed<EChartsOption>(() => {
  const rows = data.value?.task_stats ?? []
  return {
    tooltip: { trigger: 'axis' },
    legend: { top: 0, textStyle: { color: CHART.text } },
    grid: { left: 60, right: 20, top: 40, bottom: 30 },
    xAxis: { type: 'category', data: rows.map(r => STATE_LABEL[r.state] ?? r.state), ...axis },
    yAxis: valueAxis,
    series: [
      { name: '计划量', type: 'bar', data: rows.map(r => r.plan_qty), itemStyle: { color: THEME.primary } },
      { name: '实际量', type: 'bar', data: rows.map(r => r.process_qty), itemStyle: { color: THEME.success } }
    ]
  }
})

const splitOption = computed<EChartsOption>(() => {
  const rows = data.value?.split_task_stats ?? []
  return {
    tooltip: { trigger: 'axis' },
    legend: { top: 0, textStyle: { color: CHART.text } },
    grid: { left: 60, right: 20, top: 40, bottom: 30 },
    xAxis: { type: 'category', data: rows.map(r => STATE_LABEL[r.state] ?? r.state), ...axis },
    yAxis: valueAxis,
    series: [
      { name: '计划量', type: 'bar', data: rows.map(r => r.plan_qty), itemStyle: { color: THEME.purple } },
      { name: '拆卸量', type: 'bar', data: rows.map(r => r.dismounted_qty), itemStyle: { color: THEME.warning } }
    ]
  }
})

const zoneOption = computed<EChartsOption>(() => {
  const rows = data.value?.temperature_zone_stats ?? []
  const series: { key: keyof (typeof rows)[number]; label: string; color: string }[] = [
    { key: 'origin_count', label: '初始', color: '#c9d6e8' },
    { key: 'processing_count', label: '加工中', color: THEME.warning },
    { key: 'processed_count', label: '已加工', color: THEME.info },
    { key: 'putting_count', label: '上架中', color: THEME.primary },
    { key: 'finish_count', label: '完成', color: THEME.success }
  ]
  return {
    tooltip: { trigger: 'axis' },
    legend: { top: 0, textStyle: { color: CHART.text } },
    grid: { left: 60, right: 20, top: 40, bottom: 30 },
    xAxis: { type: 'category', data: rows.map(r => `${r.temperature_zone ?? '-'}℃温区`), ...axis },
    yAxis: valueAxis,
    series: series.map(s => ({ name: s.label, type: 'bar', stack: 'x', data: rows.map(r => r[s.key] as number), itemStyle: { color: s.color } }))
  }
})

const trendOption = computed<EChartsOption>(() => {
  const rows = data.value?.weekly_trend ?? []
  return {
    tooltip: { trigger: 'axis' },
    legend: { top: 0, textStyle: { color: CHART.text } },
    grid: { left: 60, right: 60, top: 40, bottom: 30 },
    xAxis: { type: 'category', data: rows.map(r => r.stat_date.slice(5)), ...axis },
    yAxis: [valueAxis, { ...valueAxis }],
    series: [
      { name: '加工任务数', type: 'bar', data: rows.map(r => r.process_task_count), itemStyle: { color: THEME.primary } },
      { name: '拆卸任务数', type: 'bar', data: rows.map(r => r.dismount_task_count), itemStyle: { color: THEME.warning } },
      { name: '加工数量', type: 'line', yAxisIndex: 1, smooth: true, data: rows.map(r => r.process_task_qty), itemStyle: { color: THEME.success } },
      { name: '拆卸数量', type: 'line', yAxisIndex: 1, smooth: true, data: rows.map(r => r.dismount_task_qty), itemStyle: { color: THEME.purple } }
    ]
  }
})

onMounted(loadAll)
</script>
