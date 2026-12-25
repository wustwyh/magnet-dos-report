(() => {
  'use strict';
  const chapters = window.REPORT_MANIFEST;
  document.querySelector('.brand').href = '#' + chapters[0].id;
  const root = document.querySelector('#chapter');
  const sidebar = document.querySelector('#sidebar');
  const escape = s => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  let token = 0;
  let resizeObserver;
  let resizeFrame = 0;
  window.REPORT_CONTENT = {};
  document.querySelector('#menu').addEventListener('click', () => {
    const open = sidebar.classList.toggle('open');
    document.querySelector('#menu').setAttribute('aria-expanded', String(open));
  });
  root.addEventListener('click', async event => {
    if (!event.target.closest('[data-copy-guide]')) return;
    const guide = root.querySelector('#gpt-guide');
    const status = root.querySelector('[data-copy-status]');
    try {
      await navigator.clipboard.writeText(guide.value);
      status.textContent = '已复制教程';
    } catch {
      guide.focus();
      guide.select();
      status.textContent = '已选中教程，请按 Ctrl+C 复制或直接下载';
    }
  });
  let stage = null;
  let group = '';
  const nav = document.querySelector('#navigation');
  let stageSection = nav;
  let groupSection;
  for (const chapter of chapters) {
    if ((chapter.stage || null) !== stage) {
      stage = chapter.stage || null;
      group = '';
      stageSection = nav;
      if (stage) {
        stageSection = document.createElement('details');
        stageSection.className = 'nav-stage';
        stageSection.open = !stage.startsWith('归档 · ');
        const heading = document.createElement('summary');
        heading.className = 'nav-stage-title';
        heading.textContent = stage;
        stageSection.append(heading);
        nav.append(stageSection);
      }
    }
    if (chapter.group !== group) {
      group = chapter.group;
      groupSection = document.createElement('details');
      groupSection.className = 'nav-module';
      groupSection.open = ['整体框架', '晶体结构分析', '神经网络可解释性分析', '模型 3 · WyFormer + DiffCSP++', '筛选与评分'].includes(group);
      groupSection.setAttribute('aria-label', group);
      const heading = document.createElement('summary');
      heading.className = 'nav-group';
      heading.textContent = group;
      groupSection.append(heading);
      stageSection.append(groupSection);
    }
    const a = document.createElement('a');
    a.className = 'nav-link'; a.href = '#' + chapter.id; a.textContent = chapter.title;
    a.dataset.chapter = chapter.id; groupSection.append(a);
  }
  function load(chapter) {
    if (window.REPORT_CONTENT[chapter.id]) return Promise.resolve(window.REPORT_CONTENT[chapter.id]);
    return new Promise((resolve, reject) => {
      const script = document.createElement('script');
      script.src = chapter.script || 'chapters/' + chapter.id + '.js';
      script.onload = () => { script.remove(); resolve(window.REPORT_CONTENT[chapter.id]); };
      script.onerror = () => { script.remove(); reject(new Error('章节文件未能读取，请完整解压报告项目后打开。')); };
      document.head.append(script);
    });
  }
  async function show() {
    const call = ++token;
    if (resizeObserver) resizeObserver.disconnect();
    cancelAnimationFrame(resizeFrame);
    const hash = decodeURIComponent(location.hash.slice(1));
    const moved = {'model1-v11/v12-results': 'model1-v12', 'model2-v67/dos-ablation': 'model2-predicted-dos-ablation',
      'diffcsp-policy-offline': 'symmetry-diffcsp-rl/direct-eval'};
    const parts = (moved[hash] || hash).split('/');
    const chapter = chapters.find(c => c.id === parts[0]) || chapters[0];
    for (const a of nav.querySelectorAll('a')) {
      if (a.dataset.chapter === chapter.id) a.setAttribute('aria-current', 'page');
      else a.removeAttribute('aria-current');
    }
    for (const module of nav.querySelectorAll('.nav-module')) {
      module.classList.toggle('has-current', Boolean(module.querySelector('[aria-current="page"]')));
    }
    sidebar.classList.remove('open');
    document.querySelector('#menu').setAttribute('aria-expanded', 'false');
    document.querySelector('#current-group').textContent = [chapter.stage, chapter.group].filter(Boolean).join(' / ');
    document.title = chapter.title + ' · 磁体 DOS 实验报告';
    root.innerHTML = '<p role="status">正在读取章节…</p>';
    try {
      const data = await load(chapter);
      if (call !== token) return;
      root.innerHTML = '';
      if (data.legacy) {
        const frame = document.createElement('iframe');
        frame.className = 'legacy-frame'; frame.title = chapter.title;
        frame.setAttribute('sandbox', 'allow-scripts allow-same-origin allow-top-navigation-by-user-activation');
        if (data.allowDownloads) frame.sandbox.add('allow-downloads');
        frame.addEventListener('load', () => {
          const doc = frame.contentDocument;
          const resize = () => {
            cancelAnimationFrame(resizeFrame);
            resizeFrame = requestAnimationFrame(() => {
              if (call !== token) return;
              const h = Math.ceil(doc.body.getBoundingClientRect().height + 100);
              if (Math.abs(frame.offsetHeight - h) > 4) frame.style.height = Math.max(h, 600) + 'px';
            });
          };
          resizeObserver = new ResizeObserver(resize); resizeObserver.observe(doc.body);
          doc.querySelectorAll('img').forEach(img => img.addEventListener('load', resize));
          resize();
        });
        frame.srcdoc = '<base href="' + escape(new URL('.', location.href).href) + '">' + data.html;
        root.append(frame);
      } else {
        root.innerHTML = data.html;
        root.querySelectorAll('[data-section]').forEach(a => {
          a.href = '#' + chapter.id + '/' + a.dataset.section;
        });
      }
      const n = chapters.indexOf(chapter);
      const footer = document.createElement('nav');
      footer.className = 'chapter-footer'; footer.setAttribute('aria-label', '相邻章节');
      footer.innerHTML = (n ? '<a href="#' + chapters[n-1].id + '">上一章：' + escape(chapters[n-1].title) + '</a>' : '<span></span>') +
        (n < chapters.length - 1 ? '<a href="#' + chapters[n+1].id + '">下一章：' + escape(chapters[n+1].title) + '</a>' : '');
      root.append(footer);
      if (parts[1] && !data.legacy) document.getElementById(parts[1])?.scrollIntoView();
      else window.scrollTo(0, 0);
    } catch (error) { if (call === token) root.innerHTML = '<p class="error" role="alert">' + escape(error.message) + '</p>'; }
  }
  window.addEventListener('hashchange', show);
  show();
})();
