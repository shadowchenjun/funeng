<template>
  <div>
    <div v-for="s in stages" :key="s.label" class="stage-row">
      <span class="stage-name">{{ s.label }}</span>
      <div>
        <div class="stage-bar">
          <span :style="{ width: pct(s, s.pending[metric]), background: '#c9d6e8' }" />
          <span :style="{ width: pct(s, s.working[metric]), background: THEME.warning }" />
          <span :style="{ width: pct(s, s.done[metric]), background: THEME.success }" />
        </div>
        <div class="stage-legend">
          <span>待处理 {{ fmt(s.pending[metric]) }}（波次 {{ s.pending.wave_count }}）</span>
          <span>进行中 {{ fmt(s.working[metric]) }}</span>
          <span>已完成 {{ fmt(s.done[metric]) }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { THEME } from '@/utils/echarts'
import type { StageMetric } from '@/api/coldchain'

/** 阶段进度条：pending / working / done 按 metric 占比展示（沿用 wmsx WaveProgressCard 语义） */
const props = defineProps<{
  stages: { label: string; pending: StageMetric; working: StageMetric; done: StageMetric }[]
  metric: 'units' | 'wave_count' | 'ship_order_count'
}>()

type Stage = { pending: StageMetric; working: StageMetric; done: StageMetric }
const total = (s: Stage) => (s.pending[props.metric] ?? 0) + (s.working[props.metric] ?? 0) + (s.done[props.metric] ?? 0)
const pct = (s: Stage, v: number) => {
  const t = total(s)
  return t > 0 ? `${((v / t) * 100).toFixed(1)}%` : '0%'
}
const fmt = (v: number) => Number(v ?? 0).toLocaleString('zh-CN')
</script>
