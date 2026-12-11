<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import {
  Plus, Search, CheckCircle, XCircle,
  Minus, Eye,
} from 'lucide-vue-next'
import { http, apiErrorOf } from '../api/http'
import { useApi } from '../composables/useApi'
import { useAuthStore } from '../stores/auth'
import type {
  Paginated, Reception, ReceptionCreate, ReceptionLineCreate,
  PurchasePublic, ProductPublic, CarrierPublic
} from '../types/api'
import { formatCurrency } from '../utils/format'

const auth = useAuthStore()
const isAdmin = computed(() => auth.user?.role === 'admin')

// --- Liste des réceptions ---
const receptions = useApi<Paginated<Reception>>(() =>
  http.get<Paginated<Reception>>('/receptions', { params: { page_size: 50 } }).then((r) => r.data),
)

const query = ref('')
const statusFilter = ref<string>('')
const purchaseFilter = ref<string>('')

async function refresh() {
  void receptions.run()
}

onMounted(() => {
  void refresh()
})

// --- Dépendances (achats en attente, produits, transitaires) ---
const pendingPurchases = ref<PurchasePublic[]>([])
const products = ref<ProductPublic[]>([])
const carriers = ref<CarrierPublic[]>([])

async function loadDependencies() {
  try {
    const [p, pr, c] = await Promise.all([
      http.get<PurchasePublic[]>('/purchases', { params: { status: 'ordered,partially_received', page_size: 100 } }),
      http.get<ProductPublic[]>('/products', { params: { active_only: true } }),
      http.get<CarrierPublic[]>('/carriers', { params: { active_only: true } }),
    ])
    pendingPurchases.value = p.data
    products.value = pr.data
    carriers.value = c.data
  } catch (error) {
    console.error('Erreur chargement dépendances:', error)
  }
}

onMounted(() => {
  void loadDependencies()
})

// --- Formulaire création / édition réception ---
interface FormState {
  purchase_id: string
  reception_date: string
  // carrier_id, tracking_ref sont portés par l'achat ou inutilisés dans le modèle Reception
  notes: string
  lines: ReceptionLineCreate[]
}

const emptyForm = (): FormState => ({
  purchase_id: '',
  reception_date: new Date().toISOString().split('T')[0],
  notes: '',
  lines: [{ line_index: 0, received_quantity: 1, missing_quantity: 0, damaged_quantity: 0, notes: '' }],
})

const editing = ref(false)
const editingId = ref<string | null>(null)
const form = ref(emptyForm())
const formError = ref<string | null>(null)
const detailReception = ref<Reception | null>(null)
const loadingDetail = ref(false)
const saving = ref(false)

function addLine() {
  const nextIndex = form.value.lines.length
  form.value.lines.push({ line_index: nextIndex, received_quantity: 1, missing_quantity: 0, damaged_quantity: 0, notes: '' })
}

function removeLine(index: number) {
  if (form.value.lines.length <= 1) return
  form.value.lines.splice(index, 1)
  // Re-index lines
  form.value.lines.forEach((line, i) => { line.line_index = i })
}

function openCreate() {
  form.value = emptyForm()
  form.value.reception_date = new Date().toISOString().split('T')[0]
  editingId.value = null
  formError.value = null
  editing.value = true
  // Charger les lignes de l'achat sélectionné
  if (form.value.purchase_id) {
    loadPurchaseLines(form.value.purchase_id)
  }
}

async function loadPurchaseLines(purchaseId: string) {
  try {
    const { data } = await http.get<any>(`/receptions/from-purchase/${purchaseId}`)
    // Remplir le formulaire avec les lignes de l'achat
    form.value.lines = data.lines.map((_l: any, i: number) => ({
      line_index: i,
      received_quantity: 0,
      missing_quantity: 0,
      damaged_quantity: 0,
      notes: '',
    }))
  } catch (error) {
    console.error('Erreur chargement lignes achat:', error)
  }
}

watch(() => form.value.purchase_id, (newVal) => {
  if (newVal && !editingId.value) {
    loadPurchaseLines(newVal)
  }
})

async function openDetail(reception: Reception) {
  loadingDetail.value = true
  try {
    const { data } = await http.get<Reception>(`/receptions/${reception.id}`)
    detailReception.value = data
  } catch (error) {
    formError.value = apiErrorOf(error).detail
  } finally {
    loadingDetail.value = false
  }
}

function close() {
  editing.value = false
  detailReception.value = null
}

async function save() {
  formError.value = null
  saving.value = true
  const f = form.value

  // Validation
  if (!f.purchase_id) { formError.value = 'Achat requis'; saving.value = false; return }
  if (f.lines.length === 0) { formError.value = 'Au moins une ligne requise'; saving.value = false; return }
  if (f.lines.some(l => l.received_quantity < 0 && l.missing_quantity < 0 && l.damaged_quantity < 0)) {
    formError.value = 'Quantités >= 0 requises';
    saving.value = false;
    return
  }

  const payload: ReceptionCreate = {
    received_at: f.reception_date,
    notes: f.notes || undefined,
    validate_now: false,
    lines: f.lines.map(l => ({
      line_index: l.line_index,
      received_quantity: l.received_quantity,
      missing_quantity: l.missing_quantity,
      damaged_quantity: l.damaged_quantity,
      notes: l.notes || undefined,
    })),
  }

  try {
    if (editingId.value) {
      // Note: API may not support patching receptions, but we'll try
      await http.patch(`/receptions/${editingId.value}`, {
        notes: f.notes || undefined,
      })
    } else {
      await http.post('/receptions', payload)
    }
    close()
    void refresh()
  } catch (error) {
    formError.value = apiErrorOf(error).detail
  } finally {
    saving.value = false
  }
}

async function validateReception(reception: Reception) {
  if (!confirm(`Valider la réception « ${reception.id} » ? Cette action mettra à jour le stock.`)) return
  try {
    await http.post(`/receptions/${reception.id}/validate`)
    void refresh()
  } catch (error) {
    formError.value = apiErrorOf(error).detail
  }
}

async function cancelReception(reception: Reception) {
  if (!confirm(`Annuler la réception « ${reception.id} » ? Cette action est irréversible.`)) return
  try {
    await http.post(`/receptions/${reception.id}/cancel`)
    void refresh()
  } catch (error) {
    formError.value = apiErrorOf(error).detail
  }
}

const statusLabels: Record<string, string> = {
  pending: 'En attente',
  validated: 'Validée',
  cancelled: 'Annulée',
}

const statusClasses: Record<string, string> = {
  pending: 'badge--draft',
  validated: 'badge--validated',
  cancelled: 'badge--cancelled',
}
</script>

<template>
  <div class="receptions">
    <div class="receptions__bar">
      <div class="receptions__search">
        <Search :size="16" class="receptions__search-icon" />
        <input v-model="query" class="input" placeholder="Rechercher une réception (référence, achat)…" @keyup.enter="refresh" />
      </div>
      <select v-model="statusFilter" class="select" style="width: auto;">
        <option value="">Tous les statuts</option>
        <option value="pending">En attente</option>
        <option value="validated">Validée</option>
        <option value="cancelled">Annulée</option>
      </select>
      <select v-model="purchaseFilter" class="select" style="width: auto; min-width: 200px;" v-if="pendingPurchases.length">
        <option value="">Tous les achats</option>
        <option v-for="p in pendingPurchases" :key="p.id" :value="p.id">{{ p.reference }} — {{ p.supplier_id }} ({{ formatCurrency(p.total_xof) }} FCFA)</option>
      </select>
      <button v-if="isAdmin" class="btn btn--primary" @click="openCreate">
        <Plus :size="16" />
        <span>Nouvelle réception</span>
      </button>
    </div>

    <div class="card card--flat receptions__panel">
      <table v-if="receptions.data?.items.length" class="table">
        <thead>
          <tr>
            <th>ID</th>
            <th>Achat lié</th>
            <th>Date réception</th>
            <th>Statut</th>
            <th v-if="isAdmin"></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="reception in receptions.data.items" :key="reception.id" @click="openDetail(reception)" style="cursor: pointer;">
            <td>{{ reception.id }}</td>
            <td>{{ reception.purchase_id }}</td>
            <td>{{ new Date(reception.received_at).toLocaleDateString('fr-FR') }}</td>
            <td>
              <span class="badge" :class="statusClasses[reception.status]">{{ statusLabels[reception.status] }}</span>
            </td>
            <td v-if="isAdmin" class="receptions__actions">
              <button class="btn btn--ghost btn--sm" @click.stop="openDetail(reception)">
                <Eye :size="14" />
              </button>
              <button v-if="reception.status === 'pending'" class="btn btn--ghost btn--sm" @click.stop="validateReception(reception)" title="Valider la réception">
                <CheckCircle :size="14" />
              </button>
              <button v-if="reception.status === 'pending'" class="btn btn--ghost btn--sm" @click.stop="cancelReception(reception)" title="Annuler la réception">
                <XCircle :size="14" />
              </button>
            </td>
          </tr>
        </tbody>
      </table>
      <p v-else-if="receptions.error" class="empty">{{ receptions.error }}</p>
      <p v-else class="empty muted">Aucune réception pour le moment.</p>
    </div>

    <!-- Dialog création / édition -->
    <dialog :open="editing" class="receptions__dialog" @close="close">
      <h2 class="receptions__dialog-title">{{ editingId ? 'Modifier la réception' : 'Nouvelle réception' }}</h2>

      <p v-if="formError" class="receptions__dialog-error">{{ formError }}</p>

      <div class="receptions__form">
        <div class="form-row">
          <label class="label">Achat * (en cours de réception)
            <select v-model="form.purchase_id" class="select" required :disabled="editingId !== null">
              <option value="">— Sélectionner un achat —</option>
              <option v-for="p in pendingPurchases" :key="p.id" :value="p.id">{{ p.reference }} — {{ p.supplier_id }} ({{ formatCurrency(p.total_xof) }} FCFA)</option>
            </select>
          </label>
          <label class="label">Date réception *
            <input v-model="form.reception_date" class="input" type="date" required />
          </label>
        </div>

        <label class="label full-width">Notes
          <textarea v-model="form.notes" class="input" maxlength="2000" rows="2"></textarea>
        </label>

        <h3 class="form-section-title">Lignes de réception</h3>
        <div class="receptions__lines">
          <table class="table table--compact">
            <thead>
              <tr>
                <th>Produit</th>
                <th>Qté reçue</th>
                <th>Qté manquante</th>
                <th>Qté endommagée</th>
                <th>Notes</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(line, index) in form.lines" :key="index">
                <td>
                  <!-- Display product name if we have it, else show line index -->
                  <select v-model="line.line_index" class="select" disabled>
                    <option v-for="p in products" :key="p.id" :value="products.findIndex(x => x.id === p.id)" :disabled="true">{{ p.name }} ({{ p.sku }})</option>
                  </select>
                </td>
                <td><input v-model.number="line.received_quantity" type="number" min="0" step="1" class="input input--sm" /></td>
                <td><input v-model.number="line.missing_quantity" type="number" min="0" step="1" class="input input--sm" /></td>
                <td><input v-model.number="line.damaged_quantity" type="number" min="0" step="1" class="input input--sm" /></td>
                <td><input v-model="line.notes" class="input input--sm" maxlength="500" placeholder="Notes..." /></td>
                <td>
                  <button v-if="form.lines.length > 1" class="btn btn--ghost btn--sm" @click="removeLine(index)" type="button">
                    <Minus :size="14" />
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
          <button class="btn btn--ghost btn--sm" @click="addLine" type="button">
            <Plus :size="14" /> Ajouter une ligne
          </button>
        </div>
      </div>

      <footer class="receptions__dialog-footer">
        <button class="btn btn--ghost" @click="close">Annuler</button>
        <button class="btn btn--primary" @click="save" :disabled="saving">{{ saving ? 'Enregistrement...' : (editingId ? 'Enregistrer' : 'Créer la réception') }}</button>
      </footer>
    </dialog>

    <!-- Dialog détail -->
    <dialog v-if="detailReception" :open="true" class="receptions__dialog receptions__dialog--detail" @close="close">
      <div v-if="loadingDetail" class="loading">Chargement...</div>
      <template v-else>
        <header class="receptions__detail-header">
          <h2 class="receptions__dialog-title">Réception {{ detailReception.id }}</h2>
          <div class="detail-badges">
            <span class="badge" :class="statusClasses[detailReception.status]">{{ statusLabels[detailReception.status] }}</span>
          </div>
        </header>

        <div class="receptions__detail-grid">
          <div class="detail-section">
            <h3>Informations générales</h3>
            <div class="detail-row"><span class="detail-label">Achat lié</span> <span>{{ detailReception.purchase_id }}</span></div>
            <div class="detail-row"><span class="detail-label">Date réception</span> <span>{{ new Date(detailReception.received_at).toLocaleDateString('fr-FR') }}</span></div>
            <div class="detail-row"><span class="detail-label">Notes</span> <span>{{ detailReception.notes ?? '—' }}</span></div>
          </div>

          <div class="detail-section">
            <h3>Statistiques</h3>
            <div class="detail-row"><span class="detail-label">Lignes reçues</span> <span>{{ detailReception.lines.length }}</span></div>
            <div class="detail-row"><span class="detail-label">Total quantité reçue</span> <span>{{ detailReception.lines.reduce((sum, l) => sum + l.received_quantity, 0) }}</span></div>
          </div>
        </div>

        <div class="detail-section full-width">
          <h3>Lignes reçues</h3>
          <div class="detail-table-wrapper">
            <table class="table">
              <thead>
                <tr>
                  <th>Produit</th>
                  <th>Qté reçue</th>
                  <th>Qté manquante</th>
                  <th>Qté endommagée</th>
                  <th>Coût unitaire (FCFA)</th>
                  <th>Statut</th>
                  <th>Notes</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(line, i) in detailReception.lines" :key="i">
                  <td>{{ line.product_id }}</td>
                  <td>{{ line.received_quantity }}</td>
                  <td>{{ line.missing_quantity }}</td>
                  <td>{{ line.damaged_quantity }}</td>
                  <td>{{ formatCurrency(line.unit_cost_xof) }}</td>
                  <td><span class="badge" :class="{ 'badge--partial': line.status === 'partial', 'badge--received': line.status === 'full', 'badge--draft': line.status === 'open', 'badge--cancelled': line.status === 'short' }">{{ line.status }}</span></td>
                  <td>{{ line.notes ?? '—' }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <footer class="receptions__dialog-footer">
          <button class="btn btn--ghost" @click="close">Fermer</button>
          <button v-if="isAdmin && detailReception.status === 'pending'" class="btn btn--primary" @click="validateReception(detailReception)">
            <CheckCircle :size="14" /> Valider la réception
          </button>
        </footer>
      </template>
    </dialog>
  </div>
</template>

<style scoped>
.receptions {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.receptions__bar {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
}

.receptions__search {
  position: relative;
  flex: 1;
  max-width: 320px;
}

.receptions__search-icon {
  position: absolute;
  left: 12px;
  top: 50%;
  transform: translateY(-50%);
  color: var(--color-text-muted);
}

.receptions__search .input {
  padding-left: 34px;
}

.receptions__panel {
  overflow-x: auto;
  padding: 0;
}

.receptions__panel .table th:first-child,
.receptions__panel .table td:first-child {
  padding-left: 16px;
}

.receptions__panel .table th:last-child,
.receptions__panel .table td:last-child {
  padding-right: 16px;
}

.receptions__actions {
  display: flex;
  gap: 6px;
  justify-content: flex-end;
}

.btn--sm {
  padding: 6px 10px;
  font-size: 13px;
}

.badge--draft { background: var(--color-gray-200); color: var(--color-gray-700); }
.badge--validated { background: var(--color-success-soft); color: var(--color-success); }
.badge--cancelled { background: var(--color-danger-soft); color: var(--color-danger); }
.badge--partial { background: var(--color-warning-soft); color: var(--color-warning); }
.badge--received { background: var(--color-success-soft); color: var(--color-success); }

.receptions__dialog,
.receptions__dialog--detail {
  margin: auto;
  padding: 0;
  border: none;
  border-radius: var(--radius-card);
  width: min(900px, 95vw);
  max-height: 90vh;
  overflow: auto;
  box-shadow: var(--shadow-card);
}

.receptions__dialog::backdrop,
.receptions__dialog--detail::backdrop {
  background: rgba(17, 24, 39, 0.5);
}

.receptions__detail-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 20px 24px;
  border-bottom: 1px solid var(--color-border);
}

.detail-badges {
  display: flex;
  gap: 8px;
}

.receptions__dialog-title {
  margin: 0;
  font-size: 18px;
}

.receptions__dialog-error {
  margin: 16px 24px 0;
  padding: 10px 12px;
  border-radius: var(--radius-input);
  background: var(--color-danger-soft);
  color: var(--color-danger);
  font-size: 13px;
}

.receptions__form {
  padding: 20px 24px;
}

.form-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}

.form-section-title {
  margin: 24px 0 12px;
  font-size: 14px;
  font-weight: 600;
  color: var(--color-text);
  border-bottom: 1px solid var(--color-border);
  padding-bottom: 8px;
}

.full-width {
  grid-column: span 2;
}

.receptions__lines {
  margin-top: 8px;
}

.table--compact th,
.table--compact td {
  padding: 8px 12px;
  font-size: 13px;
}

.input--sm {
  padding: 6px 10px;
  font-size: 13px;
}

.receptions__dialog-footer {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  padding: 16px 24px;
  border-top: 1px solid var(--color-border);
  background: var(--color-bg);
}

.receptions__detail-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 24px;
  padding: 20px 24px;
}

.detail-section {
  padding: 0;
}

.detail-section.full-width {
  grid-column: span 2;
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

.detail-table-wrapper {
  overflow-x: auto;
  margin-top: 8px;
}

.loading {
  padding: 40px;
  text-align: center;
  color: var(--color-text-muted);
}

@media (max-width: 768px) {
  .form-row {
    grid-template-columns: 1fr;
  }

  .full-width {
    grid-column: span 1;
  }

  .receptions__detail-grid {
    grid-template-columns: 1fr;
  }

  .detail-section.full-width {
    grid-column: span 1;
  }
}
</style>