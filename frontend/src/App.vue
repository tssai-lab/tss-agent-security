<template>
  <el-container class="app-shell">
    <el-aside width="224px" class="sidebar">
      <div class="brand">
        <div class="brand-mark">AS</div>
        <div>
          <div class="brand-title">智能体安全平台</div>
          <div class="brand-sub">概念验证演示 · 红蓝对抗</div>
        </div>
      </div>

      <el-menu
        :default-active="route.path"
        router
        class="side-menu"
        background-color="transparent"
        text-color="#c7d2e5"
        active-text-color="#ffffff"
      >
        <el-menu-item v-for="item in menu" :key="item.path" :index="item.path">
          <el-icon><component :is="item.icon" /></el-icon>
          <span>{{ item.label }}</span>
        </el-menu-item>
      </el-menu>

      <div class="sidebar-foot">
        <div>合成数据 · 本地沙箱</div>
        <div>不连接真实邮件与外部目标</div>
        <div>v0.1.0 · 内部评审</div>
      </div>
    </el-aside>

    <el-container>
      <el-header class="topbar">
        <div class="topbar-title">{{ route.meta.title || '智能体安全平台' }}</div>
        <div class="topbar-tags">
          <el-tag
            :type="health?.real_llm_enabled ? 'success' : 'info'"
            effect="dark"
            round
          >
            {{
              health?.real_llm_enabled
                ? 'DeepSeek 真实模式'
                : health
                  ? 'Mock 模式（可复现）'
                  : '模式检测中'
            }}
          </el-tag>
          <el-tag type="warning" effect="plain" round>合成数据</el-tag>
          <el-tag type="info" effect="plain" round>内部评审</el-tag>
        </div>
      </el-header>

      <el-main class="app-main">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'

import { api } from './shared/api/client'
import type { Health } from './shared/api/types'

const route = useRoute()
const health = ref<Health | null>(null)

const menu = [
  { path: '/dashboard', label: '总览', icon: 'Odometer' },
  { path: '/assets', label: '智能体资产', icon: 'Box' },
  { path: '/scan', label: '静态扫描', icon: 'DocumentSearch' },
  { path: '/redteam', label: '红队测试中心', icon: 'Aim' },
  { path: '/events', label: '事件与审计', icon: 'Bell' },
  { path: '/governance', label: '策略与审批', icon: 'Lock' },
  { path: '/about', label: '关于与合规', icon: 'InfoFilled' },
]

onMounted(async () => {
  try {
    health.value = await api.health()
  } catch {
    health.value = null
  }
})
</script>
