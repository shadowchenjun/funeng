# 迁移计划：wmsx-ops-console「看板管理」5 个菜单 → funeng 新「冷链物流」模块

> 状态：计划稿（待拿到 wmsx-ops-console 源码后细化为可执行 Sprint）
> 源：`D:\SourceCode\WMS-X\wmsx-ops-console`（Windows 侧，当前 Mac 运行时不可见，需在 Windows 环境 checkout）
> 目标：`/Users/gulongfei/workspace/benlai/funeng`（Vue 3 + TS + Vite + Element Plus，前端 `frontend/`）

## 1. 迁移范围

| # | 菜单 | wmsx 路由 | funeng 目标路由（建议） |
|---|------|-----------|------------------------|
| 1 | 仪表盘 | `/dashboard/kpi/core` | `/cold-chain`（默认 Tab：kpi-core） |
| 2 | 库位热力图 | `/dashboard/location/heatmap` | `/cold-chain`（Tab：location-heatmap） |
| 3 | 监控看板 | `/monitor/kanban` | `/cold-chain`（Tab：monitor-kanban） |
| 4 | 拣播校看板 | `/dashboard/pickSeedValidate/monitor` | `/cold-chain`（Tab：pick-seed-validate） |
| 5 | 加工看板 | `/dashboard/process/work` | `/cold-chain`（Tab：process-work） |

现有 `/cold-chain`（`frontend/src/views/ColdChain.vue`，约 1870 行，Mock 数据 + 高德地图）整体被新模块替换。

## 2. 现状勘察结论

- **funeng 侧**：Vue 3 + TS + Vite，路由集中在 `frontend/src/router/index.ts`，导航在 `App.vue`（`/cold-chain` 已注册）；UI 用 Element Plus；已有 `/api` 代理约定（vite proxy → 后端）；现有 ColdChain.vue 无 ECharts 依赖（地图用 AMap、图表为原生/组件）。
- **wmsx-ops-console 侧**：源码在 Windows daemon（`D:\SourceCode\WMS-X\wmsx-ops-console`），本运行时无法直接读取；线上页面有 SSO 登录墙（account-wmsx.benlai.com），浏览器无法免登录抓取源码。
- **结论**：需要先解决「源码可见性」或提供 wmsx 登录凭证，才能完成页面级代码盘点。

## 3. 迁移步骤（Sprint 制）

### Sprint 0：源码盘点（阻塞项，先做）
1. 在 Windows 侧打开 wmsx-ops-console，或在 CodeOPC 中以 Windows daemon 可访问的方式重新挂载该资源，确认工作树可读。
2. 按路由盘点 5 个看板的实现：
   - 页面组件文件（views/...）、依赖组件、混入/composables
   - 接口清单：每个页面调用的后端 API（路径、参数、返回结构）
   - 三方依赖：echarts / vue-echarts / 高德 / 其他
   - 鉴权方式：wmsx 的 token/cookie 如何获取（决定 funeng 后端是否要透传代理）
3. 输出《看板迁移盘点表》（每页：文件清单 + 接口清单 + 依赖清单）。

### Sprint 1：骨架与路由替换
1. 新建 `frontend/src/views/coldchain/` 目录，5 个看板各一个子组件 + `ColdChain.vue` 作为容器（沿用 `ModuleNav` Tab 模式，保持全站 UI 一致性）。
2. `router/index.ts` 中 `/cold-chain` 保持路由不变（外链/书签不失效），组件指向新容器；移除旧 `ColdChain.vue`（先 git 保留，跑一轮后再删）。
3. 安装公共依赖（echarts 等），统一图表封装 `frontend/src/components/charts/`。

### Sprint 2：逐看板迁移（每看板一个 commit，可独立验证）
顺序建议：仪表盘 → 监控看板 → 拣播校看板 → 加工看板 → 库位热力图（热力图依赖地图/大数据量渲染，放最后）。
每个看板：
1. 复制页面组件 → 适配 funeng 的 TS / 命名 / UI 规范（docs/CONVENTIONS.md）。
2. 接口接入（见 Sprint 3 决策），先以「接口适配层」隔离：`frontend/src/api/coldchain/*.ts`。
3. 本地 `npm run dev:frontend` 目检 + `npm run lint`。

### Sprint 3：接口层决策（关键架构决策，需在 Sprint 2 前定）
两个方案：
- **A. 后端代理（推荐）**：funeng 后端 FastAPI 新增 `/api/coldchain/proxy/*` 反代 wmsx 接口，统一处理 wmsx 鉴权（服务账号/token 换取），前端只调 funeng 域。优点：浏览器无跨域、无 wmsx 凭证下发、可缓存可限流。
- **B. 直连 + CORS**：funeng 前端直调 wmsx 接口，需要 wmsx 侧开 CORS + 前端持有 wmsx 登录态。不推荐。
配套：`vite.config.ts` 开发代理补一条 `/api/coldchain/proxy` → 本地后端。

### Sprint 4：收尾
1. 权限：funeng 登录态（localStorage token + 路由守卫）覆盖新模块，确认 `meta.requiresAuth`。
2. 旧 `ColdChain.vue` 相关后端 Mock 接口标记 deprecated。
3. `bash scripts/agent-lint.sh` 全绿 → PR。

## 4. 注意事项

1. **源码可见性是当前最大阻塞**：wmsx-ops-console 在 Windows 机器，本会话（Mac）读不到；线上页面有 SSO 登录墙。需先解决，否则 Sprint 0 无法启动。
2. **鉴权链路**：wmsx 接口的认证方式（token？cookie？IP 白名单？）决定代理方案可行性，Sprint 0 必须查清；不要把 wmsx 凭证写进前端代码（安全红线，见 docs/QUALITY.md）。
3. **UI 风格统一**：wmsx 看板多为深色大屏风格，funeng 全站为 Element Plus 风格 —— 迁移时保留数据/图表，重写外壳（PageHeader/SectionCard），不要整页照搬样式。
4. **路由兼容**：`/cold-chain` 路由路径保持不变，仅替换组件；如需保留旧冷链功能（温控/车辆/仓库管理），确认是否并入新模块作为额外 Tab，避免功能丢失 —— 需与业务确认。
5. **地图依赖**：库位热力图若用 ECharts heatmap + 自定义坐标即可；若依赖高德/百度 key，key 不能硬编码，走环境变量。
6. **数据量与刷新**：监控类看板通常有轮询（setInterval/WebSocket），迁移时统一刷新频率与组件卸载清理（防止内存泄漏），大列表用虚拟滚动。
7. **接口契约**：wmsx 接口字段命名可能是 Java 驼峰直接透传，建议在适配层做字段映射 + 运行时类型校验，避免页面直接耦合 wmsx 原始结构。
8. **灰度上线**：新模块先挂在新路由 `/cold-chain-v2` 内测 1-2 天，验证数据正确后再切换 `/cold-chain`，旧版保留一周回滚窗口。

## 5. 验收标准

- 5 个看板在 funeng `/cold-chain` 下可访问，数据与 wmsx 线上一致（抽样核对 3 个核心指标）。
- funeng 登录态鉴权生效，未登录跳转 `/login`。
- `npm run lint` + `npm test` + `bash scripts/agent-lint.sh` 全部通过。
- 无 wmsx 凭证/密钥出现在前端代码（agent-lint 密钥检查通过）。
