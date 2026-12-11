/**
 * Routes + garde d'authentification.
 *
 * - `/login`, `/register` : accessibles uniquement si non connecté.
 * - Le reste vit sous `AppLayout` (sidebar) et exige une session : sinon
 *   redirection vers `/login` avec `?redirect=` pour revenir à l'endroit voulu.
 */

import { createRouter, createWebHistory } from 'vue-router'
import AppLayout from '../components/AppLayout.vue'
import { useAuthStore } from '../stores/auth'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/login',
      name: 'login',
      component: () => import('../views/LoginView.vue'),
      meta: { guestOnly: true },
    },
    {
      path: '/register',
      name: 'register',
      component: () => import('../views/RegisterView.vue'),
      meta: { guestOnly: true },
    },
    {
      path: '/',
      component: AppLayout,
      meta: { requiresAuth: true },
      children: [
        { path: '', redirect: '/dashboard' },
        { path: 'dashboard', name: 'dashboard', component: () => import('../views/DashboardView.vue') },
        { path: 'products', name: 'products', component: () => import('../views/ProductsView.vue') },
        { path: 'categories', name: 'categories', component: () => import('../views/CategoriesView.vue') },
        { path: 'movements', name: 'movements', component: () => import('../views/MovementsView.vue') },
        { path: 'sales', name: 'sales', component: () => import('../views/SalesView.vue') },
        { path: 'customers', name: 'customers', component: () => import('../views/CustomersView.vue') },
        { path: 'history', name: 'history', component: () => import('../views/HistoryView.vue') },
        { path: 'suppliers', name: 'suppliers', component: () => import('../views/SuppliersView.vue') },
        { path: 'carriers', name: 'carriers', component: () => import('../views/CarriersView.vue') },
        { path: 'purchases', name: 'purchases', component: () => import('../views/PurchasesView.vue') },
        { path: 'receptions', name: 'receptions', component: () => import('../views/ReceptionsView.vue') },
        { path: 'settings', name: 'settings', component: () => import('../views/SettingsView.vue') },
      ],
    },
    { path: '/:pathMatch(.*)*', redirect: '/dashboard' },
  ],
})

router.beforeEach((to) => {
  const auth = useAuthStore()
  const isGuestPage = Boolean(to.matched.some((record) => record.meta.guestOnly))
  const requiresAuth = !isGuestPage

  if (requiresAuth && !auth.isAuthenticated) {
    return { name: 'login', query: to.fullPath !== '/' ? { redirect: to.fullPath } : {} }
  }
  if (isGuestPage && auth.isAuthenticated) {
    return { name: 'dashboard' }
  }
  return true
})

export default router
