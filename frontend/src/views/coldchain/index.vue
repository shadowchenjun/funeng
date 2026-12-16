<template>
  <div class="page-container">
    <PageHeader title="冷链物流" subtitle="仓储作业看板" />

    <ModuleNav v-model="activeTab" :groups="navGroups" aria-label="冷链看板导航" />

    <!-- 懒挂载：首次切到某 Tab 才发起该 Tab 的查询，首屏只加载当前 Tab -->
    <KpiCorePanel v-if="visited.has('kpi')" v-show="activeTab === 'kpi'" />
    <LocationHeatmapPanel v-if="visited.has('heatmap')" v-show="activeTab === 'heatmap'" />
    <MonitorKanbanPanel v-if="visited.has('monitor')" v-show="activeTab === 'monitor'" />
    <PickSeedValidatePanel v-if="visited.has('pick-seed')" v-show="activeTab === 'pick-seed'" />
    <ProcessWorkPanel v-if="visited.has('process')" v-show="activeTab === 'process'" />
  </div>
</template>

<script setup lang="ts">
import { computed, reactive, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { DataBoard, Grid, Monitor, Scissor, Share } from '@element-plus/icons-vue'
import type { ModuleNavGroup } from '@/components/ui/ModuleNav.vue'
import KpiCorePanel from './KpiCorePanel.vue'
import LocationHeatmapPanel from './LocationHeatmapPanel.vue'
import MonitorKanbanPanel from './MonitorKanbanPanel.vue'
import PickSeedValidatePanel from './PickSeedValidatePanel.vue'
import ProcessWorkPanel from './ProcessWorkPanel.vue'

/**
 * 新冷链物流模块：由 wmsx-ops-console「看板管理」5 个菜单迁移合并而成（DP-1189）。
 * Tab 通过 ?tab= 同步，便于分享/刷新保持位置。
 */
const TABS = ['kpi', 'heatmap', 'monitor', 'pick-seed', 'process'] as const
type Tab = (typeof TABS)[number]

const route = useRoute()
const router = useRouter()

const navGroups: ModuleNavGroup[] = [{
  items: [
    { key: 'kpi', label: '仪表盘', icon: DataBoard },
    { key: 'heatmap', label: '库位热力图', icon: Grid },
    { key: 'monitor', label: '监控看板', icon: Monitor },
    { key: 'pick-seed', label: '拣播校看板', icon: Share },
    { key: 'process', label: '加工看板', icon: Scissor }
  ]
}]

const activeTab = computed<Tab>({
  get: () => (TABS.includes(route.query.tab as Tab) ? (route.query.tab as Tab) : 'kpi'),
  set: (tab) => { void router.replace({ query: { ...route.query, tab } }) }
})

// 记录已访问过的 Tab（懒挂载用：首次切到才加载该 Tab 数据）
const visited = reactive(new Set<Tab>())
watch(activeTab, (tab) => { visited.add(tab) }, { immediate: true })
</script>
