/// <reference types="vite/client" />

declare module '*.vue' {
  import { DefineComponent } from 'vue'
  // The installed Vue checker does not infer defineExpose through this wildcard declaration.
  // Keep the legacy component-instance boundary until the checker and its template refs migrate.
  // eslint-disable-next-line @typescript-eslint/no-explicit-any, @typescript-eslint/ban-types
  const component: DefineComponent<{}, {}, any>
  export default component
}
