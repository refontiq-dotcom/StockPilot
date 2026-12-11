<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { Plus, Search, Printer, RotateCcw, Minus, Receipt } from 'lucide-vue-next'
import { http, apiErrorOf } from '../api/http'
import { useApi } from '../composables/useApi'
import { useAuthStore } from '../stores/auth'
import type { Customer, Paginated, ProductPublic, Sale, SaleCreate } from '../types/api'
import { formatCurrency, formatDateTime } from '../utils/format'

const auth = useAuthStore()
const search = ref('')
const statusFilter = ref('')

const sales = useApi<Paginated<Sale>>(() =>
  http.get<Paginated<Sale>>('/sales', {
    params: {
      search: search.value.trim() || undefined,
      status: statusFilter.value || undefined,
      page_size: 100,
    },
  }).then((r) => r.data),
)

const products = ref<ProductPublic[]>([])
const customers = ref<Customer[]>([])

async function loadDependencies() {
  try {
    const [p, c] = await Promise.all([
      http.get<Paginated<ProductPublic>>('/products', { params: { active_only: true, page_size: 100 } }),
      http.get<Paginated<Customer>>('/customers', { params: { page_size: 200 } }),
    ])
    products.value = p.data.items
    customers.value = c.data.items
  } catch (e) {
    console.error('Erreur chargement dépendances ventes:', e)
  }
}

onMounted(() => {
  void sales.run()
  void loadDependencies()
})

// --- Formulaire Nouvelle vente ---
interface SaleLineForm {
  product_id: string
  quantity: number
  unit_price: number
}

const creating = ref(false)
const saving = ref(false)
const formError = ref<string | null>(null)
const selectedCustomerId = ref('')
const customerName = ref('')
const customerPhone = ref('')
const notes = ref('')
const lines = ref<SaleLineForm[]>([{ product_id: '', quantity: 1, unit_price: 0 }])

const productMap = computed(() => new Map(products.value.map((p) => [p.id, p])))
const productOf = (id: string) => productMap.value.get(id)

function openCreate() {
  void loadDependencies()
  selectedCustomerId.value = ''
  customerName.value = ''
  customerPhone.value = ''
  notes.value = ''
  lines.value = [{ product_id: '', quantity: 1, unit_price: 0 }]
  formError.value = null
  creating.value = true
}

function onSelectExistingCustomer() {
  const c = customers.value.find((x) => x.id === selectedCustomerId.value)
  if (!c) return
  customerName.value = c.name
  customerPhone.value = c.phone
}

function onPhoneInput() {
  const cleaned = customerPhone.value.trim()
  if (!cleaned) return
  const match = customers.value.find((c) => c.phone === cleaned)
  if (match) {
    selectedCustomerId.value = match.id
    if (!customerName.value.trim()) {
      customerName.value = match.name
    }
  }
}

function onProductChange(line: SaleLineForm) {
  const p = productOf(line.product_id)
  if (p) {
    line.unit_price = p.selling_price
  }
}

function addLine() {
  lines.value.push({ product_id: '', quantity: 1, unit_price: 0 })
}

function removeLine(index: number) {
  if (lines.value.length <= 1) return
  lines.value.splice(index, 1)
}

function lineTotal(line: SaleLineForm) {
  return Math.max(0, (line.quantity || 0) * (line.unit_price || 0))
}

const grandTotal = computed(() => lines.value.reduce((sum, l) => sum + lineTotal(l), 0))

async function submitSale() {
  formError.value = null
  if (!customerName.value.trim()) {
    formError.value = 'Le nom du client est obligatoire.'
    return
  }
  if (!customerPhone.value.trim()) {
    formError.value = 'Le numéro de téléphone du client est obligatoire.'
    return
  }
  if (lines.value.some((l) => !l.product_id)) {
    formError.value = 'Sélectionnez un produit sur chaque ligne.'
    return
  }
  if (lines.value.some((l) => l.quantity < 1)) {
    formError.value = 'La quantité doit être au moins 1.'
    return
  }

  saving.value = true
  try {
    const payload: SaleCreate = {
      customer_id: selectedCustomerId.value || undefined,
      customer_name: customerName.value.trim(),
      customer_phone: customerPhone.value.trim(),
      notes: notes.value.trim() || undefined,
      lines: lines.value.map((l) => ({
        product_id: l.product_id,
        quantity: l.quantity,
        unit_price: Math.round((l.unit_price || 0) * 100) / 100,
      })),
    }
    const { data: created } = await http.post<Sale>('/sales', payload)
    creating.value = false
    receiptSale.value = created
    void sales.run()
    void loadDependencies()
  } catch (e) {
    formError.value = apiErrorOf(e).detail
  } finally {
    saving.value = false
  }
}

// --- Reçu & Retour ---
const receiptSale = ref<Sale | null>(null)

function openReceipt(sale: Sale) {
  receiptSale.value = sale
}

function escapeHtml(text: string): string {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
}

function printReceipt() {
  const sale = receiptSale.value
  if (!sale) return

  const shopName = escapeHtml(auth.user?.account_name ?? 'StockPilot')
  const rowsHtml = sale.lines
    .map(
      (l) => `
        <tr>
          <td>${escapeHtml(l.product_name)}</td>
          <td class="num">${l.quantity}</td>
          <td class="num">${escapeHtml(formatCurrency(l.unit_price))}</td>
          <td class="num">${escapeHtml(formatCurrency(l.total_xof))}</td>
        </tr>`,
    )
    .join('')

  const returnedBanner =
    sale.status === 'returned'
      ? `<div class="returned">VENTE RETOURNÉE (${escapeHtml(sale.return_reason || 'Retour client')})</div>`
      : ''

  const html = `<!doctype html>
<html lang="fr">
<head>
  <meta charset="utf-8" />
  <title>Reçu ${escapeHtml(sale.reference)}</title>
  <style>
    @page { size: auto; margin: 10mm; }
    * { box-sizing: border-box; }
    html, body {
      margin: 0;
      padding: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      color: #111827;
      background: #fff;
      font-size: 13px;
      line-height: 1.4;
    }
    .receipt {
      max-width: 380px;
      margin: 0 auto;
      padding: 16px;
      border: 1px solid #e5e7eb;
      border-radius: 8px;
    }
    .header {
      text-align: center;
      border-bottom: 1px dashed #d1d5db;
      padding-bottom: 10px;
      margin-bottom: 12px;
    }
    .header h1 { margin: 0 0 2px; font-size: 18px; }
    .header p { margin: 0; color: #6b7280; font-size: 12px; text-transform: uppercase; letter-spacing: 0.06em; }
    .meta {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 6px 12px;
      margin-bottom: 12px;
      font-size: 12px;
    }
    .meta .lbl { color: #6b7280; display: block; font-size: 11px; }
    table {
      width: 100%;
      border-collapse: collapse;
      margin-bottom: 12px;
      font-size: 12px;
    }
    th {
      text-align: left;
      padding: 6px 4px;
      border-top: 1px solid #e5e7eb;
      border-bottom: 1px solid #e5e7eb;
      color: #4b5563;
      font-weight: 600;
    }
    td { padding: 6px 4px; border-bottom: 1px solid #f3f4f6; }
    .num { text-align: right; white-space: nowrap; }
    .total {
      display: flex;
      justify-content: space-between;
      align-items: center;
      border-top: 2px solid #111827;
      padding-top: 10px;
      font-size: 15px;
      font-weight: 700;
    }
    .returned {
      margin-top: 10px;
      padding: 6px 8px;
      text-align: center;
      color: #b91c1c;
      border: 1px solid #fecaca;
      background: #fef2f2;
      border-radius: 6px;
      font-weight: 700;
      font-size: 12px;
    }
    .thanks {
      margin: 12px 0 0;
      text-align: center;
      color: #6b7280;
      font-size: 12px;
    }
  </style>
</head>
<body>
  <div class="receipt">
    <div class="header">
      <h1>${shopName}</h1>
      <p>Reçu de vente</p>
    </div>
    <div class="meta">
      <div><span class="lbl">N° Reçu</span><strong>${escapeHtml(sale.reference)}</strong></div>
      <div><span class="lbl">Date</span><span>${escapeHtml(formatDateTime(sale.created_at))}</span></div>
      <div><span class="lbl">Client</span><strong>${escapeHtml(sale.customer_name)}</strong></div>
      <div><span class="lbl">Téléphone</span><span>${escapeHtml(sale.customer_phone)}</span></div>
    </div>
    <table>
      <thead>
        <tr>
          <th>Article</th>
          <th class="num">Qté</th>
          <th class="num">P.U.</th>
          <th class="num">Total</th>
        </tr>
      </thead>
      <tbody>${rowsHtml}</tbody>
    </table>
    <div class="total">
      <span>TOTAL PAYÉ</span>
      <span>${escapeHtml(formatCurrency(sale.total_xof))}</span>
    </div>
    ${returnedBanner}
    <p class="thanks">Merci pour votre confiance !</p>
  </div>
</body>
</html>`

  const iframe = document.createElement('iframe')
  iframe.style.position = 'fixed'
  iframe.style.width = '0'
  iframe.style.height = '0'
  iframe.style.border = '0'
  iframe.style.visibility = 'hidden'
  document.body.appendChild(iframe)

  const doc = iframe.contentWindow?.document
  if (!doc || !iframe.contentWindow) {
    document.body.removeChild(iframe)
    return
  }
  doc.open()
  doc.write(html)
  doc.close()

  iframe.contentWindow.focus()
  iframe.contentWindow.print()
  setTimeout(() => {
    if (iframe.parentNode) {
      iframe.parentNode.removeChild(iframe)
    }
  }, 1000)
}

async function returnSale(sale: Sale) {
  const reason = prompt(`Motif du retour pour la vente ${sale.reference} (${sale.customer_name}) :`, 'Produit retourné par le client')
  if (reason === null) return
  try {
    await http.post(`/sales/${sale.id}/return`, { reason })
    void sales.run()
    void loadDependencies()
  } catch (e) {
    alert(apiErrorOf(e).detail)
  }
}
</script>

<template>
  <div class="sales">
    <div class="sales__bar">
      <div class="sales__search">
        <Search :size="16" class="sales__search-icon" />
        <input
          v-model="search"
          class="input"
          placeholder="Rechercher par client, téléphone ou N° vente…"
          @keyup.enter="sales.run()"
        />
      </div>
      <select v-model="statusFilter" class="select" style="width: auto;" @change="sales.run()">
        <option value="">Toutes les ventes</option>
        <option value="completed">Validées</option>
        <option value="returned">Retournées</option>
      </select>
      <button class="btn btn--primary" @click="openCreate">
        <Plus :size="16" />
        <span>Nouvelle vente</span>
      </button>
    </div>

    <div class="card card--flat sales__panel">
      <table v-if="sales.data?.items.length" class="table">
        <thead>
          <tr>
            <th>Référence</th>
            <th>Client</th>
            <th>Téléphone</th>
            <th>Articles</th>
            <th>Total</th>
            <th>Date</th>
            <th>Statut</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="sale in sales.data.items" :key="sale.id">
            <td><strong>{{ sale.reference }}</strong></td>
            <td>{{ sale.customer_name }}</td>
            <td>{{ sale.customer_phone }}</td>
            <td>{{ sale.lines.map((l) => `${l.product_name} ×${l.quantity}`).join(', ') }}</td>
            <td><strong>{{ formatCurrency(sale.total_xof) }}</strong></td>
            <td>{{ formatDateTime(sale.created_at) }}</td>
            <td>
              <span class="badge" :class="sale.status === 'completed' ? 'badge--ok' : 'badge--out'">
                {{ sale.status === 'completed' ? 'Validée' : 'Retournée' }}
              </span>
            </td>
            <td class="sales__actions">
              <button class="btn btn--ghost btn--sm" @click="openReceipt(sale)" title="Voir / Imprimer le reçu">
                <Receipt :size="14" />
                <span>Reçu</span>
              </button>
              <button
                v-if="sale.status === 'completed'"
                class="btn btn--ghost btn--sm"
                @click="returnSale(sale)"
                title="Enregistrer un retour client (remet le stock)"
              >
                <RotateCcw :size="14" />
                <span>Retour</span>
              </button>
            </td>
          </tr>
        </tbody>
      </table>
      <p v-else-if="sales.error" class="empty">{{ sales.error }}</p>
      <p v-else class="empty muted">Aucune vente enregistrée pour le moment.</p>
    </div>

    <!-- Modale Nouvelle vente -->
    <dialog :open="creating" class="sales__dialog" @close="creating = false">
      <h2 class="sales__dialog-title">Nouvelle vente</h2>
      <p v-if="formError" class="sales__error">{{ formError }}</p>

      <div class="sales__form">
        <label v-if="customers.length" class="label">
          Client déjà enregistré <span class="muted">(optionnel — pour pré-remplir)</span>
          <select v-model="selectedCustomerId" class="select" @change="onSelectExistingCustomer">
            <option value="">— Nouveau client —</option>
            <option v-for="c in customers" :key="c.id" :value="c.id">{{ c.name }} ({{ c.phone }})</option>
          </select>
        </label>

        <div class="sales__row">
          <label class="label">
            Nom du client *
            <input v-model="customerName" class="input" placeholder="Ex: Moussa Diop" required />
          </label>
          <label class="label">
            Téléphone du client *
            <input v-model="customerPhone" class="input" placeholder="Ex: 77 123 45 67" required @blur="onPhoneInput" />
          </label>
        </div>

        <h3 class="sales__section-title">Produits vendus</h3>
        <table class="table table--compact">
          <thead>
            <tr>
              <th>Produit *</th>
              <th>Qté *</th>
              <th>Prix unitaire</th>
              <th>Total</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(line, idx) in lines" :key="idx">
              <td>
                <select v-model="line.product_id" class="select" @change="onProductChange(line)">
                  <option value="">— Choisir un produit —</option>
                  <option v-for="p in products" :key="p.id" :value="p.id" :disabled="p.quantity <= 0">
                    {{ p.name }} (stock : {{ p.quantity }})
                  </option>
                </select>
              </td>
              <td><input v-model.number="line.quantity" type="number" min="1" step="1" class="input input--sm" /></td>
              <td><input v-model.number="line.unit_price" type="number" min="0" step="1" class="input input--sm" /></td>
              <td><strong>{{ formatCurrency(lineTotal(line)) }}</strong></td>
              <td>
                <button v-if="lines.length > 1" type="button" class="btn btn--ghost btn--sm" @click="removeLine(idx)">
                  <Minus :size="14" />
                </button>
              </td>
            </tr>
          </tbody>
        </table>
        <button type="button" class="btn btn--ghost btn--sm" style="align-self: flex-start;" @click="addLine">
          <Plus :size="14" /> Ajouter un autre produit
        </button>

        <label class="label">
          Note <span class="muted">(optionnel)</span>
          <input v-model="notes" class="input" placeholder="Remarque sur la vente…" />
        </label>

        <div class="sales__total">
          <span>Total à encaisser :</span>
          <strong>{{ formatCurrency(grandTotal) }}</strong>
        </div>
      </div>

      <footer class="sales__footer">
        <button type="button" class="btn btn--ghost" @click="creating = false">Annuler</button>
        <button type="button" class="btn btn--primary" :disabled="saving" @click="submitSale">
          {{ saving ? 'Enregistrement…' : 'Valider la vente et générer le reçu' }}
        </button>
      </footer>
    </dialog>

    <!-- Modale Reçu imprimable -->
    <dialog v-if="receiptSale" :open="true" class="sales__dialog sales__dialog--receipt" @close="receiptSale = null">
      <div id="printable-receipt" class="receipt">
        <div class="receipt__header">
          <h2>{{ auth.user?.account_name ?? 'StockPilot' }}</h2>
          <p class="muted">Reçu de vente</p>
        </div>
        <div class="receipt__meta">
          <div><span>N° Reçu :</span> <strong>{{ receiptSale.reference }}</strong></div>
          <div><span>Date :</span> <span>{{ formatDateTime(receiptSale.created_at) }}</span></div>
          <div><span>Client :</span> <strong>{{ receiptSale.customer_name }}</strong></div>
          <div><span>Téléphone :</span> <span>{{ receiptSale.customer_phone }}</span></div>
        </div>
        <table class="table table--compact receipt__table">
          <thead>
            <tr>
              <th>Article</th>
              <th>Qté</th>
              <th>P.U.</th>
              <th>Total</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(l, i) in receiptSale.lines" :key="i">
              <td>{{ l.product_name }}</td>
              <td>{{ l.quantity }}</td>
              <td>{{ formatCurrency(l.unit_price) }}</td>
              <td>{{ formatCurrency(l.total_xof) }}</td>
            </tr>
          </tbody>
        </table>
        <div class="receipt__total">
          <span>TOTAL PAYÉ</span>
          <strong>{{ formatCurrency(receiptSale.total_xof) }}</strong>
        </div>
        <p v-if="receiptSale.status === 'returned'" class="receipt__returned">
          VENTE RETOURNÉE ({{ receiptSale.return_reason || 'Retour client' }})
        </p>
        <p class="receipt__thanks muted">Merci pour votre confiance !</p>
      </div>

      <footer class="sales__footer no-print">
        <button type="button" class="btn btn--ghost" @click="receiptSale = null">Fermer</button>
        <button type="button" class="btn btn--primary" @click="printReceipt">
          <Printer :size="16" /> Imprimer le reçu
        </button>
      </footer>
    </dialog>
  </div>
</template>

<style scoped>
.sales { display: flex; flex-direction: column; gap: 16px; }
.sales__bar { display: flex; gap: 12px; align-items: center; justify-content: space-between; flex-wrap: wrap; }
.sales__search { position: relative; flex: 1; max-width: 340px; }
.sales__search-icon { position: absolute; left: 12px; top: 50%; transform: translateY(-50%); color: var(--color-text-muted); }
.sales__search .input { padding-left: 34px; }
.sales__panel { overflow-x: auto; padding: 0; }
.sales__actions { display: flex; gap: 6px; justify-content: flex-end; }
.sales__dialog { width: min(680px, 95vw); border: 1px solid var(--color-border); border-radius: 12px; padding: 24px; background: var(--color-surface); }
.sales__dialog--receipt { width: min(460px, 95vw); }
.sales__dialog-title { margin: 0 0 16px; font-size: 18px; }
.sales__error { padding: 10px 12px; border-radius: 8px; background: rgba(220, 38, 38, 0.1); color: var(--color-danger); margin-bottom: 12px; font-size: 13px; }
.sales__form { display: flex; flex-direction: column; gap: 14px; }
.sales__row { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.sales__section-title { margin: 4px 0 0; font-size: 14px; }
.sales__total { display: flex; justify-content: space-between; align-items: center; padding: 12px 14px; border-radius: 8px; background: var(--color-bg-subtle, rgba(148, 163, 184, 0.12)); font-size: 16px; }
.sales__footer { display: flex; justify-content: flex-end; gap: 10px; margin-top: 18px; }
.input--sm { width: 90px; }

.receipt { display: flex; flex-direction: column; gap: 12px; }
.receipt__header { text-align: center; border-bottom: 1px dashed var(--color-border); padding-bottom: 10px; }
.receipt__header h2 { margin: 0; font-size: 18px; }
.receipt__meta { display: grid; grid-template-columns: 1fr 1fr; gap: 6px 12px; font-size: 13px; }
.receipt__total { display: flex; justify-content: space-between; font-size: 16px; border-top: 2px solid var(--color-text); padding-top: 10px; }
.receipt__returned { color: var(--color-danger); font-weight: 700; text-align: center; }
.receipt__thanks { text-align: center; font-size: 12px; margin: 4px 0 0; }
</style>
