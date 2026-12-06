/* 粘贴到「有旧数据的那个站点」浏览器 Console 执行，自动下载 localstorage-export.json。
   只导出迁移需要的三个键（自动识别 user 前缀），其他键（token、UI 偏好等）一律忽略。 */
(() => {
  const SUFFIXES = ['resume-config', '-resume-versions', '-ai-analysis-records'];
  const items = [];

  for (let i = 0; i < localStorage.length; i++) {
    const key = localStorage.key(i);
    if (!key) continue;
    if (!SUFFIXES.some(s => key === s || key.endsWith(s))) continue;
    items.push({ name: key, value: localStorage.getItem(key) });
  }

  if (!items.length) {
    console.warn('[导出] 未找到 resume-config / -resume-versions / -ai-analysis-records 相关键。');
    console.warn('[导出] 当前 origin:', location.origin, ' 当前 URL:', location.href);
    return;
  }

  const blob = new Blob([JSON.stringify(items, null, 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = 'localstorage-export.json';
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);

  console.log('[导出] 当前 origin:', location.origin);
  console.log('[导出] 已导出以下键：');
  items.forEach(it => console.log('  ·', it.name));
  console.log('[导出] 文件 localstorage-export.json 已开始下载。');
})();
