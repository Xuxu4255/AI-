import { createRouter, createWebHistory } from 'vue-router'
import { getToken } from '../api'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    { path: '/', redirect: { name: 'qa' } },
    { path: '/login', name: 'login', component: () => import('../views/Login.vue') },
    {
      path: '/register',
      name: 'register',
      component: () => import('../views/Login.vue'),
      props: { register: true },
    },
    {
      path: '/manager',
      component: () => import('../layouts/WorkspaceLayout.vue'),
      meta: { requiresAuth: true },
      children: [
        { path: '', redirect: { name: 'qa' } },
        {
          path: 'qa', name: 'qa', component: () => import('../views/Assistant.vue'),
          props: { mode: 'chat' }, meta: { title: 'AI 问答' },
        },
        {
          path: 'quiz', name: 'quiz', component: () => import('../views/Assistant.vue'),
          props: { mode: 'quiz' }, meta: { title: 'AI 出题' },
        },
        {
          path: 'writing', name: 'writing', component: () => import('../views/Writing.vue'),
          meta: { title: '写作' },
        },
        {
          path: 'knowledge', name: 'knowledge', component: () => import('../views/Knowledge.vue'),
          meta: { title: '知识检索' },
        },
        {
          path: 'users', name: 'users', component: () => import('../views/Users.vue'),
          meta: { title: '用户管理' },
        },
        {
          path: 'settings', name: 'settings', component: () => import('../views/Settings.vue'),
          meta: { title: '设置' },
        },
      ],
    },
    { path: '/:pathMatch(.*)*', redirect: { name: 'qa' } },
  ],
})

router.beforeEach((to) => {
  if (to.meta.requiresAuth && !getToken()) {
    return { name: 'login', query: { next: to.fullPath } }
  }
  if ((to.name === 'login' || to.name === 'register') && getToken()) {
    return { name: 'qa' }
  }
})

export default router
