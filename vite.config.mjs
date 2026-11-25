import {defineConfig} from 'vite';
import vue from '@vitejs/plugin-vue';

export default defineConfig({
  plugins: [vue({template: {compilerOptions: {isCustomElement: tag => tag === 'edutictac-account'}}})],
  publicDir: false,
  define: {
    'process.env.NODE_ENV': JSON.stringify('production'),
    __VUE_OPTIONS_API__: false,
    __VUE_PROD_DEVTOOLS__: false,
    __VUE_PROD_HYDRATION_MISMATCH_DETAILS__: false,
  },
  build: {
    outDir: 'public/assets/ui',
    emptyOutDir: false,
    lib: {entry: 'src/main.js', formats: ['es'], fileName: () => 'play-ui.js'},
    minify: true,
    sourcemap: false,
  },
});
