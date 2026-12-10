<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { Pencil, Plus, Tags } from 'lucide-vue-next'
import { http, apiErrorOf } from '../api/http'
import { useApi } from '../composables/useApi'
import { useAuthStore } from '../stores/auth'
import type { CategoryInput, CategoryWithCount } from '../types/api'
import { formatDate } from '../utils/format'

const auth = useAuthStore()
const isAdmin = computed(() => auth.user?.role === 'admin')

const categories = useApi<CategoryWithCount[]>(() => http.get<CategoryWithCount[]>('/categories').then((r) => r.data))

onMounted(() => {
  void categories.run()
})

// --- Création / renommage ---
const creating = ref(false)
const renameId = ref<string | null>(null)
const draft = ref('')
const error = ref<string | null>(null)

function startCreate() {
  draft.value = ''
  renameId.value = null
  error.value = null
  creating.value = true
}

function startRename(category: CategoryWithCount) {
  draft.value = category.name
  renameId.value = category.id
  error.value = null
  creating.value = true
}

async function submit() {
  error.value = null
  const input: CategoryInput = { name: draft.value.trim() }
  if (!input.name) {
    error.value = 'Le nom est requis.'
    return
  }
  try {
    if (renameId.value) {
      await http.patch(`/categories/${renameId.value}`, input)
    } else {
      await http.post('/categories', input)
    }
    creating.value = false
    await categories.run()
  } catch (e) {
    error.value = apiErrorOf(e).detail
  }
}

async function remove(category: CategoryWithCount) {
  const label = category.product_count > 0 ? `${category.product_count} produit(s)` : 'aucun produit'
  if (!confirm(`Supprimer « ${category.name} » (${label}) ?`)) return
  try {
    await http.delete(`/categories/${category.id}`)
    await categories.run()
  } catch (e) {
    error.value = apiErrorOf(e).detail
  }
}
</script>

<template>
  <div class="cats">
    <div class="cats__bar">
      <p class="muted cats__hint">Les catégories organisent votre catalogue. La suppression est interdite si des produits y sont rattachés.</p>
      <button v-if="isAdmin" class="btn btn--primary" @click="startCreate">
        <Plus :size="16" />
        <span>Nouvelle catégorie</span>
      </button>
    </div>

    <p v-if="error" class="cats__error">{{ error }}</p>

    <div class="card card--flat cats__panel">
      <table v-if="categories.data?.length" class="table">
        <thead>
          <tr>
            <th>Catégorie</th>
            <th>Produits</th>
            <th>Créée le</th>
            <th v-if="isAdmin"></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="cat in categories.data" :key="cat.id">
            <td>
              <span class="cats__name">
                <Tags :size="16" class="cats__icon" />
                {{ cat.name }}
              </span>
            </td>
            <td>{{ cat.product_count }}</td>
            <td class="muted">{{ formatDate(cat.created_at) }}</td>
            <td v-if="isAdmin" class="cats__actions">
              <button class="btn btn--ghost btn--sm" @click="startRename(cat)">
                <Pencil :size="14" />
              </button>
              <button class="btn btn--ghost btn--sm" :disabled="cat.product_count > 0" @click="remove(cat)">
                <span>Suppr.</span>
              </button>
            </td>
          </tr>
        </tbody>
      </table>
      <p v-else-if="categories.error" class="empty">{{ categories.error }}</p>
      <p v-else class="empty muted">Aucune catégorie pour le moment.</p>
    </div>

    <form v-if="creating && isAdmin" class="cats__create" @submit.prevent="submit">
      <label class="label">{{ renameId ? 'Renommer la catégorie' : 'Nom de la catégorie' }}</label>
      <div class="cats__create-row">
        <input v-model="draft" class="input" required minlength="1" autofocus @keydown.esc="creating = false" />
        <button type="submit" class="btn btn--primary">{{ renameId ? 'Renommer' : 'Créer' }}</button>
        <button type="button" class="btn btn--ghost" @click="creating = false">Annuler</button>
      </div>
    </form>
  </div>
</template>

<style scoped>
.cats {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.cats__bar {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
}

.cats__hint {
  margin: 0;
  font-size: 13px;
}

.cats__error {
  margin: 0;
  padding: 10px 12px;
  border-radius: var(--radius-input);
  background: var(--color-danger-soft);
  color: var(--color-danger);
  font-size: 13px;
}

.cats__panel {
  padding: 0;
  overflow-x: auto;
}

.cats__panel .table th:first-child,
.cats__panel .table td:first-child {
  padding-left: 16px;
}

.cats__panel .table th:last-child,
.cats__panel .table td:last-child {
  padding-right: 16px;
}

.cats__name {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-weight: 500;
}

.cats__icon {
  color: var(--color-accent);
}

.cats__actions {
  display: flex;
  gap: 6px;
  justify-content: flex-end;
}

.btn--sm {
  padding: 6px 10px;
  font-size: 13px;
}

.cats__create {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.cats__create-row {
  display: flex;
  gap: 12px;
  align-items: center;
}

.cats__create-row .input {
  max-width: 320px;
}
</style>
