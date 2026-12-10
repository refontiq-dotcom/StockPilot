/**
 * Composable de chargement générique : encapsule le trio `data / loading / error`
 * des vues qui consomment l'API, et normalise les erreurs Axios en message lisible.
 *
 * Renvoie un objet `reactive` : les refs imbriquées (`data`, `loading`, `error`)
 * sont automatiquement déballées par Vue, que l'on accède à `vue.data` dans le
 * `<script setup>` ou dans le template. `run` reste une méthode simple.
 */

import { reactive, ref, type Ref } from 'vue'
import { apiErrorOf } from '../api/http'

export function useApi<T>(fetcher: () => Promise<T>) {
  const data: Ref<T | null> = ref(null)
  const loading = ref(false)
  const error: Ref<string | null> = ref(null)

  async function run(): Promise<T | null> {
    loading.value = true
    error.value = null
    try {
      data.value = await fetcher()
    } catch (e) {
      error.value = apiErrorOf(e).detail
    } finally {
      loading.value = false
    }
    return data.value
  }

  return reactive({ data, loading, error, run })
}
