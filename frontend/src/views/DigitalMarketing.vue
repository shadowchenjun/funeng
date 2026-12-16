<template>
  <div v-loading="loading" element-loading-text="加载营销数据…" class="page-container">
    <PageHeader title="数字营销" subtitle="数据驱动 · 精准触达 · 高效转化" />

    <ModuleNav v-model="activeTab" :groups="navGroups" aria-label="数字营销功能导航" />

    <!-- 数据概览 -->
    <div v-show="activeTab === 'stats'">
      <div class="stat-grid">
        <StatCard
          v-for="stat in marketingStats"
          :key="stat.title"
          :value="stat.value"
          :title="stat.title"
          :trend="stat.trend"
          :type="stat.type"
          :icon="stat.icon"
        />
      </div>

      <div v-if="dataSource === 'holo'" class="coupon-grid">
        <StatCard :value="formatMoney(holo.coupon.amount)" title="近30天优惠券核销金额" type="warning" :icon="Ticket" />
        <StatCard :value="formatNumber(holo.coupon.orders)" title="用券订单数" type="success" :icon="Tickets" />
        <StatCard :value="formatNumber(holo.promotions.reduce((a, b) => a + b.value, 0))" title="促销命中订单数" type="primary" :icon="Present" />
      </div>

      <div v-if="dataSource === 'holo'" class="grid-2">
        <SectionCard title="近 30 天销售趋势" :icon="TrendCharts">
          <BaseChart :option="trendOption" height="300px" />
        </SectionCard>
        <SectionCard title="品类销售 Top10" :icon="Goods">
          <BaseChart :option="categoryOption" height="300px" />
        </SectionCard>
      </div>
      <div v-if="dataSource === 'holo'" class="grid-2">
        <SectionCard title="地区销售 Top8" :icon="Location">
          <BaseChart :option="regionOption" height="280px" />
        </SectionCard>
        <SectionCard title="促销命中分布（按促销类型）" :icon="Present">
          <BaseChart :option="promoOption" height="280px" />
        </SectionCard>
      </div>

      <SectionCard :title="dataSource === 'holo' ? '销售渠道概览（近30天）' : '渠道概览'" :icon="ChatDotRound">
        <div class="tile-grid">
          <div v-for="ch in channelCards.slice(0, 3)" :key="ch.name" class="tile channel-tile">
            <span class="channel-icon"><el-icon :size="22"><component :is="ch.icon" /></el-icon></span>
            <div class="channel-body">
              <div class="tile-title">{{ ch.name }}</div>
              <div class="tile-meta">
                <span v-for="row in ch.rows" :key="row.label">{{ row.label }}：<b class="channel-num">{{ row.value }}</b></span>
              </div>
            </div>
          </div>
        </div>
      </SectionCard>
    </div>

    <!-- 会员管理 -->
    <div v-show="activeTab === 'member'">
      <!-- CRM 聚合首次查询需数秒：加载中给骨架，失败/未就绪给提示，避免 Tab 空白无反馈 -->
      <template v-if="crm.source !== 'holo'">
        <SkeletonGroup v-if="crmLoading" :count="4" variant="card" height="96px" />
        <EmptyState v-else title="会员数据加载中" description="CRM 数据首次聚合需要几秒，稍后自动刷新；若长时间无数据请联系管理员检查 Holo 连接" />
      </template>
      <template v-else>
        <div class="stat-grid">
          <StatCard :value="formatNumber(crm.members.total)" title="注册会员总数" :icon="User" />
          <StatCard :value="formatNumber(crm.members.active)" title="有效会员" type="success" :icon="CircleCheck" />
          <StatCard :value="formatNumber(crm.members.new_30d)" title="近30天新注册" type="primary" :icon="UserFilled" />
          <StatCard :value="formatNumber(crm.members.active_30d)" title="近30天活跃（有登录）" type="warning" :icon="View" />
        </div>
        <div class="grid-2">
          <SectionCard title="近30天新注册趋势" :icon="TrendCharts">
            <BaseChart :option="memberTrendOption" height="280px" />
          </SectionCard>
          <SectionCard title="会员等级分布" :icon="Medal">
            <BaseChart :option="memberRankOption" height="280px" />
          </SectionCard>
        </div>
        <SectionCard title="触达分析（近30天，按渠道）" :icon="Promotion">
          <div class="stat-grid">
            <StatCard v-for="ch in crm.reach" :key="ch.name" :value="formatNumber(ch.orders)" :title="ch.name" type="primary" :icon="Promotion" />
          </div>
          <BaseChart :option="reachTrendOption" height="300px" />
        </SectionCard>
      </template>
    </div>

    <!-- 营销活动 -->
    <div v-show="activeTab === 'campaign'">
      <template v-if="crm.source !== 'holo'">
        <SkeletonGroup v-if="crmLoading" :count="3" variant="card" height="120px" />
        <EmptyState v-else title="营销活动加载中" description="CRM 数据首次聚合需要几秒，稍后自动刷新" />
      </template>
      <template v-else>
        <div class="grid-2">
          <SectionCard title="近30天营销活动类型" :icon="PieChart">
            <BaseChart :option="campaignTypeOption" height="280px" />
          </SectionCard>
          <SectionCard title="触达量汇总（近30天）" :icon="Promotion">
            <BaseChart :option="reachBarOption" height="280px" />
          </SectionCard>
        </div>
        <SectionCard title="最近营销活动（CRM 实时）" :icon="Present">
          <el-table :data="crm.campaigns" size="small" stripe max-height="420">
            <el-table-column prop="createdate" label="创建时间" width="150" />
            <el-table-column prop="title" label="活动名称" show-overflow-tooltip />
            <el-table-column prop="marketingtype" label="类型" width="100" />
            <el-table-column prop="datastatus" label="数据状态" width="110" />
            <el-table-column label="客户数" width="90"><template #default="{ row }">{{ formatNumber(row.customercount) }}</template></el-table-column>
            <el-table-column label="推送" width="90"><template #default="{ row }">{{ formatNumber(row.pushcount) }}</template></el-table-column>
            <el-table-column label="企微" width="90"><template #default="{ row }">{{ formatNumber(row.weixincount) }}</template></el-table-column>
            <el-table-column label="短信号" width="90"><template #default="{ row }">{{ formatNumber(row.phonecount) }}</template></el-table-column>
            <el-table-column prop="createusername" label="创建人" width="100" />
            <el-table-column label="关联订单" width="100"><template #default="{ row }">{{ formatNumber(row.totalso) }}</template></el-table-column>
          </el-table>
        </SectionCard>
      </template>
    </div>

    <!-- 新闻动态（静态内容，来自公众号文章） -->
    <div v-show="activeTab === 'news'">
      <div class="stat-grid">
        <StatCard :value="marketingNews.length" title="文章总数" :icon="Notification" />
        <StatCard :value="marketingNews.filter((n) => n.date.slice(0, 4) === currentYear).length" :title="`${currentYear} 年发布`" type="primary" :icon="Calendar" />
        <StatCard :value="latestNews?.date ?? '--'" title="最近更新" type="success" :icon="Timer" />
      </div>

      <SectionCard title="行业洞察与新闻动态" :icon="Notification">
        <template #extra>
          <el-input v-model="newsKeyword" placeholder="搜索标题" clearable filterable style="width: 220px" :prefix-icon="Search" />
        </template>
        <div v-for="year in newsYears" :key="year" class="news-year">
          <div class="news-year-title">{{ year }}<span class="news-year-count">{{ filteredNewsByYear[year].length }} 篇</span></div>
          <div class="news-list">
            <a v-for="n in filteredNewsByYear[year]" :key="n.url" class="news-item" :href="n.url" target="_blank" rel="noopener noreferrer">
              <span class="news-date">{{ n.date.slice(5) }}</span>
              <span class="news-title">{{ n.title }}</span>
              <el-tag v-if="n.tag" size="small" effect="plain" round>{{ n.tag }}</el-tag>
              <el-icon class="news-arrow"><ArrowRight /></el-icon>
            </a>
          </div>
        </div>
      </SectionCard>
    </div>

    <!-- 营销渠道 -->
    <div v-show="activeTab === 'channel'">
      <SectionCard title="营销渠道" :icon="ChatDotRound">
        <div class="tile-grid">
          <div v-for="ch in channelCards" :key="ch.name" class="tile channel-tile">
            <span class="channel-icon"><el-icon :size="22"><component :is="ch.icon" /></el-icon></span>
            <div class="channel-body">
              <div class="tile-title">{{ ch.name }}</div>
              <div class="tile-meta">
                <span v-for="row in ch.detail" :key="row.label">{{ row.label }}：<b class="channel-num">{{ row.value }}</b></span>
              </div>
            </div>
          </div>
        </div>
      </SectionCard>
    </div>

    
    <!-- 创建/编辑活动对话框 -->
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import {
  ChatDotRound, DataAnalysis, Message, Money, Notification, Present, ShoppingCart, TrendCharts, User, UserFilled, VideoCamera, View
} from '@element-plus/icons-vue'
import type { Component } from 'vue'
import { ArrowRight, Calendar, CircleCheck, Goods, Location, Medal, PieChart, Promotion, Search, Ticket, Tickets, Timer } from '@element-plus/icons-vue'
import type { ModuleNavGroup } from '../components/ui/ModuleNav.vue'
import axios from 'axios'
import type { EChartsOption } from 'echarts'
import BaseChart from '@/components/charts/BaseChart.vue'
import SkeletonGroup from '@/components/SkeletonGroup.vue'
import { marketingNews } from '@/data/marketingNews'
import { CHART, THEME } from '@/utils/echarts'
import { formatMoneyExact as formatMoney } from '../utils/format'

const activeTab = ref('stats')
const navGroups: ModuleNavGroup[] = [
  {
    items: [
      { key: 'stats', label: '数据概览', icon: DataAnalysis },
      { key: 'member', label: '会员管理', icon: User },
      { key: 'campaign', label: '营销活动', icon: Present },
      { key: 'channel', label: '营销渠道', icon: ChatDotRound },
      { key: 'news', label: '新闻动态', icon: Notification }
    ]
  }
]

// 营销数据（来自 /analytics：今日指标及与昨日对比）
const formatNumber = (n: number) => Number(n || 0).toLocaleString('zh-CN')

// 新闻动态：静态数据按年份分组倒序，支持标题搜索
const currentYear = String(new Date().getFullYear())
const newsKeyword = ref('')
const latestNews = computed(() => marketingNews[0])
const filteredNews = computed(() =>
  newsKeyword.value.trim() ? marketingNews.filter((n) => n.title.toLowerCase().includes(newsKeyword.value.trim().toLowerCase())) : marketingNews
)
const filteredNewsByYear = computed(() =>
  filteredNews.value.reduce<Record<string, typeof marketingNews>>((acc, n) => {
    ;(acc[n.date.slice(0, 4)] ||= []).push(n)
    return acc
  }, {})
)
const newsYears = computed(() => Object.keys(filteredNewsByYear.value).sort((a, b) => Number(b) - Number(a)))

interface MarketingStat {
  title: string
  value: string
  trend: number
  type: 'primary' | 'success'
  icon: Component
}

const marketingStats = ref<MarketingStat[]>([
  { title: '今日销售额', value: '--', trend: 0, type: 'primary', icon: Money },
  { title: '访客数量', value: '--', trend: 0, type: 'primary', icon: View },
  { title: '转化率', value: '--', trend: 0, type: 'primary', icon: TrendCharts },
  { title: '新增会员', value: '--', trend: 0, type: 'primary', icon: UserFilled }
])

type HoloChannel = { name: string; sales: number; orders: number; customers: number; new_customers: number }
type HoloTrend = { date: string; sales: number; orders: number; new_customers: number; coupon_amt: number }
type HoloNameValue = { name: string; value: number }
const dataSource = ref<'mock' | 'holo' | null>(null)
const loading = ref(false)
const crmLoading = ref(false)
type CrmData = {
  source: 'holo' | 'local'; members: Record<string, number>; member_new_trend: HoloTrend[]; member_rank: HoloNameValue[]
  reach: { name: string; orders: number; customers: number; sales: number }[]; reach_trend: Record<string, HoloTrend[]>
  campaigns: Record<string, unknown>[]; campaign_types: HoloNameValue[]
}
const crm = reactive<CrmData>({ source: 'local', members: {}, member_new_trend: [], member_rank: [], reach: [], reach_trend: {}, campaigns: [], campaign_types: [] })
const holo = reactive<{ today: Record<string, number>; yesterday: Record<string, number>; trend: HoloTrend[]; channels: HoloChannel[]; categories: HoloNameValue[]; regions: HoloNameValue[]; promotions: HoloNameValue[]; coupon: { batches: number; orders: number; amount: number } }>({
  today: {}, yesterday: {}, trend: [], channels: [], categories: [], regions: [], promotions: [], coupon: { batches: 0, orders: 0, amount: 0 }
})

const pct = (cur: number, prev: number) => (prev ? Math.round(((cur - prev) / prev) * 1000) / 10 : 0)

const channelStats = reactive({
  liveSessions: 0, liveSales: 0, followers: 0, newFollowers: 0,
  products: 0, pendingOrders: 0, pushSent: 0, pushOpenRate: 0
})

// 渠道卡片：概览页取前 3 个渠道的摘要（rows），渠道页展示全部 4 个（detail）
const CHANNEL_ICONS = [ShoppingCart, VideoCamera, ChatDotRound, Message]
const realChannelCards = computed(() => holo.channels.map((ch, i) => ({
  name: ch.name, icon: CHANNEL_ICONS[i % CHANNEL_ICONS.length],
  rows: [{ label: '销售额', value: formatMoney(ch.sales) }, { label: '订单', value: formatNumber(ch.orders) }],
  detail: [
    { label: '销售额', value: formatMoney(ch.sales) }, { label: '订单数', value: formatNumber(ch.orders) },
    { label: '客户数', value: formatNumber(ch.customers) }, { label: '新客', value: formatNumber(ch.new_customers) }
  ]
})))
const demoChannelCards = computed(() => [
  {
    name: '直播带货', icon: VideoCamera,
    rows: [{ label: '直播', value: channelStats.liveSessions }, { label: '销售额', value: formatMoney(channelStats.liveSales) }],
    detail: [{ label: '进行中', value: channelStats.liveSessions }, { label: '今日销售额', value: formatMoney(channelStats.liveSales) }]
  },
  {
    name: '社交推广', icon: ChatDotRound,
    rows: [{ label: '粉丝', value: formatNumber(channelStats.followers) }, { label: '新增', value: `+${formatNumber(channelStats.newFollowers)}` }],
    detail: [{ label: '粉丝', value: formatNumber(channelStats.followers) }, { label: '今日新增', value: `+${formatNumber(channelStats.newFollowers)}` }]
  },
  {
    name: '电商管理', icon: ShoppingCart,
    rows: [{ label: '商品', value: channelStats.products }, { label: '订单', value: channelStats.pendingOrders }],
    detail: [{ label: '在售', value: channelStats.products }, { label: '待处理', value: channelStats.pendingOrders }]
  },
  {
    name: '消息推送', icon: Message,
    rows: [],
    detail: [{ label: '发送', value: formatNumber(channelStats.pushSent) }, { label: '打开率', value: `${channelStats.pushOpenRate}%` }]
  }
])
const channelCards = computed(() => (dataSource.value === 'holo' ? realChannelCards.value : demoChannelCards.value))

const axisText = { axisLabel: { color: CHART.text } }
const valueAxis = { type: 'value' as const, splitLine: { lineStyle: { color: CHART.split } } }
const hBar = (rows: HoloNameValue[], color: string): EChartsOption => ({
  tooltip: { trigger: 'axis' },
  grid: { left: 90, right: 40, top: 10, bottom: 20 },
  xAxis: { ...valueAxis },
  yAxis: { type: 'category', data: rows.map((r) => r.name).reverse(), ...axisText },
  series: [{ type: 'bar', data: rows.map((r) => r.value).reverse(), itemStyle: { color }, barWidth: 14, label: { show: true, position: 'right', formatter: (p: unknown) => formatMoney((p as { value: number }).value) } }]
})
const trendOption = computed<EChartsOption>(() => ({
  tooltip: { trigger: 'axis' },
  legend: { top: 0, textStyle: { color: CHART.text } },
  grid: { left: 70, right: 60, top: 40, bottom: 30 },
  xAxis: { type: 'category', data: holo.trend.map((t) => t.date.slice(5)), ...axisText },
  yAxis: [valueAxis, { ...valueAxis }],
  series: [
    { name: '销售额', type: 'bar', data: holo.trend.map((t) => t.sales), itemStyle: { color: THEME.primary } },
    { name: '订单数', type: 'line', yAxisIndex: 1, smooth: true, data: holo.trend.map((t) => t.orders), itemStyle: { color: THEME.warning } }
  ]
}))
const categoryOption = computed<EChartsOption>(() => hBar(holo.categories, THEME.success))
const regionOption = computed<EChartsOption>(() => hBar(holo.regions, THEME.info))
const promoOption = computed<EChartsOption>(() => ({
  tooltip: { trigger: 'item' },
  legend: { orient: 'vertical', right: 0, top: 'middle', textStyle: { color: CHART.text } },
  series: [{ type: 'pie', radius: ['40%', '70%'], center: ['40%', '50%'], data: holo.promotions, label: { show: false } }]
}))

const loadCrm = async () => {
  crmLoading.value = true
  try {
    const r = await axios.get('/api/digital-marketing/holo/crm', { params: { days: 30 } })
    Object.assign(crm, r.data)
    // 后端未就绪(source=local)时不缓存：5s 后自动重试，最多 6 次
    if (r.data?.source !== 'holo' && crmRetry < 6) {
      crmRetry += 1
      setTimeout(() => { void loadCrm() }, 5000)
    }
  } catch (e) {
    console.warn('CRM 营销数据不可用', e)
    if (crmRetry < 6) {
      crmRetry += 1
      setTimeout(() => { void loadCrm() }, 5000)
    }
  } finally {
    crmLoading.value = false
  }
}
let crmRetry = 0
const memberTrendOption = computed<EChartsOption>(() => ({
  tooltip: { trigger: 'axis' }, grid: { left: 60, right: 20, top: 20, bottom: 30 },
  xAxis: { type: 'category', data: crm.member_new_trend.map((t) => t.date.slice(5)), ...axisText },
  yAxis: { ...valueAxis },
  series: [{ name: '新注册', type: 'bar', data: crm.member_new_trend.map((t) => t.new_customers), itemStyle: { color: THEME.primary } }]
}))
const memberRankOption = computed<EChartsOption>(() => ({
  tooltip: { trigger: 'item' }, legend: { orient: 'vertical', right: 0, top: 'middle', textStyle: { color: CHART.text } },
  series: [{ type: 'pie', radius: ['40%', '70%'], center: ['40%', '50%'], data: crm.member_rank, label: { show: false } }]
}))
const reachDays = computed(() => {
  const all = Object.values(crm.reach_trend).flat().map((t) => t.date)
  return [...new Set(all)].sort()
})
const reachTrendOption = computed<EChartsOption>(() => ({
  tooltip: { trigger: 'axis' }, legend: { top: 0, type: 'scroll', textStyle: { color: CHART.text } },
  grid: { left: 60, right: 20, top: 40, bottom: 30 },
  xAxis: { type: 'category', data: reachDays.value.map((d) => d.slice(5)), ...axisText },
  yAxis: { ...valueAxis },
  series: crm.reach.map((ch, i) => ({
    name: ch.name, type: 'line', smooth: true,
    data: reachDays.value.map((d) => crm.reach_trend[ch.name]?.find((t) => t.date === d)?.orders ?? 0),
    itemStyle: { color: [THEME.primary, THEME.success, THEME.warning, THEME.purple, THEME.info, THEME.danger][i % 6] }
  }))
}))
const campaignTypeOption = computed<EChartsOption>(() => ({
  tooltip: { trigger: 'item' }, legend: { orient: 'vertical', right: 0, top: 'middle', textStyle: { color: CHART.text } },
  series: [{ type: 'pie', radius: ['40%', '70%'], center: ['40%', '50%'], data: crm.campaign_types, label: { show: false } }]
}))
const reachBarOption = computed<EChartsOption>(() => ({
  tooltip: { trigger: 'axis' }, grid: { left: 90, right: 60, top: 10, bottom: 20 },
  xAxis: { ...valueAxis },
  yAxis: { type: 'category', data: crm.reach.map((r) => r.name).reverse(), ...axisText },
  series: [{ type: 'bar', data: crm.reach.map((r) => r.orders).reverse(), itemStyle: { color: THEME.info }, barWidth: 16, label: { show: true, position: 'right' } }]
}))

const loadAnalytics = async () => {
  loading.value = true
  // 优先 Hologres 真实数据（销售明细 + 促销命中）；不可用时回退本地演示数据
  try {
    const h = await axios.get('/api/digital-marketing/holo/overview', { params: { days: 30 } })
    if (h.data?.source === 'holo') {
      Object.assign(holo, h.data)
      const t = h.data.today as Record<string, number>, y = h.data.yesterday as Record<string, number>
      marketingStats.value = [
        { title: '今日销售额', value: formatMoney(t.sales), trend: pct(t.sales, y.sales), type: 'primary', icon: Money },
        { title: '今日订单数', value: formatNumber(t.orders), trend: pct(t.orders, y.orders), type: 'primary', icon: Tickets },
        { title: '今日购买客户', value: formatNumber(t.customers), trend: pct(t.customers, y.customers), type: 'primary', icon: User },
        { title: '今日新客', value: formatNumber(t.new_customers), trend: pct(t.new_customers, y.new_customers), type: 'primary', icon: UserFilled }
      ]
      dataSource.value = 'holo'
      return
    }
  } catch (e) {
    console.warn('Hologres 营销数据不可用，回退本地数据', e)
  } finally {
    loading.value = false
  }
  try {
    const res = await axios.get('/api/digital-marketing/analytics')
    const t = res.data.today || {}
    const ch = res.data.channels || {}
    marketingStats.value = [
      { title: '今日销售额', value: formatMoney(t.sales), trend: t.sales_trend || 0, type: 'primary', icon: Money },
      { title: '访客数量', value: formatNumber(t.visitors), trend: t.visitors_trend || 0, type: 'primary', icon: View },
      { title: '转化率', value: `${t.conversion_rate || 0}%`, trend: t.conversion_trend || 0, type: 'primary', icon: TrendCharts },
      { title: '新增会员', value: formatNumber(t.new_members), trend: t.new_members_trend || 0, type: 'primary', icon: UserFilled }
    ]
    dataSource.value = 'mock'
    Object.assign(channelStats, {
      liveSessions: ch.live?.sessions || 0,
      liveSales: ch.live?.sales || 0,
      followers: ch.social?.followers || 0,
      newFollowers: ch.social?.new_followers || 0,
      products: ch.ecommerce?.products || 0,
      pendingOrders: ch.ecommerce?.pending_orders || 0,
      pushSent: ch.push?.sent || 0,
      pushOpenRate: ch.push?.open_rate || 0
    })
  } catch (e) {
    console.error('加载营销数据失败', e)
    ElMessage.error('加载营销数据失败')
  }
}

// 工具函数
// 页面加载时获取数据
onMounted(() => {
  window.scrollTo(0, 0)
  loadAnalytics()
  loadCrm()
})
</script>

<style scoped>
.channel-tile {
  display: flex;
  gap: 12px;
}

.channel-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  flex-shrink: 0;
  color: var(--primary);
  background: var(--primary-light);
  border-radius: var(--radius-md);
}

.channel-body {
  flex: 1;
  min-width: 0;
}

.channel-body .tile-title {
  display: block;
  margin-bottom: 6px;
}

.channel-num {
  font-weight: 600;
  color: var(--text-primary);
}

.channel-actions {
  justify-content: flex-start;
}

.member-head {
  display: flex;
  align-items: center;
  gap: 10px;
}

.member-avatar {
  color: var(--primary);
  background: var(--primary-light);
  font-weight: 600;
}

.member-phone {
  display: block;
  font-size: var(--font-xs);
  color: var(--text-tertiary);
}
.grid-2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; margin-bottom: 16px; }
.coupon-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; margin-bottom: 16px; }
@media (max-width: 960px) { .grid-2, .coupon-grid { grid-template-columns: 1fr; } }
.news-year { margin-bottom: 18px; }
.news-year-title { font-weight: 600; font-size: 15px; margin-bottom: 8px; color: var(--el-text-color-primary); display: flex; align-items: center; gap: 8px; }
.news-year-count { font-size: 12px; font-weight: 400; color: var(--el-text-color-secondary); }
.news-list { display: flex; flex-direction: column; }
.news-item { display: flex; align-items: center; gap: 12px; padding: 11px 8px; border-bottom: 1px solid var(--el-border-color-lighter); text-decoration: none; color: var(--el-text-color-primary); transition: background 0.15s; }
.news-item:hover { background: var(--el-fill-color-light); }
.news-item:hover .news-title { color: var(--el-color-primary); }
.news-date { flex: none; width: 48px; font-variant-numeric: tabular-nums; color: var(--el-text-color-secondary); font-size: 13px; }
.news-title { flex: 1; font-size: 14px; line-height: 1.5; }
.news-arrow { flex: none; color: var(--el-text-color-placeholder); }
</style>
