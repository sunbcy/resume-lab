<script setup lang="ts">
import { computed } from 'vue';
import type { ResumeConfig, ThemeConfig } from '@/types/resume';
import Template1 from './templates/Template1.vue';
import Template2 from './templates/Template2.vue';
import Template3 from './templates/Template3.vue';
import Template4 from './templates/Template4.vue';
import Template5 from './templates/Template5.vue';
import Template6 from './templates/Template6.vue';
import Template7 from './templates/Template7.vue';

const props = defineProps<{
  value: ResumeConfig;
  theme: ThemeConfig;
  template: string;
}>();

const Current = computed(() => {
  switch (props.template) {
    case 'template2':
      return Template2;
    case 'template3':
      return Template3;
    case 'template4':
      return Template4;
    case 'template5':
      return Template5;
    case 'template6':
      return Template6;
    case 'template7':
      return Template7;
    default:
      return Template1;
  }
});
</script>

<template>
  <component :is="Current" :value="value" :theme="theme" />
</template>
