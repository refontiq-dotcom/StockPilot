<script setup lang="ts">
// Point de montage de l'application : le routage porte l'intégralité de l'UI.
// Les vues authentifiées vivent sous `AppLayout` (sidebar) ; login/register
// sont des pages pleines sans chrome.
</script>

<template>
  <RouterView />
</template>
