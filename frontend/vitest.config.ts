import { defineConfig } from 'vitest/config'

export default defineConfig({
  test: {
    pool: 'vmForks',
    isolate: true,
    environment: 'node',
    include: ['src/**/*.{test,spec}.ts'],
  },
})
