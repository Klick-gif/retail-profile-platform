<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { DataAnalysis, Connection, User, Grid, Promotion, TrendCharts, MagicStick, Setting, ArrowRight, Fold } from '@element-plus/icons-vue'
import { api } from './api'
import { snapshotDate } from './composables'
const route = useRoute()
const collapsed = ref(false)
const links = [
  { path: '/', label: '数据看板', icon: DataAnalysis }, { path: '/data', label: '数据管理', icon: Connection },
  { path: '/profiles', label: '用户画像', icon: User }, { path: '/segments', label: '用户分群', icon: Grid },
  { path: '/marketing', label: '营销策略', icon: Promotion }, { path: '/analysis', label: '效果分析', icon: TrendCharts },
  { path: '/intelligence', label: '智能分析', icon: MagicStick },
]
onMounted(async () => { try { const d = await api('/data/quality'); snapshotDate.value = d.reference_date } catch { /* global request feedback */ } })
</script>

<template>
  <div class="app-shell" :class="{ collapsed }">
    <aside class="sidebar">
      <router-link class="brand" to="/" aria-label="零售镜像首页"><span class="brand-mark"><i></i><i></i><i></i><i></i></span><span class="brand-name">零售镜像<small>RETAIL INSIGHT</small></span></router-link>
      <div class="workspace-label">营销工作空间</div>
      <nav><router-link v-for="link in links" :key="link.path" :to="link.path" class="nav-link" :class="{ active: route.path === link.path }" :title="link.label"><el-icon><component :is="link.icon" /></el-icon><span>{{ link.label }}</span><el-icon class="nav-arrow"><ArrowRight /></el-icon></router-link></nav>
      <div class="sidebar-bottom"><div class="connection-status"><span class="status-dot"></span><div>本地业务工作台<small>数据留存在本机</small></div></div><router-link to="/settings" class="nav-link" :class="{ active: route.path === '/settings' }" title="系统设置"><el-icon><Setting /></el-icon><span>系统设置</span></router-link><div class="profile-badge"><span>零</span><div>零售运营团队<small>分析工作台 · v1.0</small></div></div></div>
    </aside>
    <div class="main-shell">
      <header class="topbar"><div class="breadcrumb"><el-button text circle aria-label="收起或展开菜单" @click="collapsed = !collapsed"><el-icon><Fold /></el-icon></el-button><span>工作空间</span><span class="crumb-separator">/</span><strong>{{ route.meta.title }}</strong></div><div class="topbar-right"><span class="live-indicator"><span class="status-dot"></span> 数据已连接</span><span class="observation">观察日 {{ snapshotDate }}</span><span class="avatar">零</span></div></header>
      <main><div class="page-heading"><div><div class="eyebrow">RETAIL INTELLIGENCE PLATFORM</div><h1>{{ route.meta.title }}</h1><p>{{ route.meta.subtitle }}</p></div><div id="page-actions"></div></div><router-view /></main>
      <footer class="app-footer"><span>零售镜像 · 用户画像与精准营销分析平台</span><span>让数据回到业务</span></footer>
    </div>
  </div>
</template>
