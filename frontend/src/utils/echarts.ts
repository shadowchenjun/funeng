/**
 * ECharts 按需注册（与 wmsx-ops-console `@/utils/echarts.ts` 同口径），减小首包体积。
 * 新增图表类型时在此注册，不要在页面里全量 import 'echarts'。
 */
import * as echarts from 'echarts/core'
import { BarChart, LineChart, PieChart } from 'echarts/charts'
import {
  TitleComponent,
  TooltipComponent,
  LegendComponent,
  LegendScrollComponent,
  GridComponent,
  DatasetComponent,
  AxisPointerComponent,
  MarkLineComponent
} from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'

echarts.use([
  BarChart,
  LineChart,
  PieChart,
  TitleComponent,
  TooltipComponent,
  LegendComponent,
  LegendScrollComponent,
  GridComponent,
  DatasetComponent,
  AxisPointerComponent,
  MarkLineComponent,
  CanvasRenderer
])

/** 看板统一色板（沿用 wmsx 监控看板 THEME，保证迁移后视觉一致） */
export const THEME = {
  primary: '#2f7cf6',
  success: '#52c41a',
  warning: '#faad14',
  danger: '#ff4d4f',
  info: '#13c2c2',
  purple: '#722ed1'
} as const

export const CHART = {
  text: '#2b3a4b',
  axis: '#8a97a6',
  split: '#eef2f7'
} as const

export default echarts
