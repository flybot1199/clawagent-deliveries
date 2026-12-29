(function () {
  'use strict';

  var state = { items: [], filter: 'all', menuOpen: false };

  var grid = document.getElementById('grid');
  var itemCount = document.getElementById('itemCount');
  var emptyState = document.getElementById('emptyState');
  var toast = document.getElementById('toast');
  var menuRoot = document.getElementById('menuRoot');
  var menuToggle = document.getElementById('menuToggle');
  var menuList = document.getElementById('menuList');

  var CATEGORY_LABELS = {
    compute: '计算函数',
    gateway: 'API 网关',
    storage: '存储触发器',
  };

  var toastTimer = null;

  function showToast(message, stateName) {
    toast.textContent = message;
    toast.dataset.state = stateName || 'info';
    toast.classList.add('show');
    if (toastTimer) {
      clearTimeout(toastTimer);
    }
    toastTimer = setTimeout(function () {
      toast.classList.remove('show');
    }, 2400);
  }

  function setMenuOpen(open) {
    state.menuOpen = Boolean(open);
    menuToggle.setAttribute('aria-expanded', state.menuOpen ? 'true' : 'false');
    menuList.hidden = !state.menuOpen;
    menuRoot.dataset.open = state.menuOpen ? 'true' : 'false';
  }

  // 桌面端悬停展开菜单
  menuRoot.addEventListener('pointerenter', function (event) {
    if (event.pointerType === 'mouse') {
      setMenuOpen(true);
    }
  });

  menuRoot.addEventListener('pointerleave', function (event) {
    if (event.pointerType === 'mouse') {
      setMenuOpen(false);
    }
  });

  menuList.addEventListener('click', function (event) {
    var button = event.target.closest('button[data-filter]');
    if (!button) {
      return;
    }
    state.filter = button.dataset.filter;
    setMenuOpen(false);
    render();
  });

  function escapeHtml(value) {
    return String(value)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function render() {
    var visible = state.items.filter(function (item) {
      return state.filter === 'all' || item.category === state.filter;
    });

    itemCount.textContent = String(visible.length);
    emptyState.hidden = visible.length !== 0;

    grid.innerHTML = visible
      .map(function (item) {
        var categoryLabel = CATEGORY_LABELS[item.category] || item.category;
        return (
          '<article class="card" data-item-id="' + escapeHtml(item.id) + '">' +
            '<div class="card-head">' +
              '<h2 class="card-title">' + escapeHtml(item.name) + '</h2>' +
              '<span class="badge">' + escapeHtml(categoryLabel) + '</span>' +
            '</div>' +
            '<p class="card-desc">' + escapeHtml(item.description) + '</p>' +
            '<dl class="meta">' +
              '<div><dt>运行时</dt><dd>' + escapeHtml(item.runtime) + '</dd></div>' +
              '<div><dt>区域</dt><dd>' + escapeHtml(item.region) + '</dd></div>' +
              '<div><dt>内存</dt><dd>' + escapeHtml(item.memoryMb) + ' MB</dd></div>' +
            '</dl>' +
            '<div class="endpoint-row">' +
              '<code class="endpoint">' + escapeHtml(item.endpoint) + '</code>' +
              '<button class="copy-btn" type="button" data-copy="' + escapeHtml(item.id) + '" ' +
                'aria-label="复制接口地址">复制</button>' +
            '</div>' +
          '</article>'
        );
      })
      .join('');
  }

  async function copyText(text) {
    await navigator.clipboard.writeText(text);
    showToast('已复制：' + text, 'copied');
  }

  grid.addEventListener('click', async function (event) {
    var button = event.target.closest('button[data-copy]');
    if (!button) {
      return;
    }
    var item = state.items.find(function (entry) {
      return entry.id === button.dataset.copy;
    });
    if (!item) {
      return;
    }
    await copyText(item.endpoint);
  });

  async function loadItems() {
    try {
      var response = await fetch('/api/items', {
        headers: { Accept: 'application/json' },
      });
      if (!response.ok) {
        throw new Error('HTTP ' + response.status);
      }
      var data = await response.json();
      state.items = Array.isArray(data.items) ? data.items : [];
      render();
    } catch (error) {
      showToast('加载失败：' + error.message, 'error');
    }
  }

  loadItems();
})();
