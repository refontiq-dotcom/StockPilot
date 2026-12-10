<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { Pencil, Plus, Search } from 'lucide-vue-next'
import { http, apiErrorOf } from '../api/http'
import { useApi } from '../composables/useApi'
import { useAuthStore } from '../stores/auth'
import type { CategoryWithCount, Paginated, ProductInput, ProductPublic, ProductUpdateInput } from '../types/api'
import { formatCurrency, statusLabel } from '../utils/format'

const auth = useAuthStore()
const isAdmin = computed(() => auth.user?.role === 'admin')

const products = useApi<Paginated<ProductPublic>>(() =>
  http.get<Paginated<ProductPublic>>('/products', { params: { search: query.value, page_size: 50 } }).then((r) => r.data),
)

const query = ref('')
const categories = ref<CategoryWithCount[]>([])

async function loadCategories() {
  const { data } = await http.get<CategoryWithCount[]>('/categories')
  categories.value = data
}

async function refresh() {
  void products.run()
}

onMounted(() => {
  void products.run()
  void loadCategories()
})

// --- Formulaire création / édition ---
interface FormState {
  name: string
  sku: string
  description: string
  purchase_price: number
  selling_price: number
  quantity: number
  minimum_quantity: number
  category_id: string | null
}

const emptyForm = (): FormState => ({
  name: '',
  sku: '',
  description: '',
  purchase_price: 0,
  selling_price: 0,
  quantity: 0,
  minimum_quantity: 0,
  category_id: null,
})

const editing = ref(false)
const editingId = ref<string | null>(null)
const form = ref(emptyForm())
const formError = ref<string | null>(null)

function openCreate() {
  form.value = emptyForm()
  editingId.value = null
  formError.value = null
  editing.value = true
}

function openEdit(product: ProductPublic) {
  form.value = {
    name: product.name,
    sku: product.sku,
    description: product.description ?? '',
    purchase_price: product.purchase_price,
    selling_price: product.selling_price,
    quantity: product.quantity,
    minimum_quantity: product.minimum_quantity,
    category_id: product.category_id,
  }
  editingId.value = product.id
  formError.value = null
  editing.value = true
}

function close() {
  editing.value = false
}

async function save() {
  formError.value = null
  const f = form.value
  const clean = {
    name: f.name,
    sku: f.sku,
    description: f.description || undefined,
    category_id: f.category_id,
    purchase_price: Number(f.purchase_price),
    selling_price: Number(f.selling_price),
    minimum_quantity: Number(f.minimum_quantity),
  }
  try {
    if (editingId.value) {
      // ProductUpdate exclut `quantity` : le stock ne se modifie que par mouvements.
      const update: ProductUpdateInput = clean
      await http.patch(`/products/${editingId.value}`, update)
    } else {
      const payload: ProductInput = { ...clean, quantity: Number(f.quantity) }
      await http.post('/products', payload)
    }
    close()
    void refresh()
  } catch (error) {
    formError.value = apiErrorOf(error).detail
  }
}

async function remove(product: ProductPublic) {
  // Soft delete côté API (règle 9) : un produit avec historique passe en inactif.
  if (!confirm(`Supprimer « ${product.name} » ?`)) return
  try {
    await http.delete(`/products/${product.id}`)
    void refresh()
  } catch (error) {
    formError.value = apiErrorOf(error).detail
  }
}

const categoryName = (id: string | null) => categories.value.find((c) => c.id === id)?.name ?? '—'
</script>

<template>
  <div class="products">
    <div class="products__bar">
      <div class="products__search">
        <Search :size="16" class="products__search-icon" />
        <input v-model="query" class="input" placeholder="Rechercher un produit…" @keyup.enter="refresh" />
      </div>
      <button v-if="isAdmin" class="btn btn--primary" @click="openCreate">
        <Plus :size="16" />
        <span>Nouveau produit</span>
      </button>
    </div>

    <div class="card card--flat products__panel">
      <table v-if="products.data?.items.length" class="table">
        <thead>
          <tr>
            <th>Produit</th>
            <th>Catégorie</th>
            <th>Prix</th>
            <th>Quantité</th>
            <th>Statut</th>
            <th v-if="isAdmin"></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="product in products.data.items" :key="product.id">
            <td>
              {{ product.name }}
              <div class="muted products__sku">{{ product.sku }}</div>
            </td>
            <td>{{ categoryName(product.category_id) }}</td>
            <td>{{ formatCurrency(product.selling_price) }}</td>
            <td>{{ product.quantity }}</td>
            <td>
              <span class="badge" :class="`badge--${product.status}`">{{ statusLabel(product.status) }}</span>
            </td>
            <td v-if="isAdmin" class="products__actions">
              <button class="btn btn--ghost btn--sm" @click="openEdit(product)">
                <Pencil :size="14" />
              </button>
              <button class="btn btn--ghost btn--sm" @click="remove(product)">
                <span>Suppr.</span>
              </button>
            </td>
          </tr>
        </tbody>
      </table>
      <p v-else-if="products.error" class="empty">{{ products.error }}</p>
      <p v-else class="empty muted">Aucun produit pour le moment.</p>
    </div>

    <dialog :open="editing" class="products__dialog" @close="close">
      <h2 class="products__dialog-title">{{ editingId ? 'Modifier le produit' : 'Nouveau produit' }}</h2>

      <p v-if="formError" class="products__dialog-error">{{ formError }}</p>

      <div class="products__form">
        <label class="label">Nom
          <input v-model="form.name" class="input" required minlength="1" />
        </label>
        <label class="label">SKU
          <input v-model="form.sku" class="input" required minlength="1" :disabled="Boolean(editingId)" />
        </label>
        <label class="label">Catégorie
          <select v-model="form.category_id" class="select">
            <option :value="null">— Aucune —</option>
            <option v-for="cat in categories" :key="cat.id" :value="cat.id">{{ cat.name }}</option>
          </select>
        </label>
        <label class="label">Prix d'achat
          <input v-model.number="form.purchase_price" class="input" type="number" min="0" step="0.01" />
        </label>
        <label class="label">Prix de vente
          <input v-model.number="form.selling_price" class="input" type="number" min="0" step="0.01" />
        </label>
        <template v-if="!editingId">
          <label class="label">Quantité initiale
            <input v-model.number="form.quantity" class="input" type="number" min="0" step="1" />
          </label>
        </template>
        <label class="label">Seuil d'alerte
          <input v-model.number="form.minimum_quantity" class="input" type="number" min="0" step="1" />
        </label>
      </div>

      <footer class="products__dialog-footer">
        <button class="btn btn--ghost" @click="close">Annuler</button>
        <button class="btn btn--primary" @click="save">{{ editingId ? 'Enregistrer' : 'Créer le produit' }}</button>
      </footer>
    </dialog>
  </div>
</template>

<style scoped>
.products {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.products__bar {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
}

.products__search {
  position: relative;
  flex: 1;
  max-width: 320px;
}

.products__search-icon {
  position: absolute;
  left: 12px;
  top: 50%;
  transform: translateY(-50%);
  color: var(--color-text-muted);
}

.products__search .input {
  padding-left: 34px;
}

.products__panel {
  overflow-x: auto;
  padding: 0;
}

.products__panel .table th:first-child,
.products__panel .table td:first-child {
  padding-left: 16px;
}

.products__panel .table th:last-child,
.products__panel .table td:last-child {
  padding-right: 16px;
}

.products__sku {
  font-size: 12px;
}

.products__actions {
  display: flex;
  gap: 6px;
  justify-content: flex-end;
}

.btn--sm {
  padding: 6px 10px;
  font-size: 13px;
}

.products__dialog {
  margin: auto;
  padding: 0;
  border: none;
  border-radius: var(--radius-card);
  width: min(560px, 92vw);
  box-shadow: var(--shadow-card);
  overflow: hidden;
}

.products__dialog::backdrop {
  background: rgba(17, 24, 39, 0.5);
}

.products__dialog-title {
  margin: 0;
  padding: 20px 24px;
  font-size: 18px;
  border-bottom: 1px solid var(--color-border);
}

.products__dialog-error {
  margin: 16px 24px 0;
  padding: 10px 12px;
  border-radius: var(--radius-input);
  background: var(--color-danger-soft);
  color: var(--color-danger);
  font-size: 13px;
}

.products__form {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
  padding: 20px 24px;
}

.products__form .label {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-bottom: 0;
}

.products__dialog-footer {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  padding: 16px 24px;
  border-top: 1px solid var(--color-border);
  background: var(--color-bg);
}

@media (max-width: 560px) {
  .products__form {
    grid-template-columns: 1fr;
  }
}
</style>
