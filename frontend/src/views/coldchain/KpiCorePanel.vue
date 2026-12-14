<template>
  <div class="panel" v-loading="loading">
    <DashboardFilterBar :filter="filter" with-date :source="source" @search="loadAll" />

    <div class="stat-grid">
      <StatCard :value="summary?.oms_pending_order_count ?? 0" title="OMS 待处理订单" type="warning" :icon="Tickets" />
      <StatCard :value="summary?.wms_pending_unsent_order_count ?? 0" title="WMS 待发运订单" type="danger" :icon="Box" />
      <StatCard :value="todayDone" title="今日完成订单" type="success" :icon="CircleCheck" />
      <StatCard :value="todayUndone" title="今日未完成订单" type="primary" :icon="Clock" />
      <StatCard :value="omsGap?.not_down_count ?? 0" title="OMS 未下传数" type="info" :icon="Download" />
    </div>

    <div class="grid-2">
      <SectionCard title="商品缺口 Top10" :icon="Warning">
        <BaseChart :option="shortageOption" height="340px" />
      </SectionCard>
      <SectionCard title="24h 拣货员效率 Top5" :icon="User">
        <BaseChart :option="pickerOption" height="340px" />
      </SectionCard>
    </div>

    <SectionCard title="近 30 天仓库作业进度（按业务类型）" :icon="TrendCharts">
      <BaseChart :option="progressOption" height="360px" />
    </SectionCard>

    <SectionCard title="24h 发运作业时长分布（按节点 / 小时）" :icon="Timer">
      <BaseChart :option="durationOption" height="320px" />
    </SectionCard>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Box, CircleCheck, Clock, Download, Tickets, Timer, TrendCharts, User, Warning } from '@element-plus/icons-vue'
import type { EChartsOption } from 'echarts'
import { coldchainApi, type DashboardFilter, type KpiOmsGap, type KpiOperateHourUser, type KpiSummary, type KpiWarehouseProgress } from '@/api/coldchain'
import { CHART, THEME } from '@/utils/echarts'
import { getErrorMessage } from '@/utils/error'
import BaseChart from '@/components/charts/BaseChart.vue'
import DashboardFilterBar from './DashboardFilterBar.vue'
import './panels.css'

/** 仪表盘：对应 wmsx /dashboard/kpi/core（kpi.vue 1353 行）功能点 */
const filter = ref<DashboardFilter>({ warehouse_id: null, owner_id: null, biz_date: undefined })
const loading = ref(false)
const source = ref<'mock' | 'holo' | null>(null)
const summary = ref<KpiSummary | null>(null)
const omsGap = ref<KpiOmsGap | null>(null)
const progress = ref<KpiWarehouseProgress[]>([])
const pickerRows = ref<KpiOperateHourUser[]>([])
const durationRows = ref<KpiOperateHourUser[]>([])

const todayDone = computed(() => sum(Object.values(summary.value?.today_completed_order_count_by_biz ?? {})))
const todayUndone = computed(() => sum(Object.values(summary.value?.today_unfinished_order_count_by_biz ?? {})))

function sum(values: number[]) {
  return values.reduce((a, b) => a + b, 0)
}

async function loadAll() {
  loading.value = true
  const f = filter.value
  try {
    const [s, g, p, pk, d] = await Promise.all([
      coldchainApi.kpi.summary(f),
      coldchainApi.kpi.omsGap(f.warehouse_id),
      coldchainApi.kpi.warehouseProgress(f.warehouse_id),
      coldchainApi.kpi.pickerTop5(f.warehouse_id),
      coldchainApi.kpi.shipOperateDuration24h(f)
    ])
    summary.value = s
    omsGap.value = g
    progress.value = p
    pickerRows.value = pk.rows
    durationRows.value = d.rows
    source.value = s.source
  } catch (e) {
    ElMessage.error(getErrorMessage(e, '加载仪表盘失败'))
  } finally {
    loading.value = false
  }
}

const baseAxis = {
  axisLabel: { color: CHART.text },
  axisLine: { lineStyle: { color: CHART.axis } },
  splitLine: { lineStyle: { color: CHART.split } }
}

const shortageOption = computed<EChartsOption>(() => {
  const rows = [...(omsGap.value?.goods_gap ?? [])].sort((a, b) => a.gap_qty - b.gap_qty)
  return {
    tooltip: { trigger: 'axis' },
    grid: { left: 90, right: 20, top: 10, bottom: 30 },
    xAxis: { type: 'value', ...baseAxis },
    yAxis: { type: 'category', data: rows.map(r => r.sku_name), axisLabel: { color: CHART.text } },
    series: [{ type: 'bar', data: rows.map(r => r.gap_qty), itemStyle: { color: THEME.danger }, barWidth: 14 }]
  }
})

const pickerOption = computed<EChartsOption>(() => {
  const acc = new Map<string, number>()
  pickerRows.value.forEach(r => acc.set(r.user_name, (acc.get(r.user_name) ?? 0) + r.units))
  const top = [...acc.entries()].sort((a, b) => b[1] - a[1]).slice(0, 5)
  return {
    tooltip: { trigger: 'axis' },
    grid: { left: 70, right: 30, top: 10, bottom: 30 },
    xAxis: { type: 'value', ...baseAxis },
    yAxis: { type: 'category', data: top.map(t => t[0]).reverse(), axisLabel: { color: CHART.text } },
    series: [{ type: 'bar', data: top.map(t => t[1]).reverse(), itemStyle: { color: THEME.primary }, barWidth: 16, label: { show: true, position: 'right' } }]
  }
})

const progressOption = computed<EChartsOption>(() => {
  const stages: { key: keyof KpiWarehouseProgress; label: string; color: string }[] = [
    { key: 'origin_count', label: '初始', color: '#c9d6e8' },
    { key: 'allotted_no_wave_count', label: '已分配未生成波次', color: THEME.info },
    { key: 'wave_created_count', label: '已生成波次', color: THEME.primary },
    { key: 'picking_done_count', label: '拣货完成', color: '#69b1ff' },
    { key: 'seeding_done_count', label: '播种完成', color: THEME.warning },
    { key: 'boxing_done_count', label: '装箱完成', color: THEME.purple },
    { key: 'deliver_done_count', label: '发运完成', color: THEME.success }
  ]
  return {
    tooltip: { trigger: 'axis' },
    legend: { top: 0, textStyle: { color: CHART.text } },
    grid: { left: 60, right: 20, top: 40, bottom: 30 },
    xAxis: { type: 'category', data: progress.value.map(r => `业务${r.business_id}`), axisLabel: { color: CHART.text } },
    yAxis: { type: 'value', ...baseAxis },
    series: stages.map(s => ({ name: s.label, type: 'bar', stack: 'total', data: progress.value.map(r => r[s.key] as number), itemStyle: { color: s.color } }))
  }
})

const durationOption = computed<EChartsOption>(() => {
  const hours = Array.from({ length: 24 }, (_, h) => `${h}:00`)
  const nodes = [...new Set(durationRows.value.map(r => r.node))]
  const palette = [THEME.primary, THEME.success, THEME.warning, THEME.purple, THEME.info]
  return {
    tooltip: { trigger: 'axis' },
    legend: { top: 0, textStyle: { color: CHART.text } },
    grid: { left: 60, right: 20, top: 40, bottom: 30 },
    xAxis: { type: 'category', data: hours, axisLabel: { color: CHART.text } },
    yAxis: { type: 'value', ...baseAxis },
    series: nodes.map((n, i) => ({
      name: n, type: 'line', smooth: true, symbol: 'circle',
      data: hours.map((_, h) => sum(durationRows.value.filter(r => r.node === n && r.hour === h).map(r => r.units))),
      itemStyle: { color: palette[i % palette.length] }
    }))
  }
})

onMounted(loadAll)
</script>
