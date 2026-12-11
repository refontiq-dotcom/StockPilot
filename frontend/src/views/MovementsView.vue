<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ArrowDownCircle, ArrowUpCircle } from 'lucide-vue-next'
import { http, apiErrorOf } from '../api/http'
import { useApi } from '../composables/useApi'
import type { Movement, MovementInput, MovementType, Paginated, ProductPublic } from '../types/api'
import { formatCurrency, formatDateTime } from '../utils/format'

// Produits (pour le sélecteur du formulaire) + mouvements récents du compte.
const products = useApi<Paginated<ProductPublic>>(() =>
  http.get<Paginated<ProductPublic>>('/products', { params: { page_size: 100 } }).then((r) => r.data),
)
const movements = useApi<Paginated<Movement>>(() =>
  http.get<Paginated<Movement>>('/movements', { params: { page_size: 20 } }).then((r) => r.data),
)

onMounted(() => {
  void products.run()
  void movements.run()
})

// --- Formulaire d'enregistrement ---
const form = ref({ product_id: '', movement_type: 'out' as MovementType, quantity: 1, reason: 'Vente client' })
const busy = ref(false)
const error = ref<string | null>(null)
const success = ref<string | null>(null)

const requiresReason = computed(() => form.value.movement_type === 'out')
const selectedProduct = computed(() => products.data?.items.find((p) => p.id === form.value.product_id) ?? null)
const saleTotal = computed(() => (selectedProduct.value ? selectedProduct.value.selling_price * Math.max(0, form.value.quantity || 0) : 0))
const remainingStock = computed(() => {
  if (!selectedProduct.value) return null
  const qty = Math.max(0, form.value.quantity || 0)
  return form.value.movement_type === 'out'
    ? selectedProduct.value.quantity - qty
    : selectedProduct.value.quantity + qty
})

async function submit() {
  error.value = null
  success.value = null
  const f = form.value
  if (!f.product_id) {
    error.value = 'Choisissez un produit.'
    return
  }
  if (f.quantity < 1) {
    error.value = 'La quantité doit être au moins 1.'
    return
  }
  if (requiresReason.value && !f.reason.trim()) {
    error.value = 'Le motif est obligatoire pour une sortie.'
    return
  }
  busy.value = true
  try {
    const payload: MovementInput = {
      product_id: f.product_id,
      movement_type: f.movement_type,
      quantity: f.quantity,
      reason: f.reason.trim() || undefined,
    }
    await http.post('/movements', payload)
    success.value = form.value.movement_type === 'out'
      ? 'Vente / sortie enregistrée et stock mis à jour.'
      : 'Entrée enregistrée et stock mis à jour.'
    form.value = { product_id: '', movement_type: 'out', quantity: 1, reason: 'Vente client' }
    await Promise.all([movements.run(), products.run()])
  } catch (e) {
    error.value = apiErrorOf(e).detail
  } finally {
    busy.value = false
  }
}

const productName = (id: string) => products.data?.items.find((p) => p.id === id)?.name ?? id

const sign = (m: Movement) => (m.movement_type === 'in' ? '+' : '−')
</script>

<template>
  <div class="moves">
    <section class="card moves__card">
      <h2 class="moves__h2">Enregistrer une vente ou un mouvement</h2>
      <p class="muted moves__note">
        Chaque vente (sortie) ou entrée ajuste automatiquement le stock du produit et met à jour l'historique.
      </p>

      <p v-if="error" class="moves__error">{{ error }}</p>
      <p v-if="success" class="moves__success">{{ success }}</p>

      <form class="moves__form" @submit.prevent="submit">
        <div class="moves__row">
          <label class="label">Produit
            <select v-model="form.product_id" class="select" required>
              <option value="" disabled>— Choisir —</option>
              <option v-for="p in products.data?.items" :key="p.id" :value="p.id">
                {{ p.name }} ({{ p.quantity }})
              </option>
            </select>
          </label>

          <div class="label">Type
            <div class="moves__type">
              <button
                type="button"
                class="btn"
                :class="form.movement_type === 'in' ? 'btn--primary' : 'btn--ghost'"
                @click="form.movement_type = 'in'"
              >
                <ArrowDownCircle :size="16" />
                <span>Entrée</span>
              </button>
              <button
                type="button"
                class="btn"
                :class="form.movement_type === 'out' ? 'btn--primary' : 'btn--ghost'"
                @click="form.movement_type = 'out'"
              >
                <ArrowUpCircle :size="16" />
                <span>Sortie</span>
              </button>
            </div>
          </div>

          <label class="label">Quantité
            <input v-model.number="form.quantity" class="input" type="number" min="1" step="1" required />
          </label>
        </div>

        <div v-if="selectedProduct" class="moves__summary">
          <div>
            <span class="muted">Stock actuel :</span>
            <strong>{{ selectedProduct.quantity }}</strong>
            <span v-if="remainingStock !== null" class="muted"> → Après opération : </span>
            <strong v-if="remainingStock !== null" :class="{ 'text-danger': remainingStock < 0 }">{{ remainingStock }}</strong>
          </div>
          <div v-if="form.movement_type === 'out'">
            <span class="muted">Prix de vente :</span>
            <strong>{{ formatCurrency(selectedProduct.selling_price) }}</strong>
            <span class="muted"> • Total vente : </span>
            <strong style="color: var(--color-primary, #2563eb);">{{ formatCurrency(saleTotal) }}</strong>
          </div>
        </div>

        <label v-if="requiresReason" class="label">Motif (vente, perte, casse…)
          <input
            v-model="form.reason"
            class="input"
            placeholder="Vente, casse, inventaire…"
            maxlength="500"
            :required="requiresReason"
          />
        </label>

        <button class="btn btn--primary moves__submit" type="submit" :disabled="busy">
          {{ busy ? 'Enregistrement…' : 'Enregistrer' }}
        </button>
      </form>
    </section>

    <section class="card moves__card">
      <h2 class="moves__h2">Derniers mouvements</h2>
      <table v-if="movements.data?.items.length" class="table">
        <thead>
          <tr>
            <th>Produit</th>
            <th>Type</th>
            <th>Quantité</th>
            <th>Après</th>
            <th>Motif</th>
            <th>Le</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="m in movements.data.items" :key="m.id">
            <td>{{ productName(m.product_id) }}</td>
            <td>
              <span class="badge" :class="m.movement_type === 'in' ? 'badge--ok' : 'badge--low'">
                {{ m.movement_type === 'in' ? 'Entrée' : 'Sortie' }}
              </span>
            </td>
            <td class="moves__delta">{{ sign(m) }}{{ m.quantity }}</td>
            <td>{{ m.new_quantity }}</td>
            <td class="muted">{{ m.reason ?? '—' }}</td>
            <td class="muted">{{ formatDateTime(m.created_at) }}</td>
          </tr>
        </tbody>
      </table>
      <p v-else-if="movements.error" class="empty">{{ movements.error }}</p>
      <p v-else class="empty muted">Aucun mouvement enregistré pour l'instant.</p>
    </section>
  </div>
</template>

<style scoped>
.moves {
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.moves__card {
  padding: 20px;
}

.moves__h2 {
  margin: 0 0 4px;
  font-size: 16px;
}

.moves__note {
  margin: 0 0 16px;
  font-size: 13px;
}

.moves__error {
  margin: 0 0 12px;
  padding: 10px 12px;
  border-radius: var(--radius-input);
  background: var(--color-danger-soft);
  color: var(--color-danger);
  font-size: 13px;
}

.moves__success {
  margin: 0 0 12px;
  padding: 10px 12px;
  border-radius: var(--radius-input);
  background: var(--color-success-soft);
  color: var(--color-success);
  font-size: 13px;
}

.moves__form {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.moves__row {
  display: grid;
  grid-template-columns: 1fr 1fr 160px;
  gap: 16px;
}

.moves__row .label {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.moves__type {
  display: flex;
  gap: 8px;
}

.moves__submit {
  align-self: flex-start;
}

.moves__delta {
  font-weight: 600;
}

.moves__summary {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 12px;
  border-radius: 8px;
  background: var(--color-bg-subtle, rgba(148, 163, 184, 0.1));
  font-size: 13px;
}

.text-danger {
  color: var(--color-danger, #dc2626);
}

@media (max-width: 720px) {
  .moves__row {
    grid-template-columns: 1fr;
  }
}
</style>
