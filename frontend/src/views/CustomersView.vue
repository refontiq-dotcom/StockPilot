<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { Plus, Search } from 'lucide-vue-next'
import { http, apiErrorOf } from '../api/http'
import { useApi } from '../composables/useApi'
import type { Customer, Paginated } from '../types/api'
import { formatCurrency, formatDateTime } from '../utils/format'

const search = ref('')

const customers = useApi<Paginated<Customer>>(() =>
  http.get<Paginated<Customer>>('/customers', {
    params: { search: search.value.trim() || undefined, page_size: 100 },
  }).then((r) => r.data),
)

onMounted(() => {
  void customers.run()
})

const creating = ref(false)
const saving = ref(false)
const formError = ref<string | null>(null)
const name = ref('')
const phone = ref('')
const notes = ref('')

function openCreate() {
  name.value = ''
  phone.value = ''
  notes.value = ''
  formError.value = null
  creating.value = true
}

async function save() {
  formError.value = null
  if (!name.value.trim() || !phone.value.trim()) {
    formError.value = 'Nom et téléphone requis.'
    return
  }
  saving.value = true
  try {
    await http.post('/customers', {
      name: name.value.trim(),
      phone: phone.value.trim(),
      notes: notes.value.trim() || undefined,
    })
    creating.value = false
    void customers.run()
  } catch (e) {
    formError.value = apiErrorOf(e).detail
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="customers">
    <div class="customers__bar">
      <div class="customers__search">
        <Search :size="16" class="customers__search-icon" />
        <input
          v-model="search"
          class="input"
          placeholder="Rechercher un client (nom ou téléphone)…"
          @keyup.enter="customers.run()"
        />
      </div>
      <button class="btn btn--primary" @click="openCreate">
        <Plus :size="16" />
        <span>Nouveau client</span>
      </button>
    </div>

    <div class="card card--flat customers__panel">
      <table v-if="customers.data?.items.length" class="table">
        <thead>
          <tr>
            <th>Nom</th>
            <th>Téléphone</th>
            <th>Achats</th>
            <th>Total dépensé</th>
            <th>Dernier achat</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="c in customers.data.items" :key="c.id">
            <td><strong>{{ c.name }}</strong></td>
            <td>{{ c.phone }}</td>
            <td>{{ c.sales_count }}</td>
            <td>{{ formatCurrency(c.total_spent_xof) }}</td>
            <td>{{ c.last_sale_at ? formatDateTime(c.last_sale_at) : '—' }}</td>
          </tr>
        </tbody>
      </table>
      <p v-else-if="customers.error" class="empty">{{ customers.error }}</p>
      <p v-else class="empty muted">Aucun client enregistré pour le moment. Ils sont ajoutés automatiquement lors de chaque vente.</p>
    </div>

    <dialog :open="creating" class="customers__dialog" @close="creating = false">
      <h2 style="margin: 0 0 16px;">Nouveau client</h2>
      <p v-if="formError" class="customers__error">{{ formError }}</p>
      <div class="customers__form">
        <label class="label">Nom du client *
          <input v-model="name" class="input" required />
        </label>
        <label class="label">Téléphone *
          <input v-model="phone" class="input" required />
        </label>
        <label class="label">Notes
          <input v-model="notes" class="input" />
        </label>
      </div>
      <footer class="customers__footer">
        <button type="button" class="btn btn--ghost" @click="creating = false">Annuler</button>
        <button type="button" class="btn btn--primary" :disabled="saving" @click="save">
          {{ saving ? 'Enregistrement…' : 'Enregistrer' }}
        </button>
      </footer>
    </dialog>
  </div>
</template>

<style scoped>
.customers { display: flex; flex-direction: column; gap: 16px; }
.customers__bar { display: flex; gap: 12px; align-items: center; justify-content: space-between; flex-wrap: wrap; }
.customers__search { position: relative; flex: 1; max-width: 340px; }
.customers__search-icon { position: absolute; left: 12px; top: 50%; transform: translateY(-50%); color: var(--color-text-muted); }
.customers__search .input { padding-left: 34px; }
.customers__panel { overflow-x: auto; padding: 0; }
.customers__dialog { width: min(440px, 95vw); border: 1px solid var(--color-border); border-radius: 12px; padding: 24px; background: var(--color-surface); }
.customers__error { padding: 10px 12px; border-radius: 8px; background: rgba(220, 38, 38, 0.1); color: var(--color-danger); margin-bottom: 12px; font-size: 13px; }
.customers__form { display: flex; flex-direction: column; gap: 12px; }
.customers__footer { display: flex; justify-content: flex-end; gap: 10px; margin-top: 18px; }
</style>
