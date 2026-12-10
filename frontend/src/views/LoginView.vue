<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { LogIn } from 'lucide-vue-next'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()

const email = ref('')
const password = ref('')
const submitting = computed(() => auth.loading)

async function submit() {
  try {
    await auth.login({ email: email.value, password: password.value })
    const redirect = (route.query.redirect as string) || { name: 'dashboard' }
    void router.push(redirect)
  } catch {
    // l'erreur est lue dans `auth.error`
  }
}
</script>

<template>
  <div class="auth">
    <form class="auth__card card" @submit.prevent="submit">
      <h1>Connexion</h1>
      <p class="muted">Accédez à votre espace StockPilot.</p>

      <p v-if="auth.error" class="auth__error">{{ auth.error }}</p>

      <div class="auth__field">
        <label class="label" for="email">Email</label>
        <input
          id="email"
          v-model="email"
          class="input"
          type="email"
          autocomplete="email"
          required
        />
      </div>
      <div class="auth__field">
        <label class="label" for="password">Mot de passe</label>
        <input
          id="password"
          v-model="password"
          class="input"
          type="password"
          autocomplete="current-password"
          required
        />
      </div>

      <button class="btn btn--primary auth__submit" type="submit" :disabled="submitting">
        <LogIn :size="16" />
        <span>{{ submitting ? 'Connexion…' : 'Se connecter' }}</span>
      </button>

      <p class="auth__link muted">
        Pas encore de compte ?
        <RouterLink to="/register">Créer un compte</RouterLink>
      </p>
    </form>
  </div>
</template>

<style scoped>
.auth {
  min-height: 100vh;
  display: grid;
  place-items: center;
  padding: 24px;
  background: var(--color-bg);
}

.auth__card {
  width: 100%;
  max-width: 380px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.auth__card h1 {
  margin: 0;
  font-size: 22px;
}

.auth__card p {
  margin: 0;
}

.auth__field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.auth__error {
  margin: 0;
  padding: 10px 12px;
  border-radius: var(--radius-input);
  background: var(--color-danger-soft);
  color: var(--color-danger);
  font-size: 13px;
}

.auth__submit {
  width: 100%;
}

.auth__link a {
  color: var(--color-accent);
  font-weight: 600;
  text-decoration: none;
}
</style>
