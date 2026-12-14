<template>
  <div ref="el" class="base-chart" :style="{ height, width }" />
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import type { EChartsOption } from 'echarts'
import echarts from '@/utils/echarts'

/** ECharts 通用容器：自动 resize、数据变化 setOption、卸载 dispose */
const props = withDefaults(defineProps<{
  option: EChartsOption
  height?: string
  width?: string
  /** 数据更新时是否整体替换 option（默认合并，保留动画） */
  replace?: boolean
}>(), {
  height: '320px',
  width: '100%',
  replace: false
})

const el = ref<HTMLDivElement>()
let chart: echarts.ECharts | null = null
let observer: ResizeObserver | null = null

const render = () => {
  if (!chart || !props.option) return
  chart.setOption(props.option, props.replace)
}

onMounted(() => {
  if (!el.value) return
  chart = echarts.init(el.value)
  render()
  observer = new ResizeObserver(() => chart?.resize())
  observer.observe(el.value)
})

watch(() => props.option, render, { deep: true })

onBeforeUnmount(() => {
  observer?.disconnect()
  chart?.dispose()
  chart = null
})
</script>

<style scoped>
.base-chart {
  min-height: 200px;
}
</style>
