(function () {
  var pane = document.getElementById('pane');
  if (!pane) return;

  function markActive(path) {
    var isRoot = !path || /\/$/.test(path);
    [].forEach.call(document.querySelectorAll('.tree a'), function (a) {
      var hit = isRoot ? /\/$/.test(a.pathname) : a.pathname === path;
      a.classList.toggle('active', hit);
    });
  }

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
    return fetch(url, { cache: 'force-cache' })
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
        if (push) history.pushState({ url: url }, '', url);
        markActive(new URL(url, location.href).pathname);
        window.scrollTo(0, 0);
        bindNav();
      })
      .catch(function () {
        location.href = url;
      });
  }

  [].forEach.call(document.querySelectorAll('.tree a'), function (a) {
    a.addEventListener('click', function (e) {
      if (e.metaKey || e.ctrlKey || e.shiftKey || e.button === 1) return;
      e.preventDefault();
      swap(a.href, true);
    });
  });

  window.addEventListener('popstate', function () {
    swap(location.pathname + location.search, false);
  });

  bindNav();
  markActive(location.pathname);
})();
