(function () {
  var pane = document.getElementById('pane');
  if (!pane) return;

  var tree = document.getElementById('tree');
  var searchEl = document.getElementById('treeSearch');
  var clearEl = document.getElementById('treeSearchClear');

  /* ---------- 目录高亮与二级目录展开 ---------- */
  function normHash(hash) {
    if (!hash) return '';
    try { return decodeURIComponent(hash); } catch (e) { return hash; }
  }

  function markActive(path, hash) {
    var h = normHash(hash);
    var isRoot = !path || /\/$/.test(path);
    [].forEach.call(document.querySelectorAll('.tree .tree-item'), function (a) {
      var hit = isRoot ? /\/$/.test(a.pathname) : a.pathname === path;
      a.classList.toggle('active', hit);
      if (hit) openNode(a.closest('.tree-node'), true);
    });
    [].forEach.call(document.querySelectorAll('.tree .tree-subitem'), function (a) {
      /* href 带 baseurl，dataset.section 不带，用 URL 解析后再比对 path 与 hash */
      var u = new URL(a.href, location.href);
      var hit = !!h && u.pathname === (path || location.pathname) && normHash(u.hash) === h;
      a.classList.toggle('active', hit);
      if (hit) openNode(a.closest('.tree-node'), true);
    });

    /* 就地换页时同步更新独立导航项，避免「总览」等旧高亮状态残留 */
    [].forEach.call(tree.querySelectorAll('.tree-link'), function (a) {
      var u = new URL(a.href, location.href);
      a.classList.toggle('active', u.pathname === (path || location.pathname));
    });
  }

  /* ---------- 滚动联动：按视口内当前小节切换侧栏高亮 ---------- */
  var spyLockUntil = 0;
  var spyRaf = 0;

  function lockSpy(ms) {
    spyLockUntil = Date.now() + (ms || 600);
  }

  function setActiveSection(id) {
    var path = location.pathname;
    [].forEach.call(tree.querySelectorAll('.tree-subitem'), function (a) {
      var u = new URL(a.href, location.href);
      var hit = !!id && u.pathname === path && normHash(u.hash) === '#' + id;
      a.classList.toggle('active', hit);
      if (hit) openNode(a.closest('.tree-node'), false);
    });
  }

  function spy() {
    spyRaf = 0;
    if (Date.now() < spyLockUntil) return;
    var heads = [].slice.call(pane.querySelectorAll('h2[id]'));
    if (!heads.length) return;
    var line = 120;   /* 视口顶部往下 120px 作为判定线 */
    var current = '';
    for (var i = 0; i < heads.length; i++) {
      var r = heads[i].getBoundingClientRect();
      if (r.top <= line) current = heads[i].id;
      else break;
    }
    setActiveSection(current);
  }

  function queueSpy() {
    if (spyRaf) return;
    spyRaf = window.requestAnimationFrame(spy);
  }

  window.addEventListener('scroll', queueSpy, { passive: true });
  window.addEventListener('resize', queueSpy);

  function openNode(node, exclusive) {
    if (!node) return;
    if (exclusive) {
      [].forEach.call(tree.querySelectorAll('.tree-node.open'), function (n) {
        if (n !== node) n.classList.remove('open');
      });
    }
    node.classList.add('open');
    var caret = node.querySelector('.tree-caret');
    if (caret) caret.setAttribute('aria-expanded', 'true');
  }

  [].forEach.call(tree.querySelectorAll('.tree-node'), function (node) {
    var caret = node.querySelector('.tree-caret');
    if (!caret) return;
    caret.addEventListener('click', function (e) {
      e.preventDefault();
      e.stopPropagation();
      var open = node.classList.toggle('open');
      caret.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
  });

  /* ---------- 页内锚点 ---------- */
  function scrollToHash(hash) {
    lockSpy(700);
    if (!hash) { window.scrollTo(0, 0); return; }
    var id = decodeURIComponent(hash.slice(1));
    var el = document.getElementById(id);
    if (el) {
      el.scrollIntoView({ block: 'start' });
      window.scrollBy(0, -12);
    } else {
      window.scrollTo(0, 0);
    }
  }

  /* ---------- 就地换页 ---------- */
  function bindNav() {
    [].forEach.call(pane.querySelectorAll('.chap-nav a'), function (a) {
      if (a.dataset.bound) return;
      a.dataset.bound = '1';
      a.addEventListener('click', function (e) {
        if (e.metaKey || e.ctrlKey || e.shiftKey) return;
        e.preventDefault();
        swap(a.href, true);
      });
    });
  }

  function swap(url, push) {
    var target = new URL(url, location.href);
    if (searchEl && searchEl.value) {   /* 点走之后清掉筛选，避免目标节点还带着隐藏状态 */
      searchEl.value = '';
      restoreOpenState();
    }
    if (target.pathname === location.pathname && target.hash) {
      scrollToHash(target.hash);
      markActive(target.pathname, target.hash);
      if (push) history.pushState({ url: target.href }, '', target.href);
      return Promise.resolve();
    }
    return fetch(target.pathname + target.search, { cache: 'force-cache' })
      .then(function (r) {
        if (!r.ok) throw new Error('HTTP ' + r.status);
        return r.text();
      })
      .then(function (text) {
        var doc = new DOMParser().parseFromString(text, 'text/html');
        var next = doc.getElementById('pane');
        if (!next) throw new Error('pane not found');
        pane.innerHTML = next.innerHTML;
        document.title = doc.title;
        if (push) history.pushState({ url: target.href }, '', target.href);
        markActive(target.pathname, target.hash);
        scrollToHash(target.hash);
        bindNav();
        setTimeout(queueSpy, 120);
      })
      .catch(function () {
        location.href = url;
      });
  }

  [].forEach.call(tree.querySelectorAll('a'), function (a) {
    a.addEventListener('click', function (e) {
      if (e.metaKey || e.ctrlKey || e.shiftKey || e.button === 1) return;
      e.preventDefault();
      lockSpy(900);
      /* 小节点击立即切换高亮，不等 fetch 完成 */
      if (a.classList.contains('tree-subitem')) {
        [].forEach.call(tree.querySelectorAll('.tree-subitem'), function (s) {
          s.classList.toggle('active', s === a);
        });
      }
      swap(a.href, true);
    });
  });

  window.addEventListener('popstate', function () {
    swap(location.pathname + location.search + location.hash, false);
  });

  /* ---------- 目录快捷搜索 ---------- */
  function restoreOpenState() {
    [].forEach.call(tree.querySelectorAll('.tree-node'), function (n) {
      n.classList.remove('hide', 'search-hit');
      [].forEach.call(n.querySelectorAll('.tree-subitem'), function (s) {
        s.classList.remove('hide', 'search-hit');
      });
    });
    [].forEach.call(tree.querySelectorAll('.tree-group'), function (g) {
      g.classList.remove('hide');
    });
    [].forEach.call(tree.querySelectorAll('.tree-zone'), function (z) {
      z.classList.remove('hide');
    });
    [].forEach.call(tree.querySelectorAll('.tree-link'), function (a) {
      a.classList.remove('hide');
    });
    markActive(location.pathname, location.hash);
  }

  function applyFilter(q) {
    q = (q || '').trim().toLowerCase();
    if (!q) { restoreOpenState(); return; }
    var KEEP = { '总览': 1, '章节表': 1, '关于': 1 };

    [].forEach.call(tree.querySelectorAll('.tree-node'), function (node) {
      var item = node.querySelector('.tree-item');
      var chapHit = item.textContent.toLowerCase().indexOf(q) >= 0;
      var subHit = 0;
      [].forEach.call(node.querySelectorAll('.tree-subitem'), function (s) {
        var hit = s.textContent.toLowerCase().indexOf(q) >= 0;
        s.classList.toggle('hide', !(hit || chapHit));
        s.classList.toggle('search-hit', hit);
        if (hit) subHit++;
      });
      var visible = chapHit || subHit > 0;
      node.classList.toggle('hide', !visible);
      node.classList.toggle('search-hit', chapHit);
      if (visible) {
        node.classList.add('open');
        var caret = node.querySelector('.tree-caret');
        if (caret) caret.setAttribute('aria-expanded', 'true');
      }
    });

    [].forEach.call(tree.querySelectorAll('.tree-group'), function (g) {
      var any = g.querySelector('.tree-node:not(.hide)');
      g.classList.toggle('hide', !any);
      if (any) g.setAttribute('open', '');
    });

    /* 分区头跟随内容：本分区全空时连标题一起收起，
       否则会只留一个「导读」小标题下面一片空白。 */
    [].forEach.call(tree.querySelectorAll('.tree-zone'), function (z) {
      var anyGroup = z.querySelector('.tree-group:not(.hide)');
      var anyLink = z.querySelector('.tree-link:not(.hide)');
      z.classList.toggle('hide', !(anyGroup || anyLink));
    });

    [].forEach.call(tree.querySelectorAll('.tree-link'), function (a) {
      var t = a.textContent.trim();
      var hit = KEEP[t] ? false : (t.toLowerCase().indexOf(q) >= 0);
      a.classList.toggle('hide', !hit);
    });
  }

  if (searchEl) {
    var timer = null;
    searchEl.addEventListener('input', function () {
      clearTimeout(timer);
      var v = searchEl.value;
      timer = setTimeout(function () { applyFilter(v); }, 60);
    });
    searchEl.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') {
        searchEl.value = '';
        applyFilter('');
      }
      if (e.key === 'Enter') {
        var first = tree.querySelector('.tree-node.search-hit .tree-item, .tree-subitem.search-hit');
        if (first) { e.preventDefault(); swap(first.href, true); }
      }
    });
    if (clearEl) {
      clearEl.addEventListener('click', function () {
        searchEl.value = '';
        applyFilter('');
        searchEl.focus();
      });
    }
  }

  /* ---------- 代码块复制按钮（按需生成，随内容切换自动补齐） ---------- */
  function decorateCode() {
    [].forEach.call(pane.querySelectorAll('pre'), function (pre) {
      if (pre.closest('.mermaid-box') || pre.classList.contains('mermaid-fallback')) return;
      if (pre.dataset.copyReady) return;
      pre.dataset.copyReady = '1';
      pre.classList.add('has-copy');
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'code-copy';
      btn.textContent = '复制';
      btn.addEventListener('click', function () {
        var code = pre.querySelector('code');
        var text = (code || pre).textContent.replace(/\n*$/, '\n');
        function done(ok) {
          btn.textContent = ok ? '已复制' : '复制失败';
          btn.classList.toggle('done', ok);
          setTimeout(function () { btn.textContent = '复制'; btn.classList.remove('done'); }, 1600);
        }
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text).then(function () { done(true); }, function () { done(false); });
        } else {
          var ta = document.createElement('textarea');
          ta.value = text;
          ta.style.position = 'fixed';
          ta.style.opacity = '0';
          document.body.appendChild(ta);
          ta.select();
          var ok = false;
          try { ok = document.execCommand('copy'); } catch (e) {}
          document.body.removeChild(ta);
          done(ok);
        }
      });
      pre.appendChild(btn);
    });
  }

  decorateCode();
  if (window.MutationObserver) {
    new MutationObserver(decorateCode).observe(pane, { childList: true, subtree: true });
  }

  bindNav();
  markActive(location.pathname, location.hash);
  queueSpy();
  if (location.hash) {
    /* 浏览器自带的锚点定位在长页面里偶尔会落到空白处，这里再按 id 精确对齐一次 */
    setTimeout(function () {
      scrollToHash(location.hash);
      markActive(location.pathname, location.hash);
    }, 80);
  }
})();
