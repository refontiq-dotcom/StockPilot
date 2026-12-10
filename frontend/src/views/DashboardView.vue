<script setup lang="ts">
import { onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { AlertTriangle, Package, PackageX, Wallet } from 'lucide-vue-next'
import { useApi } from '../composables/useApi'
import { http } from '../api/http'
import type { DashboardAlert, DashboardSummary } from '../types/api'
import { formatCurrency } from '../utils/format'

const router = useRouter()

const summary = useApi<DashboardSummary>(() => http.get<DashboardSummary>('/dashboard/summary').then((r) => r.data))
const alerts = useApi<DashboardAlert[]>(() => http.get<DashboardAlert[]>('/dashboard/alerts', { params: { limit: 5 } }).then((r) => r.data))

onMounted(() => {
  void summary.run()
  void alerts.run()
})

const tiles = [
  {
    key: 'products',
    icon: Package,
    label: 'Produits actifs',
    value: () => (summary.data ? String(summary.data.total_products) : '—'),
    tone: 'neutral' as const,
  },
  {
    key: 'value',
    icon: Wallet,
    label: 'Valeur du stock',
    value: () => (summary.data ? formatCurrency(summary.data.inventory_value) : '—'),
    tone: 'neutral' as const,
  },
  {
    key: 'low',
    icon: AlertTriangle,
    label: 'Stock faible',
    value: () => (summary.data ? String(summary.data.low_stock_count) : '—'),
    tone: 'warning' as const,
  },
  {
    key: 'out',
    icon: PackageX,
    label: 'Ruptures',
    value: () => (summary.data ? String(summary.data.out_of_stock_count) : '—'),
    tone: 'danger' as const,
  },
]
</script>

<template>
  <div class="dashboard">
    <div v-if="summary.error" class="card card--flat dashboard__error">{{ summary.error }}</div>

    <div v-if="summary.data" class="dashboard__grid">
      <article v-for="tile in tiles" :key="tile.key" class="card card--flat tile" :class="`tile--${tile.tone}`">
        <component :is="tile.icon" class="tile__icon" />
        <div class="tile__body">
          <span class="tile__label muted">{{ tile.label }}</span>
          <span class="tile__value">{{ tile.value() }}</span>
        </div>
      </article>
    </div>
    <p v-else-if="!summary.error" class="empty muted">Chargement du tableau de bord…</p>

    <section class="card">
      <h2 class="dashboard__h2">Alertes de stock</h2>
      <table v-if="alerts.data?.length" class="table">
        <thead>
          <tr>
            <th>Produit</th>
            <th>Quantité</th>
            <th>Seuil</th>
            <th>État</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="alert in alerts.data" :key="alert.product_id">
            <td>
              {{ alert.name }}
              <span class="muted">· {{ alert.sku }}</span>
            </td>
            <td>{{ alert.quantity }}</td>
            <td>{{ alert.minimum_quantity }}</td>
            <td>
              <span class="badge" :class="`badge--${alert.level}`">
                {{ alert.level === 'critical' ? 'Rupture' : 'Stock faible' }}
              </span>
            </td>
          </tr>
        </tbody>
      </table>
      <p v-else class="empty muted">Aucune alerte — votre stock est au vert.</p>
    </section>

    <div class="dashboard__actions">
      <RouterLink to="/movements" class="btn btn--ghost">Enregistrer un mouvement</RouterLink>
      <button class="btn btn--ghost" type="button" @click="() => router.push('/products')">
        Gérer les produits
      </button>
    </div>
  </div>
</template>

<style scoped>
.dashboard {
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.dashboard__error {
  background: var(--color-danger-soft);
  color: var(--color-danger);
}

.dashboard__grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 16px;
}

.tile {
  display: flex;
  gap: 14px;
  align-items: center;
}

.tile__icon {
  width: 42px;
  height: 42px;
  border-radius: 10px;
  display: grid;
  place-items: center;
  background: var(--color-accent-soft);
  color: var(--color-accent);
  flex-shrink: 0;
}

.tile--warning .tile__icon {
  background: var(--color-warning-soft);
  color: var(--color-warning);
}

.tile--danger .tile__icon {
  background: var(--color-danger-soft);
  color: var(--color-danger);
}

.tile__body {
  display: flex;
  flex-direction: column;
}

.tile__label {
  font-size: 12px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.04em;
}

.tile__value {
  font-size: 24px;
  font-weight: 700;
}

.dashboard__h2 {
  margin: 0 0 12px;
  font-size: 15px;
}

.dashboard__actions {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}

.empty {
  padding: 24px;
}
</style>
