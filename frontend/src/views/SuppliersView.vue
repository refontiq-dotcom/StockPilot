<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { Pencil, Plus, Search } from 'lucide-vue-next'
import { http, apiErrorOf } from '../api/http'
import { useApi } from '../composables/useApi'
import { useAuthStore } from '../stores/auth'
import type { Paginated, SupplierPublic, SupplierWithStats, SupplierInput, SupplierUpdate, SupplierBalance } from '../types/api'
import { formatCurrency } from '../utils/format'

const auth = useAuthStore()
const isAdmin = computed(() => auth.user?.role === 'admin')

const suppliers = useApi<Paginated<SupplierPublic>>(() =>
  http.get<Paginated<SupplierPublic>>('/suppliers', { params: { active_only: true, page_size: 50 } }).then((r) => r.data),
)

const query = ref('')

async function refresh() {
  void suppliers.run()
}

onMounted(() => {
  void refresh()
})

// --- Formulaire création / édition ---
interface FormState {
  name: string
  phone: string
  email: string
  address: string
  notes: string
  active: boolean
}

const emptyForm = (): FormState => ({
  name: '',
  phone: '',
  email: '',
  address: '',
  notes: '',
  active: true,
})

const editing = ref(false)
const editingId = ref<string | null>(null)
const form = ref(emptyForm())
const formError = ref<string | null>(null)
const detailSupplier = ref<SupplierWithStats | null>(null)
const detailBalance = ref<SupplierBalance | null>(null)
const loadingDetail = ref(false)

function openCreate() {
  form.value = emptyForm()
  editingId.value = null
  formError.value = null
  editing.value = true
}

async function openEdit(supplier: SupplierPublic) {
  form.value = {
    name: supplier.name,
    phone: supplier.phone ?? '',
    email: supplier.email ?? '',
    address: supplier.address ?? '',
    notes: supplier.notes ?? '',
    active: supplier.active,
  }
  editingId.value = supplier.id
  formError.value = null
  editing.value = true
}

async function openDetail(supplier: SupplierPublic) {
  loadingDetail.value = true
  try {
    const { data: s } = await http.get<SupplierWithStats>(`/suppliers/${supplier.id}`)
    detailSupplier.value = s
    const { data: b } = await http.get<SupplierBalance>(`/suppliers/${supplier.id}/balance`)
    detailBalance.value = b
  } catch (error) {
    formError.value = apiErrorOf(error).detail
  } finally {
    loadingDetail.value = false
  }
}

function close() {
  editing.value = false
  detailSupplier.value = null
  detailBalance.value = null
}

async function save() {
  formError.value = null
  const f = form.value
  const payload = {
    name: f.name,
    phone: f.phone || undefined,
    email: f.email || undefined,
    address: f.address || undefined,
    notes: f.notes || undefined,
    active: f.active,
  }
  try {
    if (editingId.value) {
      const update: SupplierUpdate = payload
      await http.patch(`/suppliers/${editingId.value}`, update)
    } else {
      const create: SupplierInput = payload
      await http.post('/suppliers', create)
    }
    close()
    void refresh()
  } catch (error) {
    formError.value = apiErrorOf(error).detail
  }
}

async function remove(supplier: SupplierPublic) {
  if (!confirm(`Supprimer le fournisseur « ${supplier.name} » ?`)) return
  try {
    await http.delete(`/suppliers/${supplier.id}`)
    void refresh()
  } catch (error) {
    formError.value = apiErrorOf(error).detail
  }
}

const statusLabel = (active: boolean) => active ? 'Actif' : 'Inactif'
const statusClass = (active: boolean) => active ? 'badge--ok' : 'badge--out'
</script>

<template>
  <div class="suppliers">
    <div class="suppliers__bar">
      <div class="suppliers__search">
        <Search :size="16" class="suppliers__search-icon" />
        <input v-model="query" class="input" placeholder="Rechercher un fournisseur…" @keyup.enter="refresh" />
      </div>
      <button v-if="isAdmin" class="btn btn--primary" @click="openCreate">
        <Plus :size="16" />
        <span>Nouveau fournisseur</span>
      </button>
    </div>

    <div class="card card--flat suppliers__panel">
      <table v-if="suppliers.data?.items.length" class="table">
        <thead>
          <tr>
            <th>Fournisseur</th>
            <th>Téléphone</th>
            <th>Email</th>
            <th>Achats (FCFA)</th>
            <th>Payé (FCFA)</th>
            <th>Dû (FCFA)</th>
            <th>Statut</th>
            <th v-if="isAdmin"></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="supplier in suppliers.data.items" :key="supplier.id" @click="openDetail(supplier)" style="cursor: pointer;">
            <td>
              {{ supplier.name }}
              <div class="muted suppliers__notes" v-if="supplier.notes">{{ supplier.notes }}</div>
            </td>
            <td>{{ supplier.phone ?? '—' }}</td>
            <td>{{ supplier.email ?? '—' }}</td>
            <td>{{ formatCurrency(supplier.total_purchased_xof) }}</td>
            <td>{{ formatCurrency(supplier.total_paid_xof) }}</td>
            <td :class="{ 'text-danger': supplier.due_xof > 0 }">{{ formatCurrency(supplier.due_xof) }}</td>
            <td>
              <span class="badge" :class="statusClass(supplier.active)">{{ statusLabel(supplier.active) }}</span>
            </td>
            <td v-if="isAdmin" class="suppliers__actions">
              <button class="btn btn--ghost btn--sm" @click.stop="openEdit(supplier)">
                <Pencil :size="14" />
              </button>
              <button class="btn btn--ghost btn--sm" @click.stop="remove(supplier)">
                <span>Suppr.</span>
              </button>
            </td>
          </tr>
        </tbody>
      </table>
      <p v-else-if="suppliers.error" class="empty">{{ suppliers.error }}</p>
      <p v-else class="empty muted">Aucun fournisseur pour le moment.</p>
    </div>

    <!-- Dialog création / édition -->
    <dialog :open="editing" class="suppliers__dialog" @close="close">
      <h2 class="suppliers__dialog-title">{{ editingId ? 'Modifier le fournisseur' : 'Nouveau fournisseur' }}</h2>

      <p v-if="formError" class="suppliers__dialog-error">{{ formError }}</p>

      <div class="suppliers__form">
        <label class="label">Nom *
          <input v-model="form.name" class="input" required minlength="2" maxlength="120" />
        </label>
        <label class="label">Téléphone
          <input v-model="form.phone" class="input" maxlength="40" />
        </label>
        <label class="label">Email
          <input v-model="form.email" class="input" type="email" maxlength="200" />
        </label>
        <label class="label">Adresse
          <textarea v-model="form.address" class="input" maxlength="400" rows="2"></textarea>
        </label>
        <label class="label">Notes
          <textarea v-model="form.notes" class="input" maxlength="2000" rows="3"></textarea>
        </label>
        <label class="label checkbox-label" v-if="editingId">
          <input type="checkbox" v-model="form.active" />
          <span>Actif</span>
        </label>
      </div>

      <footer class="suppliers__dialog-footer">
        <button class="btn btn--ghost" @click="close">Annuler</button>
        <button class="btn btn--primary" @click="save">{{ editingId ? 'Enregistrer' : 'Créer le fournisseur' }}</button>
      </footer>
    </dialog>

    <!-- Dialog détail -->
    <dialog v-if="detailSupplier" :open="true" class="suppliers__dialog suppliers__dialog--detail" @close="close">
      <h2 class="suppliers__dialog-title">Détail : {{ detailSupplier.name }}</h2>

      <div class="suppliers__detail-grid">
        <div class="detail-section">
          <h3>Informations</h3>
          <div class="detail-row"><span class="detail-label">Téléphone</span> <span>{{ detailSupplier.phone ?? '—' }}</span></div>
          <div class="detail-row"><span class="detail-label">Email</span> <span>{{ detailSupplier.email ?? '—' }}</span></div>
          <div class="detail-row"><span class="detail-label">Adresse</span> <span>{{ detailSupplier.address ?? '—' }}</span></div>
          <div class="detail-row"><span class="detail-label">Notes</span> <span>{{ detailSupplier.notes ?? '—' }}</span></div>
          <div class="detail-row"><span class="detail-label">Statut</span> <span><span class="badge" :class="statusClass(detailSupplier.active)">{{ statusLabel(detailSupplier.active) }}</span></span></div>
          <div class="detail-row"><span class="detail-label">Créé le</span> <span>{{ new Date(detailSupplier.created_at).toLocaleDateString('fr-FR') }}</span></div>
        </div>

        <div class="detail-section">
          <h3>Soldes (FCFA)</h3>
          <div class="detail-row"><span class="detail-label">Achats cumulés</span> <span>{{ formatCurrency(detailSupplier.total_purchased_xof) }}</span></div>
          <div class="detail-row"><span class="detail-label">Payé</span> <span>{{ formatCurrency(detailSupplier.total_paid_xof) }}</span></div>
          <div class="detail-row"><span class="detail-label" :class="{ 'text-danger': (detailBalance?.due_xof ?? 0) > 0 }">Dû</span> <span :class="{ 'text-danger': (detailBalance?.due_xof ?? 0) > 0 }">{{ formatCurrency(detailBalance?.due_xof ?? 0) }}</span></div>
          <div class="detail-row"><span class="detail-label">Nombre d'achats</span> <span>{{ detailSupplier.purchase_count }}</span></div>
        </div>
      </div>

      <footer class="suppliers__dialog-footer">
        <button class="btn btn--ghost" @click="close">Fermer</button>
        <button v-if="isAdmin" class="btn btn--primary" @click="openEdit(detailSupplier)">Modifier</button>
      </footer>
    </dialog>
  </div>
</template>

<style scoped>
.suppliers {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.suppliers__bar {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
}

.suppliers__search {
  position: relative;
  flex: 1;
  max-width: 320px;
}

.suppliers__search-icon {
  position: absolute;
  left: 12px;
  top: 50%;
  transform: translateY(-50%);
  color: var(--color-text-muted);
}

.suppliers__search .input {
  padding-left: 34px;
}

.suppliers__panel {
  overflow-x: auto;
  padding: 0;
}

.suppliers__panel .table th:first-child,
.suppliers__panel .table td:first-child {
  padding-left: 16px;
}

.suppliers__panel .table th:last-child,
.suppliers__panel .table td:last-child {
  padding-right: 16px;
}

.suppliers__notes {
  font-size: 12px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 300px;
}

.suppliers__actions {
  display: flex;
  gap: 6px;
  justify-content: flex-end;
}

.btn--sm {
  padding: 6px 10px;
  font-size: 13px;
}

.suppliers__dialog,
.suppliers__dialog--detail {
  margin: auto;
  padding: 0;
  border: none;
  border-radius: var(--radius-card);
  width: min(560px, 92vw);
  max-height: 90vh;
  overflow: auto;
  box-shadow: var(--shadow-card);
}

.suppliers__dialog::backdrop,
.suppliers__dialog--detail::backdrop {
  background: rgba(17, 24, 39, 0.5);
}

.suppliers__dialog-title {
  margin: 0;
  padding: 20px 24px;
  font-size: 18px;
  border-bottom: 1px solid var(--color-border);
}

.suppliers__dialog-error {
  margin: 16px 24px 0;
  padding: 10px 12px;
  border-radius: var(--radius-input);
  background: var(--color-danger-soft);
  color: var(--color-danger);
  font-size: 13px;
}

.suppliers__form {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
  padding: 20px 24px;
}

.suppliers__form .label {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-bottom: 0;
}

.suppliers__form .checkbox-label {
  flex-direction: row;
  align-items: center;
  gap: 8px;
  grid-column: span 2;
}

.suppliers__dialog-footer {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  padding: 16px 24px;
  border-top: 1px solid var(--color-border);
  background: var(--color-bg);
}

.suppliers__detail-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 24px;
  padding: 20px 24px;
}

.detail-section h3 {
  margin: 0 0 16px;
  font-size: 14px;
  font-weight: 600;
  color: var(--color-text);
  border-bottom: 1px solid var(--color-border);
  padding-bottom: 8px;
}

.detail-row {
  display: flex;
  justify-content: space-between;
  padding: 8px 0;
  border-bottom: 1px solid var(--color-border);
  font-size: 13px;
}

.detail-row:last-child {
  border-bottom: none;
}

.detail-label {
  color: var(--color-text-muted);
  font-weight: 500;
}

.text-danger {
  color: var(--color-danger);
}

@media (max-width: 768px) {
  .suppliers__form {
    grid-template-columns: 1fr;
  }

  .suppliers__form .checkbox-label {
    grid-column: span 1;
  }

  .suppliers__detail-grid {
    grid-template-columns: 1fr;
  }
}
</style>