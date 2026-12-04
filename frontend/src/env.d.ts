/// <reference types="vite/client" />

/** 由 vite.config.ts 的 define 注入：免费版模式下隐藏订阅/看板/兑换码入口 */
declare const __FREE_MODE__: boolean;

declare module '*.vue' {
  import type { DefineComponent } from 'vue';
  const component: DefineComponent<{}, {}, any>;
  export default component;
}
