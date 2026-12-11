<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Boxes,
  FolderTree,
  LayoutDashboard,
  LogOut,
  Package,
  PlusCircle,
  ScrollText,
  Settings,
  Truck,
  ShoppingBag,
  Factory,
  FileText,
} from 'lucide-vue-next'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()

const nav = [
  { to: '/dashboard', icon: LayoutDashboard, label: 'Tableau de bord' },
  { to: '/products', icon: Package, label: 'Produits' },
  { to: '/categories', icon: FolderTree, label: 'Catégories' },
  { to: '/movements', icon: PlusCircle, label: 'Mouvements' },
  { to: '/history', icon: ScrollText, label: 'Historique' },
  { to: '/suppliers', icon: Factory, label: 'Fournisseurs' },
  { to: '/carriers', icon: Truck, label: 'Transitaires' },
  { to: '/purchases', icon: ShoppingBag, label: 'Achats' },
  { to: '/receptions', icon: FileText, label: 'Réceptions' },
  { to: '/settings', icon: Settings, label: 'Paramètres' },
]

const currentTitle = computed(() => {
  const item = nav.find((n) => n.to === route.path)
  return item?.label ?? 'StockPilot'
})

function logout() {
  auth.logout()
  void router.push({ name: 'login' })
}
</script>

<template>
  <div class="layout">
    <aside class="sidebar">
      <div class="sidebar__brand">
        <Boxes :size="22" class="sidebar__logo" />
        <span>StockPilot</span>
      </div>

      <nav class="sidebar__nav">
        <RouterLink
          v-for="item in nav"
          :key="item.to"
          :to="item.to"
          class="sidebar__link"
          :class="{ 'sidebar__link--active': route.path === item.to }"
        >
          <component :is="item.icon" :size="18" />
          <span>{{ item.label }}</span>
        </RouterLink>
      </nav>

      <div class="sidebar__footer">
        <div class="sidebar__user">
          <div class="sidebar__user-name">{{ auth.user?.full_name }}</div>
          <div class="sidebar__user-email muted">{{ auth.user?.account_name }}</div>
        </div>
        <button class="sidebar__logout" type="button" @click="logout">
          <LogOut :size="16" />
          <span>Déconnexion</span>
        </button>
      </div>
    </aside>

    <div class="content">
      <header class="topbar">
        <h1 class="topbar__title">{{ currentTitle }}</h1>
        <span class="topbar__badge muted">{{ auth.user?.role === 'admin' ? 'Administrateur' : 'Utilisateur' }}</span>
      </header>
      <main class="topbar__body">
        <RouterView />
      </main>
    </div>
  </div>
</template>

<style scoped>
.layout {
  display: flex;
  min-height: 100vh;
}

.sidebar {
  width: var(--sidebar-width);
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  background: var(--color-sidebar);
  color: var(--color-sidebar-text);
}

.sidebar__brand {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 20px 16px;
  font-weight: 700;
  font-size: 16px;
  color: var(--color-sidebar-active);
}

.sidebar__logo {
  color: var(--color-accent);
}

.sidebar__nav {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 8px 12px;
  flex: 1;
}

.sidebar__link {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 12px;
  border-radius: var(--radius-input);
  color: var(--color-sidebar-text);
  text-decoration: none;
  font-weight: 500;
  transition: background 0.15s ease, color 0.15s ease;
}

.sidebar__link:hover {
  background: var(--color-sidebar-hover);
  color: var(--color-sidebar-active);
}

.sidebar__link--active {
  background: var(--color-accent);
  color: #fff;
}

.sidebar__footer {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 16px;
  border-top: 1px solid rgba(255, 255, 255, 0.08);
}

.sidebar__user-name {
  font-size: 13px;
  font-weight: 600;
  color: var(--color-sidebar-active);
}

.sidebar__user-email {
  font-size: 12px;
  color: var(--color-sidebar-text);
}

.sidebar__logout {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 10px;
  border: none;
  border-radius: var(--radius-input);
  background: transparent;
  color: var(--color-sidebar-text);
  font-family: inherit;
  font-size: 13px;
  cursor: pointer;
}

.sidebar__logout:hover {
  background: var(--color-danger-soft);
  color: var(--color-danger);
}

.content {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px 24px;
  background: var(--color-surface);
  border-bottom: 1px solid var(--color-border);
}

.topbar__title {
  margin: 0;
  font-size: 18px;
  font-weight: 700;
}

.topbar__badge {
  font-size: 12px;
  font-weight: 600;
  padding: 4px 10px;
  border-radius: 999px;
  background: var(--color-accent-soft);
  color: var(--color-accent);
}

.topbar__body {
  padding: 24px;
}

@media (max-width: 768px) {
  .layout {
    flex-direction: column;
  }
  .sidebar {
    width: 100%;
  }
}
</style>
