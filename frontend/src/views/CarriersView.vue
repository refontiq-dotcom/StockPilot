<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { Pencil, Plus, Search } from 'lucide-vue-next'
import { http, apiErrorOf } from '../api/http'
import { useApi } from '../composables/useApi'
import { useAuthStore } from '../stores/auth'
import type { Paginated, CarrierPublic, CarrierWithStats, CarrierInput, CarrierUpdate } from '../types/api'
import { formatCurrency } from '../utils/format'

const auth = useAuthStore()
const isAdmin = computed(() => auth.user?.role === 'admin')

const carriers = useApi<Paginated<CarrierPublic>>(() =>
  http.get<Paginated<CarrierPublic>>('/carriers', { params: { active_only: true, page_size: 50 } }).then((r) => r.data),
)

const query = ref('')

async function refresh() {
  void carriers.run()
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
const detailCarrier = ref<CarrierWithStats | null>(null)
const loadingDetail = ref(false)

function openCreate() {
  form.value = emptyForm()
  editingId.value = null
  formError.value = null
  editing.value = true
}

async function openEdit(carrier: CarrierPublic) {
  form.value = {
    name: carrier.name,
    phone: carrier.phone ?? '',
    email: carrier.email ?? '',
    address: carrier.address ?? '',
    notes: carrier.notes ?? '',
    active: carrier.active,
  }
  editingId.value = carrier.id
  formError.value = null
  editing.value = true
}

async function openDetail(carrier: CarrierPublic) {
  loadingDetail.value = true
  try {
    const { data: c } = await http.get<CarrierWithStats>(`/carriers/${carrier.id}`)
    detailCarrier.value = c
  } catch (error) {
    formError.value = apiErrorOf(error).detail
  } finally {
    loadingDetail.value = false
  }
}

function close() {
  editing.value = false
  detailCarrier.value = null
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
      const update: CarrierUpdate = payload
      await http.patch(`/carriers/${editingId.value}`, update)
    } else {
      const create: CarrierInput = payload
      await http.post('/carriers', create)
    }
    close()
    void refresh()
  } catch (error) {
    formError.value = apiErrorOf(error).detail
  }
}

async function remove(carrier: CarrierPublic) {
  if (!confirm(`Supprimer le transitaire « ${carrier.name} » ?`)) return
  try {
    await http.delete(`/carriers/${carrier.id}`)
    void refresh()
  } catch (error) {
    formError.value = apiErrorOf(error).detail
  }
}

const statusLabel = (active: boolean) => active ? 'Actif' : 'Inactif'
const statusClass = (active: boolean) => active ? 'badge--ok' : 'badge--out'
</script>

<template>
  <div class="carriers">
    <div class="carriers__bar">
      <div class="carriers__search">
        <Search :size="16" class="carriers__search-icon" />
        <input v-model="query" class="input" placeholder="Rechercher un transitaire…" @keyup.enter="refresh" />
      </div>
      <button v-if="isAdmin" class="btn btn--primary" @click="openCreate">
        <Plus :size="16" />
        <span>Nouveau transitaire</span>
      </button>
    </div>

    <div class="card card--flat carriers__panel">
      <table v-if="carriers.data?.items.length" class="table">
        <thead>
          <tr>
            <th>Transitaire</th>
            <th>Téléphone</th>
            <th>Email</th>
            <th>Facturé (FCFA)</th>
            <th>Payé (FCFA)</th>
            <th>Dû (FCFA)</th>
            <th>Statut</th>
            <th v-if="isAdmin"></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="carrier in carriers.data.items" :key="carrier.id" @click="openDetail(carrier)" style="cursor: pointer;">
            <td>
              {{ carrier.name }}
              <div class="muted carriers__notes" v-if="carrier.notes">{{ carrier.notes }}</div>
            </td>
            <td>{{ carrier.phone ?? '—' }}</td>
            <td>{{ carrier.email ?? '—' }}</td>
            <td>{{ formatCurrency(carrier.total_billed_xof) }}</td>
            <td>{{ formatCurrency(carrier.total_paid_xof) }}</td>
            <td :class="{ 'text-danger': carrier.due_xof > 0 }">{{ formatCurrency(carrier.due_xof) }}</td>
            <td>
              <span class="badge" :class="statusClass(carrier.active)">{{ statusLabel(carrier.active) }}</span>
            </td>
            <td v-if="isAdmin" class="carriers__actions">
              <button class="btn btn--ghost btn--sm" @click.stop="openEdit(carrier)">
                <Pencil :size="14" />
              </button>
              <button class="btn btn--ghost btn--sm" @click.stop="remove(carrier)">
                <span>Suppr.</span>
              </button>
            </td>
          </tr>
        </tbody>
      </table>
      <p v-else-if="carriers.error" class="empty">{{ carriers.error }}</p>
      <p v-else class="empty muted">Aucun transitaire pour le moment.</p>
    </div>

    <!-- Dialog création / édition -->
    <dialog :open="editing" class="carriers__dialog" @close="close">
      <h2 class="carriers__dialog-title">{{ editingId ? 'Modifier le transitaire' : 'Nouveau transitaire' }}</h2>

      <p v-if="formError" class="carriers__dialog-error">{{ formError }}</p>

      <div class="carriers__form">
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

      <footer class="carriers__dialog-footer">
        <button class="btn btn--ghost" @click="close">Annuler</button>
        <button class="btn btn--primary" @click="save">{{ editingId ? 'Enregistrer' : 'Créer le transitaire' }}</button>
      </footer>
    </dialog>

    <!-- Dialog détail -->
    <dialog v-if="detailCarrier" :open="true" class="carriers__dialog carriers__dialog--detail" @close="close">
      <h2 class="carriers__dialog-title">Détail : {{ detailCarrier.name }}</h2>

      <div class="carriers__detail-grid">
        <div class="detail-section">
          <h3>Informations</h3>
          <div class="detail-row"><span class="detail-label">Téléphone</span> <span>{{ detailCarrier.phone ?? '—' }}</span></div>
          <div class="detail-row"><span class="detail-label">Email</span> <span>{{ detailCarrier.email ?? '—' }}</span></div>
          <div class="detail-row"><span class="detail-label">Adresse</span> <span>{{ detailCarrier.address ?? '—' }}</span></div>
          <div class="detail-row"><span class="detail-label">Notes</span> <span>{{ detailCarrier.notes ?? '—' }}</span></div>
          <div class="detail-row"><span class="detail-label">Statut</span> <span><span class="badge" :class="statusClass(detailCarrier.active)">{{ statusLabel(detailCarrier.active) }}</span></span></div>
          <div class="detail-row"><span class="detail-label">Créé le</span> <span>{{ new Date(detailCarrier.created_at).toLocaleDateString('fr-FR') }}</span></div>
        </div>

        <div class="detail-section">
          <h3>Soldes (FCFA)</h3>
          <div class="detail-row"><span class="detail-label">Facturé cumulé</span> <span>{{ formatCurrency(detailCarrier.total_billed_xof) }}</span></div>
          <div class="detail-row"><span class="detail-label">Payé</span> <span>{{ formatCurrency(detailCarrier.total_paid_xof) }}</span></div>
          <div class="detail-row"><span class="detail-label" :class="{ 'text-danger': detailCarrier.due_xof > 0 }">Dû</span> <span :class="{ 'text-danger': detailCarrier.due_xof > 0 }">{{ formatCurrency(detailCarrier.due_xof) }}</span></div>
          <div class="detail-row"><span class="detail-label">Nombre d'achats</span> <span>{{ detailCarrier.purchase_count }}</span></div>
        </div>
      </div>

      <footer class="carriers__dialog-footer">
        <button class="btn btn--ghost" @click="close">Fermer</button>
        <button v-if="isAdmin" class="btn btn--primary" @click="openEdit(detailCarrier)">Modifier</button>
      </footer>
    </dialog>
  </div>
</template>

<style scoped>
.carriers {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.carriers__bar {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
}

.carriers__search {
  position: relative;
  flex: 1;
  max-width: 320px;
}

.carriers__search-icon {
  position: absolute;
  left: 12px;
  top: 50%;
  transform: translateY(-50%);
  color: var(--color-text-muted);
}

.carriers__search .input {
  padding-left: 34px;
}

.carriers__panel {
  overflow-x: auto;
  padding: 0;
}

.carriers__panel .table th:first-child,
.carriers__panel .table td:first-child {
  padding-left: 16px;
}

.carriers__panel .table th:last-child,
.carriers__panel .table td:last-child {
  padding-right: 16px;
}

.carriers__notes {
  font-size: 12px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 300px;
}

.carriers__actions {
  display: flex;
  gap: 6px;
  justify-content: flex-end;
}

.btn--sm {
  padding: 6px 10px;
  font-size: 13px;
}

.carriers__dialog,
.carriers__dialog--detail {
  margin: auto;
  padding: 0;
  border: none;
  border-radius: var(--radius-card);
  width: min(560px, 92vw);
  max-height: 90vh;
  overflow: auto;
  box-shadow: var(--shadow-card);
}

.carriers__dialog::backdrop,
.carriers__dialog--detail::backdrop {
  background: rgba(17, 24, 39, 0.5);
}

.carriers__dialog-title {
  margin: 0;
  padding: 20px 24px;
  font-size: 18px;
  border-bottom: 1px solid var(--color-border);
}

.carriers__dialog-error {
  margin: 16px 24px 0;
  padding: 10px 12px;
  border-radius: var(--radius-input);
  background: var(--color-danger-soft);
  color: var(--color-danger);
  font-size: 13px;
}

.carriers__form {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
  padding: 20px 24px;
}

.carriers__form .label {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-bottom: 0;
}

.carriers__form .checkbox-label {
  flex-direction: row;
  align-items: center;
  gap: 8px;
  grid-column: span 2;
}

.carriers__dialog-footer {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  padding: 16px 24px;
  border-top: 1px solid var(--color-border);
  background: var(--color-bg);
}

.carriers__detail-grid {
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
  .carriers__form {
    grid-template-columns: 1fr;
  }

  .carriers__form .checkbox-label {
    grid-column: span 1;
  }

  .carriers__detail-grid {
    grid-template-columns: 1fr;
  }
}
</style>