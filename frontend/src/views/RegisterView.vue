<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { UserPlus } from 'lucide-vue-next'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const router = useRouter()

const accountName = ref('')
const fullName = ref('')
const email = ref('')
const password = ref('')
const submitting = computed(() => auth.loading)

async function submit() {
  try {
    await auth.register({
      account_name: accountName.value,
      full_name: fullName.value,
      email: email.value,
      password: password.value,
    })
    void router.push({ name: 'dashboard' })
  } catch {
    // l'erreur est lue dans `auth.error`
  }
}
</script>

<template>
  <div class="auth">
    <form class="auth__card card" @submit.prevent="submit">
      <h1>Créer un compte</h1>
      <p class="muted">Un compte commercial et votre profil administrateur seront créés.</p>

      <p v-if="auth.error" class="auth__error">{{ auth.error }}</p>

      <div class="auth__field">
        <label class="label" for="account">Nom du commerce</label>
        <input id="account" v-model="accountName" class="input" required minlength="2" />
      </div>
      <div class="auth__field">
        <label class="label" for="name">Nom complet</label>
        <input id="name" v-model="fullName" class="input" required minlength="2" />
      </div>
      <div class="auth__field">
        <label class="label" for="email">Email</label>
        <input id="email" v-model="email" class="input" type="email" autocomplete="email" required />
      </div>
      <div class="auth__field">
        <label class="label" for="password">Mot de passe</label>
        <input
          id="password"
          v-model="password"
          class="input"
          type="password"
          autocomplete="new-password"
          required
          minlength="8"
        />
      </div>

      <button class="btn btn--primary auth__submit" type="submit" :disabled="submitting">
        <UserPlus :size="16" />
        <span>{{ submitting ? 'Création…' : 'Créer mon compte' }}</span>
      </button>

      <p class="auth__link muted">
        Déjà un compte ?
        <RouterLink to="/login">Se connecter</RouterLink>
      </p>
    </form>
  </div>
</template>

<style scoped>
/* Reprise des styles de la page de connexion (page pleine sans sidebar). */
.auth {
  min-height: 100vh;
  display: grid;
  place-items: center;
  padding: 24px;
  background: var(--color-bg);
}

.auth__card {
  width: 100%;
  max-width: 400px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.auth__card h1 {
  margin: 0;
  font-size: 22px;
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
