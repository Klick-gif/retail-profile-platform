import { createRouter, createWebHashHistory } from 'vue-router'
export default createRouter({ history: createWebHashHistory(), routes: [
  { path: '/', component: () => import('../views/Dashboard.vue'), meta: { title: '数据看板', subtitle: '洞察每一次连接，理解每一位用户' } },
  { path: '/data', component: () => import('../views/DataManagement.vue'), meta: { title: '数据管理', subtitle: '让多渠道数据汇成同一份用户理解' } },
  { path: '/profiles', component: () => import('../views/Profiles.vue'), meta: { title: '用户画像', subtitle: '从消费行为到生命周期，发现用户的不同' } },
  { path: '/segments', component: () => import('../views/Segments.vue'), meta: { title: '用户分群', subtitle: '把共性变成人群，把洞察变成行动' } },
  { path: '/marketing', component: () => import('../views/Marketing.vue'), meta: { title: '营销策略', subtitle: '为合适的人群，设计合适的沟通' } },
  { path: '/analysis', component: () => import('../views/Analysis.vue'), meta: { title: '效果分析', subtitle: '沿着触达、点击与转化，衡量每一份投入' } },
  { path: '/intelligence', component: () => import('../views/Intelligence.vue'), meta: { title: '智能分析', subtitle: '用自然语言探索数据，形成可执行的建议' } },
  { path: '/settings', component: () => import('../views/Settings.vue'), meta: { title: '系统设置', subtitle: '配置模型连接与画像观察口径，查看操作日志' } },
  { path: '/:pathMatch(.*)*', redirect: '/' },
] })
