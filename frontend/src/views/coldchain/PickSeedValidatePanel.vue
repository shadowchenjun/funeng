<template>
  <div class="panel" v-loading="loading">
    <div class="topbar">
      <DashboardFilterBar :filter="filter" :source="source" @search="loadAll" />
      <div class="clock">{{ clock }}</div>
    </div>

    <div class="grid-2">
      <SectionCard title="波次进度" :icon="Share">
        <StageRows :stages="waveStages" metric="units" />
      </SectionCard>
      <SectionCard title="任务进度" :icon="List">
        <StageRows :stages="taskStages" metric="ship_order_count" />
      </SectionCard>
    </div>

    <div class="grid-2">
      <SectionCard title="异常监控" :icon="Warning">
        <template #extra>
          <el-tag type="danger">未处理 {{ exception?.unprocessed_count ?? 0 }}</el-tag>
          <el-tag type="success" class="ml8">已处理 {{ exception?.processed_count ?? 0 }}</el-tag>
        </template>
        <BaseChart :option="exceptionOption" height="300px" />
      </SectionCard>
      <SectionCard title="反拣池（按拦截类型 / 状态）" :icon="RefreshLeft">
        <BaseChart :option="reverseOption" height="300px" />
      </SectionCard>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { List, RefreshLeft, Share, Warning } from '@element-plus/icons-vue'
import type { EChartsOption } from 'echarts'
import { coldchainApi, type DashboardFilter, type PickSeedExceptionMonitor, type PickSeedReversePickPool, type StageMetric } from '@/api/coldchain'
import { CHART, THEME } from '@/utils/echarts'
import { getErrorMessage } from '@/utils/error'
import BaseChart from '@/components/charts/BaseChart.vue'
import DashboardFilterBar from './DashboardFilterBar.vue'
import StageRows from './StageRows.vue'
import './panels.css'

/** 拣播校看板：对应 wmsx /dashboard/pickSeedValidate/monitor */
const filter = ref<DashboardFilter>({ warehouse_id: null, owner_id: null })
const loading = ref(false)
const source = ref<'mock' | 'holo' | null>(null)
const exception = ref<PickSeedExceptionMonitor | null>(null)
const reverse = ref<PickSeedReversePickPool | null>(null)
const waveStages = ref<{ label: string; pending: StageMetric; working: StageMetric; done: StageMetric }[]>([])
const taskStages = ref<{ label: string; pending: StageMetric; working: StageMetric; done: StageMetric }[]>([])

const clock = ref('')
let timer: number | undefined
const tick = () => { clock.value = new Date().toLocaleString('zh-CN', { hour12: false }) }

async function loadAll() {
  loading.value = true
  try {
    const [w, t, e, r] = await Promise.all([
      coldchainApi.pickSeed.waveProgress(filter.value),
      coldchainApi.pickSeed.taskProgress(filter.value),
      coldchainApi.pickSeed.exceptionMonitor(filter.value),
      coldchainApi.pickSeed.reversePickPool(filter.value)
    ])
    waveStages.value = [
      { label: '拣货', pending: w.pick_pending, working: w.pick_working, done: w.pick_done },
      { label: '播种', pending: w.seed_pending, working: w.seed_working, done: w.seed_done },
      { label: '校验', pending: w.verify_pending, working: w.verify_working, done: w.verify_done }
    ]
    taskStages.value = [
      { label: '拣货', pending: t.pick_init, working: t.pick_working, done: t.pick_finish },
      { label: '播种', pending: t.seed_init, working: t.seed_working, done: t.seed_finish }
    ]
    exception.value = e
    reverse.value = r
    source.value = e.source
  } catch (e) {
    ElMessage.error(getErrorMessage(e, '加载拣播校看板失败'))
  } finally {
    loading.value = false
  }
}

const axisText = { axisLabel: { color: CHART.text } }

const exceptionOption = computed<EChartsOption>(() => {
  const list = exception.value?.type_list ?? []
  return {
    tooltip: { trigger: 'axis' },
    legend: { top: 0, textStyle: { color: CHART.text } },
    grid: { left: 60, right: 20, top: 40, bottom: 30 },
    xAxis: { type: 'category', data: list.map(t => t.type_name), ...axisText },
    yAxis: { type: 'value', splitLine: { lineStyle: { color: CHART.split } } },
    series: [
      { name: '未处理', type: 'bar', stack: 'x', data: list.map(t => t.unprocessed_count), itemStyle: { color: THEME.danger } },
      { name: '已处理', type: 'bar', stack: 'x', data: list.map(t => t.processed_count), itemStyle: { color: THEME.success } }
    ]
  }
})

const reverseOption = computed<EChartsOption>(() => {
  const list = reverse.value?.type_list ?? []
  return {
    tooltip: { trigger: 'axis' },
    legend: { top: 0, textStyle: { color: CHART.text } },
    grid: { left: 60, right: 20, top: 40, bottom: 30 },
    xAxis: { type: 'category', data: list.map(t => t.type_name), ...axisText },
    yAxis: { type: 'value', splitLine: { lineStyle: { color: CHART.split } } },
    series: (list[0]?.state_list ?? []).map((s, i) => ({
      name: `状态${s.state_code}`,
      type: 'bar',
      stack: 'x',
      data: list.map(t => t.state_list[i]?.ship_order_count ?? 0),
      itemStyle: { color: [THEME.primary, THEME.warning, THEME.info][i % 3] }
    }))
  }
})

onMounted(() => {
  tick()
  timer = window.setInterval(tick, 1000)
  loadAll()
})
onBeforeUnmount(() => { if (timer) window.clearInterval(timer) })
</script>

<style scoped>
.topbar { display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; }
.topbar :deep(.filter-bar) { flex: 1; }
.clock { white-space: nowrap; margin-top: 4px; }
.ml8 { margin-left: 8px; }
</style>
