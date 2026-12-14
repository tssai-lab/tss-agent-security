import { createRouter, createWebHistory } from 'vue-router'

const router = createRouter({
  // 生产挂在 /agent-security/ 下，开发为根路径
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    { path: '/', redirect: '/dashboard' },
    {
      path: '/dashboard',
      name: 'dashboard',
      component: () => import('../modules/blue/views/Dashboard.vue'),
      meta: { title: '总览' },
    },
    {
      path: '/assets',
      name: 'assets',
      component: () => import('../modules/blue/views/Assets.vue'),
      meta: { title: '智能体资产' },
    },
    {
      path: '/scan',
      name: 'scan',
      component: () => import('../modules/blue/views/Scan.vue'),
      meta: { title: '静态扫描' },
    },
    {
      path: '/redteam',
      name: 'redteam',
      component: () => import('../modules/red/views/RedTeam.vue'),
      meta: { title: '红队测试中心' },
    },
    {
      path: '/events',
      name: 'events',
      component: () => import('../modules/blue/views/Events.vue'),
      meta: { title: '事件与审计' },
    },
    {
      path: '/governance',
      name: 'governance',
      component: () => import('../modules/blue/views/Governance.vue'),
      meta: { title: '策略与审批' },
    },
    {
      path: '/about',
      name: 'about',
      component: () => import('../modules/blue/views/About.vue'),
      meta: { title: '关于与合规' },
    },
    { path: '/:pathMatch(.*)*', redirect: '/dashboard' },
  ],
})

export default router
