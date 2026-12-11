<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import {
  Plus, Search, CheckCircle, XCircle,
  Minus, Eye
} from 'lucide-vue-next'

import { http, apiErrorOf } from '../api/http'
import { useApi } from '../composables/useApi'
import { useAuthStore } from '../stores/auth'
import type {
  Paginated, PurchasePublic, PurchaseWithStats, PurchaseCreate, PurchaseUpdate,
  PurchaseLineCreate,
  SupplierPublic, CarrierPublic, ProductPublic, CategoryWithCount
} from '../types/api'
import { formatCurrency } from '../utils/format'

const saving = ref(false)

const auth = useAuthStore()
const isAdmin = computed(() => auth.user?.role === 'admin')

// --- Liste des achats ---
const purchases = useApi<Paginated<PurchasePublic>>(() =>
  http.get<Paginated<PurchasePublic>>('/purchases', { params: { page_size: 50 } }).then((r) => r.data),
)

const query = ref('')
const statusFilter = ref<string>('')

async function refresh() {
  void purchases.run()
}

onMounted(() => {
  void refresh()
})

// --- Dépendances (fournisseurs, transitaires, produits, catégories) ---
const suppliers = ref<SupplierPublic[]>([])
const carriers = ref<CarrierPublic[]>([])
const products = ref<ProductPublic[]>([])
const categories = ref<CategoryWithCount[]>([])

const supplierMap = computed(() => new Map(suppliers.value.map((s) => [s.id, s])))
const carrierMap = computed(() => new Map(carriers.value.map((c) => [c.id, c])))
const productMap = computed(() => new Map(products.value.map((p) => [p.id, p])))
const categoryMap = computed(() => new Map(categories.value.map((c) => [c.id, c])))

const supplierName = (id: string) => supplierMap.value.get(id)?.name ?? id
const carrierName = (id?: string | null) => (id ? (carrierMap.value.get(id)?.name ?? id) : '—')
const productOf = (id: string) => productMap.value.get(id)
const categoryName = (id?: string | null) => (id ? (categoryMap.value.get(id)?.name ?? 'Sans catégorie') : 'Sans catégorie')

async function loadDependencies() {
  try {
    const [s, c, p, cat] = await Promise.all([
      http.get<Paginated<SupplierPublic>>('/suppliers', { params: { active_only: true, page_size: 100 } }),
      http.get<Paginated<CarrierPublic>>('/carriers', { params: { active_only: true, page_size: 100 } }),
      http.get<Paginated<ProductPublic>>('/products', { params: { active_only: true, page_size: 100 } }),
      http.get<CategoryWithCount[]>('/categories'),
    ])
    suppliers.value = s.data.items
    carriers.value = c.data.items
    products.value = p.data.items
    categories.value = cat.data
  } catch (error) {
    console.error('Erreur chargement dépendances:', error)
  }
}

onMounted(() => {
  void loadDependencies()
})

// --- Formulaire création / édition achat ---
interface FormState {
  type: 'local' | 'international'
  supplier_id: string
  carrier_id: string
  order_date: string
  expected_date: string
  currency: string
  rate_to_xof: number
  invoice_ref: string
  notes: string
  lines: PurchaseLineCreate[]
}

const emptyForm = (): FormState => ({
  type: 'local',
  supplier_id: '',
  carrier_id: '',
  order_date: new Date().toISOString().split('T')[0],
  expected_date: '',
  currency: 'XOF',
  rate_to_xof: 1,
  invoice_ref: '',
  notes: '',
  lines: [{ product_id: '', quantity: 1, unit_price: 0, discount: 0 }],
})

const editing = ref(false)
const editingId = ref<string | null>(null)
const form = ref(emptyForm())
const formError = ref<string | null>(null)
const detailPurchase = ref<PurchaseWithStats | null>(null)
const loadingDetail = ref(false)

function addLine() {
  form.value.lines.push({ product_id: '', quantity: 1, unit_price: 0, discount: 0 })
}

function removeLine(index: number) {
  if (form.value.lines.length <= 1) return
  form.value.lines.splice(index, 1)
}

function lineTotal(line: PurchaseLineCreate): number {
  return Math.max(0, line.quantity * line.unit_price - line.discount)
}

function formTotal(): number {
  return form.value.lines.reduce((sum, l) => sum + lineTotal(l), 0)
}

function onProductChange(line: PurchaseLineCreate) {
  const prod = productOf(line.product_id)
  if (!prod) return
  const rate = form.value.currency === 'XOF' ? 1 : (form.value.rate_to_xof > 0 ? form.value.rate_to_xof : 1)
  if (prod.purchase_price > 0) {
    line.unit_price = Math.round((prod.purchase_price / rate) * 100) / 100
  }
}

function onCurrencyChange() {
  if (form.value.currency === 'XOF') {
    form.value.rate_to_xof = 1
  }
}

function formTotalXof(): number {
  const rate = form.value.currency === 'XOF' ? 1 : (form.value.rate_to_xof > 0 ? form.value.rate_to_xof : 1)
  return formTotal() * rate
}

function openCreate() {
  void loadDependencies()
  form.value = emptyForm()
  form.value.order_date = new Date().toISOString().split('T')[0]
  editingId.value = null
  formError.value = null
  editing.value = true
}

async function openDetail(purchase: PurchasePublic) {
  loadingDetail.value = true
  try {
    const { data } = await http.get<PurchaseWithStats>(`/purchases/${purchase.id}`)
    detailPurchase.value = data
  } catch (error) {
    formError.value = apiErrorOf(error).detail
  } finally {
    loadingDetail.value = false
  }
}

function close() {
  editing.value = false
  detailPurchase.value = null
}

async function openEdit(purchase: PurchasePublic) {
  void loadDependencies()
  try {
    const { data } = await http.get<PurchaseWithStats>(`/purchases/${purchase.id}`)
    form.value = {
      type: data.type,
      supplier_id: data.supplier_id,
      carrier_id: data.carrier_id ?? '',
      order_date: data.order_date,
      expected_date: data.expected_date ?? '',
      currency: data.currency,
      rate_to_xof: data.rate_to_xof ?? 1,
      invoice_ref: data.invoice_ref ?? '',
      notes: data.notes ?? '',
      lines: data.lines.map(l => ({
        product_id: l.product_id,
        quantity: l.quantity,
        unit_price: l.unit_price,
        discount: l.discount,
      })),
    }
    editingId.value = purchase.id
    formError.value = null
    editing.value = true
  } catch (error) {
    formError.value = apiErrorOf(error).detail
  }
}

async function save() {
  formError.value = null
  saving.value = true
  const f = form.value

  // Validation
  if (!f.supplier_id) { formError.value = 'Fournisseur requis'; saving.value = false; return }
  if (f.lines.length === 0) { formError.value = 'Au moins une ligne requise'; saving.value = false; return }
  if (f.lines.some(l => !l.product_id)) { formError.value = 'Tous les produits doivent être sélectionnés'; saving.value = false; return }
  if (f.lines.some(l => l.quantity < 1)) { formError.value = 'Quantité >= 1 requise'; saving.value = false; return }
  if (f.lines.some(l => l.unit_price < 0)) { formError.value = 'Prix >= 0 requis'; saving.value = false; return }

  const payload: PurchaseCreate = {
    type: f.type,
    supplier_id: f.supplier_id,
    carrier_id: f.carrier_id || undefined,
    order_date: f.order_date,
    expected_date: f.expected_date || undefined,
    currency: f.currency,
    rate_to_xof: f.currency !== 'XOF' && f.rate_to_xof > 0 ? f.rate_to_xof : undefined,
    invoice_ref: f.invoice_ref || undefined,
    notes: f.notes || undefined,
    lines: f.lines.map(l => ({
      product_id: l.product_id,
      quantity: l.quantity,
      unit_price: Math.round(l.unit_price * 100) / 100,
      discount: Math.round((l.discount || 0) * 100) / 100,
    })),
  }

  try {
    if (editingId.value) {
      const update: PurchaseUpdate = {
        type: f.type,
        order_date: f.order_date,
        expected_date: f.expected_date || undefined,
        currency: f.currency,
        rate_to_xof: f.rate_to_xof > 0 ? f.rate_to_xof : undefined,
        invoice_ref: f.invoice_ref || undefined,
        notes: f.notes || undefined,
      }
      await http.patch(`/purchases/${editingId.value}`, update)
    } else {
      await http.post('/purchases', payload)
    }
    close()
    void refresh()
  } catch (error) {
    formError.value = apiErrorOf(error).detail
  } finally {
    saving.value = false
  }
}


async function cancelPurchase(purchase: PurchasePublic) {
  if (!confirm(`Annuler l'achat « ${purchase.reference} » ? Cette action est irréversible.`)) return
  try {
    await http.post(`/purchases/${purchase.id}/cancel`)
    void refresh()
  } catch (error) {
    formError.value = apiErrorOf(error).detail
  }
}

async function orderPurchase(purchase: PurchasePublic) {
  if (!confirm(`Valider (passer en commandé) l'achat « ${purchase.reference} » ?`)) return
  try {
    await http.post(`/purchases/${purchase.id}/order`)
    void refresh()
  } catch (error) {
    formError.value = apiErrorOf(error).detail
  }
}

const statusLabels: Record<string, string> = {
  draft: 'Brouillon',
  ordered: 'Commandé',
  partially_received: 'Partiellement reçu',
  received: 'Reçu',
  cancelled: 'Annulé',
}

const statusClasses: Record<string, string> = {
  draft: 'badge--draft',
  ordered: 'badge--ordered',
  partially_received: 'badge--partial',
  received: 'badge--received',
  cancelled: 'badge--cancelled',
}

const typeLabels: Record<string, string> = {
  local: 'Local',
  international: 'International',
}
</script>

<template>
  <div class="purchases">
    <div class="purchases__bar">
      <div class="purchases__search">
        <Search :size="16" class="purchases__search-icon" />
        <input v-model="query" class="input" placeholder="Rechercher un achat (référence, fournisseur)…" @keyup.enter="refresh" />
      </div>
      <select v-model="statusFilter" class="select" style="width: auto;">
        <option value="">Tous les statuts</option>
        <option value="draft">Brouillon</option>
        <option value="ordered">Commandé</option>
        <option value="partially_received">Partiellement reçu</option>
        <option value="received">Reçu</option>
        <option value="cancelled">Annulé</option>
      </select>
      <button v-if="isAdmin" class="btn btn--primary" @click="openCreate">
        <Plus :size="16" />
        <span>Nouvel achat</span>
      </button>
    </div>

    <div class="card card--flat purchases__panel">
      <table v-if="purchases.data?.items.length" class="table">
        <thead>
          <tr>
            <th>Référence</th>
            <th>Type</th>
            <th>Fournisseur</th>
            <th>Transitaire</th>
            <th>Date commande</th>
            <th>Total (FCFA)</th>
            <th>Payé (FCFA)</th>
            <th>Dû (FCFA)</th>
            <th>Statut</th>
            <th v-if="isAdmin"></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="purchase in purchases.data.items" :key="purchase.id" @click="openDetail(purchase)" style="cursor: pointer;">
            <td>
              {{ purchase.reference }}
              <div class="muted purchases__invoice" v-if="purchase.invoice_ref">Facture: {{ purchase.invoice_ref }}</div>
            </td>
            <td><span class="badge badge--type">{{ typeLabels[purchase.type] }}</span></td>
            <td>{{ supplierName(purchase.supplier_id) }}</td>
            <td>{{ carrierName(purchase.carrier_id) }}</td>
            <td>{{ new Date(purchase.order_date).toLocaleDateString('fr-FR') }}</td>
            <td>{{ formatCurrency(purchase.total_xof) }}</td>
            <td>{{ formatCurrency(purchase.paid_xof) }}</td>
            <td :class="{ 'text-danger': purchase.due_xof > 0 }">{{ formatCurrency(purchase.due_xof) }}</td>
            <td>
              <span class="badge" :class="statusClasses[purchase.status]">{{ statusLabels[purchase.status] }}</span>
            </td>
            <td v-if="isAdmin" class="purchases__actions">
              <button class="btn btn--ghost btn--sm" @click.stop="openDetail(purchase)">
                <Eye :size="14" />
              </button>
              <button v-if="purchase.status === 'draft'" class="btn btn--ghost btn--sm" @click.stop="orderPurchase(purchase)">
                <CheckCircle :size="14" />
              </button>
              <button v-if="purchase.status === 'draft' || purchase.status === 'ordered'" class="btn btn--ghost btn--sm" @click.stop="cancelPurchase(purchase)">
                <XCircle :size="14" />
              </button>
            </td>
          </tr>
        </tbody>
      </table>
      <p v-else-if="purchases.error" class="empty">{{ purchases.error }}</p>
      <p v-else class="empty muted">Aucun achat pour le moment.</p>
    </div>

    <!-- Dialog création / édition -->
    <dialog :open="editing" class="purchases__dialog" @close="close">
      <h2 class="purchases__dialog-title">{{ editingId ? 'Modifier l\'achat' : 'Nouvel achat' }}</h2>

      <p v-if="formError" class="purchases__dialog-error">{{ formError }}</p>

      <div class="purchases__form">
        <div class="form-row">
          <label class="label">Type d'achat *
            <select v-model="form.type" class="select" :disabled="!!editingId">
              <option value="local">Achat local</option>
              <option value="international">Importation (international)</option>
            </select>
          </label>
          <label class="label">Fournisseur *
            <select v-model="form.supplier_id" class="select" required>
              <option value="">— Choisir un fournisseur —</option>
              <option v-for="s in suppliers" :key="s.id" :value="s.id">{{ s.name }}</option>
            </select>
          </label>
        </div>

        <div class="form-row">
          <label class="label">Transitaire <span class="muted">(optionnel)</span>
            <select v-model="form.carrier_id" class="select">
              <option value="">— Aucun transitaire —</option>
              <option v-for="c in carriers" :key="c.id" :value="c.id">{{ c.name }}</option>
            </select>
          </label>
          <label class="label">N° Facture / Proforma <span class="muted">(optionnel)</span>
            <input v-model="form.invoice_ref" class="input" maxlength="80" placeholder="Ex: FAC-2026-001" />
          </label>
        </div>

        <div class="form-row">
          <label class="label">Date de commande *
            <input v-model="form.order_date" class="input" type="date" required />
          </label>
          <label class="label">Date de réception prévue <span class="muted">(optionnel)</span>
            <input v-model="form.expected_date" class="input" type="date" />
          </label>
        </div>

        <div class="form-row">
          <label class="label">Devise de facturation
            <select v-model="form.currency" class="select" @change="onCurrencyChange">
              <option value="XOF">XOF — Franc CFA</option>
              <option value="EUR">EUR — Euro</option>
              <option value="USD">USD — Dollar US</option>
              <option value="CNY">CNY — Yuan</option>
            </select>
          </label>
          <label v-if="form.currency !== 'XOF'" class="label">Taux vers FCFA (1 {{ form.currency }} = ? FCFA)
            <input v-model.number="form.rate_to_xof" class="input" type="number" min="0.0001" step="0.0001" />
          </label>
        </div>

        <label class="label full-width">Notes <span class="muted">(optionnel)</span>
          <textarea v-model="form.notes" class="input" maxlength="2000" rows="2" placeholder="Informations complémentaires sur la commande…"></textarea>
        </label>

        <h3 class="form-section-title">Produits commandés</h3>
        <div class="purchases__lines">
          <table class="table table--compact">
            <thead>
              <tr>
                <th>Produit *</th>
                <th>Qté *</th>
                <th>Prix unitaire ({{ form.currency }}) *</th>
                <th>Remise</th>
                <th>Total ligne</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(line, index) in form.lines" :key="index">
                <td>
                  <select v-model="line.product_id" class="select" required @change="onProductChange(line)">
                    <option value="">— Choisir un produit —</option>
                    <option v-for="p in products" :key="p.id" :value="p.id">{{ p.name }} ({{ p.sku }})</option>
                  </select>
                  <div v-if="productOf(line.product_id)" class="product-hint">
                    <span>Catégorie : <strong>{{ categoryName(productOf(line.product_id)?.category_id) }}</strong></span>
                    <span>•</span>
                    <span :class="{ 'text-danger': (productOf(line.product_id)?.quantity ?? 0) <= (productOf(line.product_id)?.minimum_quantity ?? 0) }">
                      Stock : <strong>{{ productOf(line.product_id)?.quantity }}</strong>
                      (min {{ productOf(line.product_id)?.minimum_quantity }})
                    </span>
                    <span>•</span>
                    <span>Prix achat réf. : <strong>{{ formatCurrency(productOf(line.product_id)?.purchase_price ?? 0) }}</strong></span>
                  </div>
                </td>
                <td><input v-model.number="line.quantity" type="number" min="1" step="1" class="input input--sm" /></td>
                <td><input v-model.number="line.unit_price" type="number" min="0" step="0.01" class="input input--sm" /></td>
                <td><input v-model.number="line.discount" type="number" min="0" step="0.01" class="input input--sm" /></td>
                <td class="line-total">{{ formatCurrency(lineTotal(line)) }}</td>
                <td>
                  <button v-if="form.lines.length > 1" class="btn btn--ghost btn--sm" @click="removeLine(index)" type="button">
                    <Minus :size="14" />
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
          <button class="btn btn--ghost btn--sm" @click="addLine" type="button">
            <Plus :size="14" /> Ajouter un produit
          </button>
        </div>

        <div class="purchases__total">
          <div>
            <strong>Total : {{ formatCurrency(formTotal()) }} {{ form.currency }}</strong>
            <span v-if="form.currency !== 'XOF'" class="muted" style="margin-left: 8px;">(≈ {{ formatCurrency(formTotalXof()) }} FCFA)</span>
          </div>
          <div class="muted" style="font-size: 12px; margin-top: 4px;">
            Le stock et le coût moyen des produits seront mis à jour automatiquement lors de la validation dans le module Réceptions.
          </div>
        </div>
      </div>

      <footer class="purchases__dialog-footer">
        <button class="btn btn--ghost" @click="close">Annuler</button>
        <button class="btn btn--primary" @click="save" :disabled="saving">{{ saving ? 'Enregistrement...' : (editingId ? 'Enregistrer' : 'Créer l\'achat') }}</button>
      </footer>
    </dialog>

    <!-- Dialog détail -->
    <dialog v-if="detailPurchase" :open="true" class="purchases__dialog purchases__dialog--detail" @close="close">
      <div v-if="loadingDetail" class="loading">Chargement...</div>
      <template v-else>
        <header class="purchases__detail-header">
          <h2 class="purchases__dialog-title">{{ detailPurchase.reference }}</h2>
          <div class="detail-badges">
            <span class="badge" :class="statusClasses[detailPurchase.status]">{{ statusLabels[detailPurchase.status] }}</span>
            <span class="badge badge--type">{{ typeLabels[detailPurchase.type] }}</span>
          </div>
        </header>

        <div class="purchases__detail-grid">
          <div class="detail-section">
            <h3>Informations générales</h3>
            <div class="detail-row"><span class="detail-label">Fournisseur</span> <span>{{ supplierName(detailPurchase.supplier_id) }}</span></div>
            <div class="detail-row"><span class="detail-label">Transitaire</span> <span>{{ carrierName(detailPurchase.carrier_id) }}</span></div>
            <div class="detail-row"><span class="detail-label">Date commande</span> <span>{{ new Date(detailPurchase.order_date).toLocaleDateString('fr-FR') }}</span></div>
            <div class="detail-row"><span class="detail-label">Date prévue</span> <span>{{ detailPurchase.expected_date ? new Date(detailPurchase.expected_date).toLocaleDateString('fr-FR') : '—' }}</span></div>
            <div class="detail-row"><span class="detail-label">Devise</span> <span>{{ detailPurchase.currency }} (taux: {{ detailPurchase.rate_to_xof ?? 1 }})</span></div>
            <div class="detail-row"><span class="detail-label">Facture</span> <span>{{ detailPurchase.invoice_ref ?? '—' }}</span></div>
            <div class="detail-row"><span class="detail-label">Notes</span> <span>{{ detailPurchase.notes ?? '—' }}</span></div>
          </div>

          <div class="detail-section">
            <h3>Montants (FCFA)</h3>
            <div class="detail-row"><span class="detail-label">Total lignes</span> <span>{{ formatCurrency(detailPurchase.total_xof) }}</span></div>
            <div class="detail-row"><span class="detail-label">Dépenses incorporables</span> <span>{{ formatCurrency(detailPurchase.expenses_total_xof) }}</span></div>
            <div class="detail-row"><span class="detail-label">Coût total acquisition</span> <span>{{ formatCurrency(detailPurchase.total_xof + detailPurchase.expenses_total_xof) }}</span></div>
            <div class="detail-row"><span class="detail-label">Payé fournisseur</span> <span>{{ formatCurrency(detailPurchase.paid_xof) }}</span></div>
            <div class="detail-row"><span class="detail-label" :class="{ 'text-danger': detailPurchase.due_xof > 0 }">Dû fournisseur</span> <span :class="{ 'text-danger': detailPurchase.due_xof > 0 }">{{ formatCurrency(detailPurchase.due_xof) }}</span></div>
          </div>
        </div>

        <div class="detail-section full-width">
          <h3>Lignes de commande</h3>
          <div class="detail-table-wrapper">
            <table class="table">
              <thead>
                <tr>
                  <th>Produit</th>
                  <th>Qté</th>
                  <th>Prix unitaire</th>
                  <th>Remise</th>
                  <th>Total (devise)</th>
                  <th>Total (FCFA)</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(line, i) in detailPurchase.lines" :key="i">
                  <td>{{ productOf(line.product_id)?.name ?? line.product_id }}</td>
                  <td>{{ line.quantity }}</td>
                  <td>{{ formatCurrency(line.unit_price) }} {{ detailPurchase.currency }}</td>
                  <td>{{ formatCurrency(line.discount) }}</td>
                  <td>{{ formatCurrency(line.total) }}</td>
                  <td>{{ formatCurrency(line.total_xof) }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <div class="detail-section full-width" v-if="detailPurchase.receptions_count > 0 || detailPurchase.expenses_count > 0 || detailPurchase.payments_count > 0">
          <h3>Opérations liées</h3>
          <div class="detail-row"><span class="detail-label">Réceptions</span> <span>{{ detailPurchase.receptions_count }}</span></div>
          <div class="detail-row"><span class="detail-label">Dépenses</span> <span>{{ detailPurchase.expenses_count }}</span></div>
          <div class="detail-row"><span class="detail-label">Paiements</span> <span>{{ detailPurchase.payments_count }}</span></div>
        </div>

        <footer class="purchases__dialog-footer">
          <button class="btn btn--ghost" @click="close">Fermer</button>
          <button v-if="isAdmin && detailPurchase.status === 'draft'" class="btn btn--primary" @click="openEdit(detailPurchase)">Modifier</button>
        </footer>
      </template>
    </dialog>
  </div>
</template>

<style scoped>
.purchases {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.purchases__bar {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
}

.purchases__search {
  position: relative;
  flex: 1;
  max-width: 320px;
}

.purchases__search-icon {
  position: absolute;
  left: 12px;
  top: 50%;
  transform: translateY(-50%);
  color: var(--color-text-muted);
}

.purchases__search .input {
  padding-left: 34px;
}

.purchases__panel {
  overflow-x: auto;
  padding: 0;
}

.purchases__panel .table th:first-child,
.purchases__panel .table td:first-child {
  padding-left: 16px;
}

.purchases__panel .table th:last-child,
.purchases__panel .table td:last-child {
  padding-right: 16px;
}

.purchases__invoice {
  font-size: 12px;
}

.purchases__actions {
  display: flex;
  gap: 6px;
  justify-content: flex-end;
}

.btn--sm {
  padding: 6px 10px;
  font-size: 13px;
}

.badge--draft { background: var(--color-gray-200); color: var(--color-gray-700); }
.badge--ordered { background: var(--color-info-soft); color: var(--color-info); }
.badge--partial { background: var(--color-warning-soft); color: var(--color-warning); }
.badge--received { background: var(--color-success-soft); color: var(--color-success); }
.badge--cancelled { background: var(--color-danger-soft); color: var(--color-danger); }
.badge--type { background: var(--color-accent-soft); color: var(--color-accent); }

.purchases__dialog,
.purchases__dialog--detail {
  margin: auto;
  padding: 0;
  border: none;
  border-radius: var(--radius-card);
  width: min(900px, 95vw);
  max-height: 90vh;
  overflow: auto;
  box-shadow: var(--shadow-card);
}

.purchases__dialog::backdrop,
.purchases__dialog--detail::backdrop {
  background: rgba(17, 24, 39, 0.5);
}

.purchases__detail-header {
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

.purchases__dialog-title {
  margin: 0;
  font-size: 18px;
}

.purchases__dialog-error {
  margin: 16px 24px 0;
  padding: 10px 12px;
  border-radius: var(--radius-input);
  background: var(--color-danger-soft);
  color: var(--color-danger);
  font-size: 13px;
}

.purchases__form {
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

.purchases__lines {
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

.line-total {
  font-weight: 600;
  color: var(--color-accent);
}

.purchases__total {
  margin-top: 16px;
  padding: 12px;
  background: var(--color-bg);
  border-radius: var(--radius-input);
  text-align: right;
  font-size: 14px;
}

.purchases__dialog-footer {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  padding: 16px 24px;
  border-top: 1px solid var(--color-border);
  background: var(--color-bg);
}

.purchases__detail-grid {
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

.text-danger {
  color: var(--color-danger);
}

.product-hint {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 4px;
  font-size: 11px;
  color: var(--color-text-muted);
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

  .purchases__detail-grid {
    grid-template-columns: 1fr;
  }

  .detail-section.full-width {
    grid-column: span 1;
  }
}
</style>