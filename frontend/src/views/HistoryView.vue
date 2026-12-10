<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { Package, Search } from 'lucide-vue-next'
import { http } from '../api/http'
import { useApi } from '../composables/useApi'
import type { Movement, Paginated, ProductPublic } from '../types/api'
import { formatDateTime } from '../utils/format'

const products = useApi<Paginated<ProductPublic>>(() =>
  http.get<Paginated<ProductPublic>>('/products', { params: { page_size: 100 } }).then((r) => r.data),
)

onMounted(() => {
  void products.run()
})

const search = ref('')
const selectedId = ref<string | null>(null)
const page = ref(1)

const filtered = computed(() => {
  const items = products.data?.items ?? []
  const q = search.value.trim().toLowerCase()
  if (!q) return items
  return items.filter((p) => p.name.toLowerCase().includes(q) || p.sku.toLowerCase().includes(q))
})

// Un produit est sélectionné par défaut dès que la liste est chargée.
watch(
  () => products.data,
  (data) => {
    if (data && !selectedId.value && data.items.length) {
      selectedId.value = data.items[0].id
    }
  },
  { immediate: true },
)

const history = useApi<Paginated<Movement>>(() =>
  http.get<Paginated<Movement>>(`/movements/${selectedId.value}`, { params: { page: page.value, page_size: 20 } }).then(
    (r) => r.data,
  ),
)

async function load() {
  if (!selectedId.value) {
    history.data = null
    return
  }
  await history.run()
}

function go(delta: number) {
  const next = page.value + delta
  if (next < 1) return
  page.value = next
  void load()
}

function changeSelection(id: string | null) {
  selectedId.value = id
  page.value = 1
  void load()
}

const selectedProduct = computed(() => products.data?.items.find((p) => p.id === selectedId.value) ?? null)
const totalPages = computed(() => {
  const p = history.data
  if (!p || !p.total || !p.page_size) return 0
  return Math.max(1, Math.ceil(p.total / p.page_size))
})
</script>

<template>
  <div class="hist">
    <div class="hist__bar">
      <div class="hist__search">
        <Search :size="16" class="hist__search-icon" />
        <input v-model="search" class="input" placeholder="Rechercher un produit…" />
      </div>
      <label class="hist__pick">
        <span class="muted">Produit</span>
        <select v-model="selectedId" class="select" @change="changeSelection(selectedId)">
          <option value="">— Choisir un produit —</option>
          <option v-for="p in filtered" :key="p.id" :value="p.id">{{ p.name }}</option>
        </select>
      </label>
    </div>

    <template v-if="selectedProduct">
      <div class="hist__head">
        <div class="hist__head-id">
          <Package :size="18" class="hist__head-icon" />
          <div>
            <h2 class="hist__title">{{ selectedProduct.name }}</h2>
            <p class="muted hist__sub">{{ selectedProduct.sku }} · stock actuel : {{ selectedProduct.quantity }}</p>
          </div>
        </div>
      </div>

      <div class="card card--flat hist__panel">
        <table v-if="history.data?.items.length" class="table">
          <thead>
            <tr>
              <th>Date</th>
              <th>Type</th>
              <th>Quantité</th>
              <th>Stock avant</th>
              <th>Stock après</th>
              <th>Motif</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="m in history.data.items" :key="m.id">
              <td class="muted">{{ formatDateTime(m.created_at) }}</td>
              <td>
                <span class="badge" :class="m.movement_type === 'in' ? 'badge--ok' : 'badge--low'">
                  {{ m.movement_type === 'in' ? 'Entrée' : 'Sortie' }}
                </span>
              </td>
              <td class="hist__delta">{{ m.movement_type === 'in' ? '+' : '−' }}{{ m.quantity }}</td>
              <td>{{ m.previous_quantity }}</td>
              <td>{{ m.new_quantity }}</td>
              <td class="muted">{{ m.reason ?? '—' }}</td>
            </tr>
          </tbody>
        </table>
        <p v-else-if="history.error" class="empty">{{ history.error }}</p>
        <p v-else class="empty muted">Aucun mouvement pour ce produit.</p>
      </div>

      <div v-if="totalPages > 1" class="hist__pager">
        <button class="btn btn--ghost" :disabled="page <= 1" @click="go(-1)">Précédent</button>
        <span class="muted">Page {{ page }} / {{ totalPages }}</span>
        <button class="btn btn--ghost" :disabled="page >= totalPages" @click="go(1)">Suivant</button>
      </div>
    </template>

    <p v-else class="empty muted">Sélectionnez un produit pour afficher son historique de mouvements.</p>
  </div>
</template>

<style scoped>
.hist {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.hist__bar {
  display: flex;
  gap: 16px;
  align-items: flex-end;
  flex-wrap: wrap;
}

.hist__search {
  position: relative;
  flex: 1;
  min-width: 220px;
  max-width: 360px;
}

.hist__search-icon {
  position: absolute;
  left: 12px;
  top: 50%;
  transform: translateY(-50%);
  color: var(--color-text-muted);
}

.hist__search .input {
  padding-left: 34px;
}

.hist__pick {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 240px;
}

.hist__head-id {
  display: flex;
  align-items: center;
  gap: 12px;
}

.hist__head-icon {
  color: var(--color-accent);
}

.hist__title {
  margin: 0;
  font-size: 16px;
}

.hist__sub {
  margin: 0;
  font-size: 13px;
}

.hist__panel {
  padding: 0;
  overflow-x: auto;
}

.hist__panel .table th:first-child,
.hist__panel .table td:first-child {
  padding-left: 16px;
}

.hist__panel .table th:last-child,
.hist__panel .table td:last-child {
  padding-right: 16px;
}

.hist__delta {
  font-weight: 600;
}

.hist__pager {
  display: flex;
  align-items: center;
  gap: 12px;
}
</style>
