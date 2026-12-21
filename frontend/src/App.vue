<template>
  <div class="app-shell">
    <header class="navbar">
      <RouterLink to="/" class="brand">RE:FIT</RouterLink>
      <nav>
        <RouterLink to="/">HOME</RouterLink>
        <RouterLink to="/studio">STUDIO</RouterLink>
      </nav>
    </header>
    <main>
      <RouterView />
    </main>
  </div>
</template>

<style scoped>
.navbar {
  height: var(--rf-header-h);
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0 20px;
  background: #000005;
  border-bottom: 1px solid var(--rf-border);
}
.brand {
  font-family: var(--rf-font-display);
  font-size: 1rem;
  font-weight: 900;
  letter-spacing: 0.16em;
  color: var(--rf-accent);
  text-decoration: none;
}
nav {
  display: flex;
  gap: 18px;
}
nav a {
  font-family: var(--rf-font-mono);
  font-size: 0.72rem;
  font-weight: 500;
  letter-spacing: 0.12em;
  color: var(--rf-muted);
  text-decoration: none;
  padding: 6px 10px;
  border-radius: 4px;
  transition: color 0.15s ease, background 0.15s ease;
}
nav a:hover,
nav a.router-link-active {
  color: var(--rf-accent);
  background: var(--rf-accent-soft);
}
</style>
