/*
 * Теплий Сезон — клієнтська логіка статичної копії сайту для GitHub Pages.
 *
 * Flask-версія виконує ці дії на сервері (SQLite + сесії). Тут той самий
 * інтерфейс працює автономно: каталог фільтрується у браузері, обране
 * зберігається у localStorage, а оформлення замовлення / відгук —
 * демонстраційна імітація без звернення до бекенду.
 */
(function () {
  'use strict';

  var BASE = window.SITE_BASE || '';
  var PAGE = window.SITE_PAGE || '';
  var DATA = window.SITE_DATA || { products: [], coupons: {}, orders: [] };
  var PRODUCTS = DATA.products || [];
  var COUPONS = DATA.coupons || {};
  var SEED_ORDERS = DATA.orders || [];
  var PRODUCT_BY_ID = {};
  PRODUCTS.forEach(function (p) { PRODUCT_BY_ID[p.id] = p; });

  var LS_WISHLIST = 'teplyi_wishlist_v1';
  var LS_ORDERS = 'teplyi_orders_v1';
  var SHOP_PER_PAGE = 12;
  var SORT_LABELS = {
    newest: 'спочатку новинки',
    price_asc: 'від дешевших',
    price_desc: 'від дорожчих',
    name_asc: 'за назвою',
    stock_desc: 'за наявністю'
  };
  var VALID_SORTS = Object.keys(SORT_LABELS);

  /* ------------------------------------------------------------------ */
  /* Допоміжні функції                                                   */
  /* ------------------------------------------------------------------ */

  function readLS(key, fallback) {
    try {
      var raw = localStorage.getItem(key);
      return raw ? JSON.parse(raw) : fallback;
    } catch (e) {
      return fallback;
    }
  }

  function writeLS(key, value) {
    try {
      localStorage.setItem(key, JSON.stringify(value));
    } catch (e) { /* приватний режим або file:// — просто не зберігаємо */ }
  }

  function esc(value) {
    return String(value == null ? '' : value).replace(/[&<>"']/g, function (ch) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch];
    });
  }

  function pad2(n) { return (n < 10 ? '0' : '') + n; }

  function timestampNow() {
    var d = new Date();
    return d.getFullYear() + '-' + pad2(d.getMonth() + 1) + '-' + pad2(d.getDate()) +
      ' ' + pad2(d.getHours()) + ':' + pad2(d.getMinutes()) + ':' + pad2(d.getSeconds());
  }

  function showFlash(message, category) {
    var area = document.getElementById('flash-area');
    if (!area) return;
    var cls = 'p-4 mb-4 rounded-lg shadow-sm text-sm font-medium ';
    if (category === 'success') cls += 'bg-green-100 text-green-800 border-l-4 border-green-500';
    else if (category === 'error') cls += 'bg-red-100 text-red-800 border-l-4 border-red-500';
    else if (category === 'warning') cls += 'bg-amber-100 text-amber-800 border-l-4 border-amber-500';
    else cls += 'bg-blue-100 text-blue-800 border-l-4 border-blue-500';
    var div = document.createElement('div');
    div.setAttribute('role', 'status');
    div.className = cls;
    div.textContent = message;
    area.appendChild(div);
    setTimeout(function () {
      if (div.parentNode) div.parentNode.removeChild(div);
    }, 6000);
  }

  function showAdminFlash(message, category) {
    var main = document.querySelector('main.flex-grow') || document.querySelector('main');
    if (!main) return;
    var cls = 'p-4 mb-6 rounded-lg text-sm font-medium ';
    if (category === 'success') cls += 'bg-green-100 text-green-800 border-l-4 border-green-500';
    else if (category === 'error') cls += 'bg-red-100 text-red-800 border-l-4 border-red-500';
    else if (category === 'warning') cls += 'bg-amber-100 text-amber-800 border-l-4 border-amber-500';
    else cls += 'bg-blue-100 text-blue-800 border-l-4 border-blue-500';
    var div = document.createElement('div');
    div.setAttribute('role', 'status');
    div.className = cls;
    div.textContent = message;
    main.insertBefore(div, main.firstChild);
    setTimeout(function () {
      if (div.parentNode) div.parentNode.removeChild(div);
    }, 7000);
  }

  /* ------------------------------------------------------------------ */
  /* Обране (localStorage)                                               */
  /* ------------------------------------------------------------------ */

  function getWishlist() {
    var raw = readLS(LS_WISHLIST, []);
    if (!Array.isArray(raw)) return [];
    var ids = [];
    raw.forEach(function (value) {
      var id = Number(value);
      if (PRODUCT_BY_ID[id] && ids.indexOf(id) === -1) ids.push(id);
    });
    return ids;
  }

  function saveWishlist(ids) {
    writeLS(LS_WISHLIST, ids);
  }

  function wishlistFormHtml(p, liked, compact) {
    var label = liked ? 'Прибрати з обраного' : 'Додати в обране';
    var cls = 'flex items-center justify-center gap-1.5 rounded-lg font-semibold transition cursor-pointer ';
    if (compact) {
      cls += 'h-9 w-9 bg-white/90 hover:bg-white shadow-sm text-lg ' + (liked ? 'text-rose-600' : 'text-gray-600');
    } else {
      cls += 'px-4 py-2 text-xs border ' + (liked
        ? 'text-rose-600 bg-rose-50 border-rose-200 hover:bg-rose-100'
        : 'text-gray-600 bg-white border-gray-200 hover:bg-gray-50');
    }
    var inner = '<span aria-hidden="true">' + (liked ? '♥' : '♡') + '</span>' +
      (compact ? '' : '<span>' + (liked ? 'В обраному' : 'В обране') + '</span>');
    return '<form method="POST" action="' + BASE + 'wishlist/index.html?toggle=' + p.id + '" data-wishlist-toggle="' + p.id + '">' +
      '<button type="submit" title="' + label + '" aria-label="' + label + '" class="' + cls + '">' + inner + '</button></form>';
  }

  function syncWishlistUI() {
    var ids = getWishlist();

    document.querySelectorAll('form[data-wishlist-toggle]').forEach(function (form) {
      var id = parseInt(form.getAttribute('data-wishlist-toggle'), 10);
      var p = PRODUCT_BY_ID[id];
      if (!p) return;
      var btn = form.querySelector('button');
      var compact = btn ? btn.classList.contains('h-9') : true;
      var holder = document.createElement('div');
      holder.innerHTML = wishlistFormHtml(p, ids.indexOf(id) !== -1, compact);
      form.innerHTML = holder.firstChild.innerHTML;
    });

    document.querySelectorAll('.js-wish-badge').forEach(function (badge) {
      if (badge.parentNode) badge.parentNode.removeChild(badge);
    });
    if (!ids.length) return;

    document.querySelectorAll('a[href$="wishlist/index.html"]').forEach(function (link) {
      var scope = link.closest('#mobile-menu') ? 'mobile' : (link.closest('nav') ? 'desktop' : null);
      if (!scope) return;
      var badge = document.createElement('span');
      badge.className = 'js-wish-badge ' + (scope === 'mobile'
        ? 'ml-1 bg-rose-500 text-white text-xs font-bold px-2 py-0.5 rounded-full'
        : 'absolute -top-2 -right-4 bg-rose-500 text-white text-[10px] font-bold min-w-[18px] h-[18px] px-1 rounded-full flex items-center justify-center');
      badge.textContent = String(ids.length);
      link.appendChild(badge);
    });
  }

  function toggleWishlist(id) {
    var p = PRODUCT_BY_ID[id];
    if (!p) return;
    var ids = getWishlist();
    var idx = ids.indexOf(id);
    var added;
    if (idx === -1) {
      ids.push(id);
      added = true;
    } else {
      ids.splice(idx, 1);
      added = false;
    }
    saveWishlist(ids);
    showFlash('«' + p.name + '» ' + (added ? 'додано до обраного.' : 'прибрано з обраного.'), 'success');
    if (PAGE === 'wishlist') renderWishlistPage();
    else syncWishlistUI();
  }

  function clearWishlist() {
    saveWishlist([]);
    showFlash('Список обраного очищено.', 'success');
    if (PAGE === 'wishlist') renderWishlistPage();
    else syncWishlistUI();
  }

  /* ------------------------------------------------------------------ */
  /* Картки товарів                                                      */
  /* ------------------------------------------------------------------ */

  function stockBadge(p) {
    return '<span class="inline-flex items-center gap-1 text-[11px] font-bold px-2 py-1 rounded-full ' +
      esc(p.stock_classes) + '"><span class="w-1.5 h-1.5 rounded-full bg-current"></span>' +
      esc(p.stock_label) + '</span>';
  }

  function productCard(p, liked) {
    var icon = p.icon || '🧣';
    var media = p.has_image
      ? '<img src="' + BASE + esc(p.image) + '" alt="' + esc(p.name) +
        '" loading="lazy" decoding="async" class="w-full h-full object-cover transition duration-300 group-hover:scale-105">'
      : '<div class="w-full h-full bg-gradient-to-br ' + esc(p.gradient) +
        ' flex items-center justify-center text-6xl">' + icon + '</div>';
    var overlay = p.stock <= 0
      ? '<span class="absolute inset-0 bg-gray-900/55 flex items-center justify-center"><span class="bg-white text-gray-900 text-xs font-bold px-3 py-1.5 rounded-full">Немає в наявності</span></span>'
      : '';
    var description = p.description ? p.description : "Опис товару незабаром з'явиться.";
    var href = BASE + 'product/' + p.id + '/index.html';
    return '<article class="group bg-white rounded-2xl shadow-sm hover:shadow-xl transition duration-200 border border-gray-100 overflow-hidden flex flex-col">' +
      '<div class="relative">' +
        '<a href="' + href + '" class="block"><div class="relative w-full aspect-[4/3] overflow-hidden bg-gray-100 ">' +
          media +
          '<span class="absolute top-3 left-3 bg-white/90 backdrop-blur-sm text-gray-800 px-2.5 py-1 rounded-full text-[11px] font-semibold shadow-sm">' +
            icon + ' ' + esc(p.category) + '</span>' + overlay +
        '</div></a>' +
        '<div class="absolute top-3 right-3">' + wishlistFormHtml(p, liked, true) + '</div>' +
      '</div>' +
      '<div class="p-5 flex flex-col flex-grow">' +
        '<div class="flex items-start justify-between gap-2 mb-2"><h2 class="font-bold text-gray-900 text-base leading-snug">' +
          '<a href="' + href + '" class="hover:text-blue-700 transition">' + esc(p.name) + '</a></h2></div>' +
        '<p class="text-gray-600 text-xs mb-3 line-clamp-2 flex-grow">' + esc(description) + '</p>' +
        '<div class="mb-3">' + stockBadge(p) + '</div>' +
        '<div class="flex items-center justify-between pt-3 border-t border-gray-100 mt-auto">' +
          '<div><span class="text-[10px] text-gray-600 block uppercase tracking-wide">Ціна</span>' +
          '<span class="text-lg font-extrabold text-gray-900">' + Number(p.price).toFixed(2) +
          ' <span class="text-xs font-normal text-gray-600">грн</span></span></div>' +
          '<a href="' + href + '" class="bg-blue-600 hover:bg-blue-700 text-white font-semibold px-4 py-2 rounded-lg text-xs transition shadow-sm">Деталі</a>' +
        '</div>' +
      '</div>' +
    '</article>';
  }

  /* ------------------------------------------------------------------ */
  /* Сторінка «Моє обране»                                               */
  /* ------------------------------------------------------------------ */

  function renderWishlistPage() {
    var main = document.querySelector('main');
    if (!main) return;
    var ids = getWishlist();
    var items = [];
    ids.forEach(function (id) { if (PRODUCT_BY_ID[id]) items.push(PRODUCT_BY_ID[id]); });

    var header = '<div class="mb-6 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">' +
      '<div>' +
        '<nav class="text-xs text-gray-600 mb-2" aria-label="Хлібні крихти">' +
          '<a href="' + BASE + 'index.html" class="hover:text-blue-600">Головна</a> ' +
          '<span class="mx-1">/</span> ' +
          '<span class="text-gray-600 font-medium">Обране</span>' +
        '</nav>' +
        '<h1 class="text-3xl font-extrabold text-gray-900">♥ Моє обране</h1>' +
        '<p class="text-gray-600 text-sm mt-1">Товари, які ви зберегли. Список зберігається у вашій сесії.</p>' +
      '</div>' +
      (items.length
        ? '<form method="POST" action="' + BASE + 'wishlist/index.html?clear=1" data-wishlist-clear="1">' +
            '<button type="submit" class="text-sm bg-gray-100 hover:bg-red-50 hover:text-red-600 text-gray-600 font-semibold px-4 py-2 rounded-xl transition">Очистити список</button>' +
          '</form>'
        : '') +
    '</div>';

    var body;
    if (items.length) {
      body = '<div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">' +
        items.map(function (p) { return productCard(p, true); }).join('') +
        '</div>';
    } else {
      body = '<div class="bg-white rounded-2xl p-12 text-center border border-gray-100">' +
        '<div class="text-6xl mb-4" aria-hidden="true">♡</div>' +
        '<h2 class="text-lg font-bold text-gray-800 mb-1">Список обраного порожній</h2>' +
        '<p class="text-gray-600 text-sm mb-5">Натискайте на сердечко біля товару в каталозі, щоб зберегти його тут.</p>' +
        '<a href="' + BASE + 'shop/index.html" class="inline-block bg-blue-600 hover:bg-blue-700 text-white px-6 py-3 rounded-xl text-sm font-semibold transition">Перейти до каталогу</a>' +
      '</div>';
    }

    main.innerHTML = header + body;
    syncWishlistUI();
  }

  /* ------------------------------------------------------------------ */
  /* Каталог: пошук, фільтри, сортування, пагінація (у браузері)         */
  /* ------------------------------------------------------------------ */

  function shopQueryParam(href, name) {
    var idx = String(href || '').indexOf('?');
    if (idx === -1) return null;
    var qs = String(href).slice(idx + 1);
    var hash = qs.indexOf('#');
    if (hash !== -1) qs = qs.slice(0, hash);
    try {
      return new URLSearchParams(qs).get(name);
    } catch (e) {
      return null;
    }
  }

  function readShopState() {
    var q = new URLSearchParams(window.location.search);
    var category = (q.get('category') || 'all').trim() || 'all';
    var search = (q.get('search') || '').trim();
    var sort = q.get('sort') || 'newest';
    if (VALID_SORTS.indexOf(sort) === -1) sort = 'newest';
    var page = parseInt(q.get('page') || '1', 10);
    if (!(page >= 1)) page = 1;
    return {
      category: category,
      search: search,
      sort: sort,
      in_stock: q.get('in_stock') === '1' ? '1' : '',
      page: page
    };
  }

  function shopFiltered(state) {
    var needle = state.search.toLowerCase();
    var list = PRODUCTS.filter(function (p) {
      if (state.category !== 'all' && p.category !== state.category) return false;
      if (state.in_stock === '1' && !(p.stock > 0)) return false;
      if (needle) {
        var haystack = (String(p.name) + ' ' + String(p.description || '')).toLowerCase();
        if (haystack.indexOf(needle) === -1) return false;
      }
      return true;
    });
    var comparators = {
      newest: function (a, b) { return b.id - a.id; },
      price_asc: function (a, b) { return (a.price - b.price) || (b.id - a.id); },
      price_desc: function (a, b) { return (b.price - a.price) || (b.id - a.id); },
      name_asc: function (a, b) { return a.name < b.name ? -1 : (a.name > b.name ? 1 : 0); },
      stock_desc: function (a, b) { return (b.stock - a.stock) || (b.id - a.id); }
    };
    var cmp = comparators[state.sort] || comparators.newest;
    return list.slice().sort(cmp);
  }

  function initShop() {
    var main = document.querySelector('main');
    if (!main) return;
    var grid = document.getElementById('shop-grid');
    var paginationEl = document.getElementById('shop-pagination');
    var summaryEl = document.getElementById('shop-summary');
    var form = main.querySelector('form');
    var searchInput = document.getElementById('search');
    var categorySelect = document.getElementById('category');
    var sortSelect = document.getElementById('sort');
    var inStockInput = form ? form.querySelector('input[name="in_stock"]') : null;
    var resetLink = form ? form.querySelector('a[title="Скинути фільтри"]') : null;
    var chipWrap = main.querySelector('div.flex.flex-wrap.gap-2.mb-5');
    var chips = chipWrap ? Array.prototype.slice.call(chipWrap.children).filter(function (el) {
      return el.tagName === 'A';
    }) : [];
    chips.forEach(function (chip) {
      chip._shopCategory = shopQueryParam(chip.getAttribute('href'), 'category') || 'all';
    });

    var emptyEl = null;
    function getEmptyEl() {
      if (!emptyEl) {
        emptyEl = document.createElement('div');
        emptyEl.id = 'shop-empty';
        emptyEl.className = 'hidden';
        if (grid && grid.parentNode) grid.parentNode.insertBefore(emptyEl, grid.nextSibling);
      }
      return emptyEl;
    }

    var state = readShopState();
    if (!grid || !paginationEl) return;

    function applyStateToControls() {
      if (searchInput) searchInput.value = state.search;
      if (categorySelect) {
        categorySelect.value = state.category;
        if (categorySelect.value !== state.category) categorySelect.value = 'all';
      }
      if (sortSelect) sortSelect.value = state.sort;
      if (inStockInput) inStockInput.checked = state.in_stock === '1';
    }

    function updateChips() {
      chips.forEach(function (chip) {
        var cat = chip._shopCategory || 'all';
        var active = cat === state.category;
        var extra = cat !== 'all' ? ' flex items-center gap-1.5' : '';
        chip.className = 'px-3 py-1.5 rounded-full text-xs font-semibold border transition' + extra + ' ' +
          (active ? 'bg-blue-600 border-blue-600 text-white' : 'bg-white border-gray-200 text-gray-600 hover:border-blue-300 hover:text-blue-700');
        if (cat !== 'all') {
          var spans = chip.querySelectorAll('span');
          if (spans.length > 1) {
            spans[spans.length - 1].className = active ? 'text-blue-100' : 'text-gray-600';
          }
        }
      });
    }

    function pageHref(page) {
      var params = new URLSearchParams();
      params.set('page', String(page));
      params.set('category', state.category);
      if (state.search) params.set('search', state.search);
      params.set('sort', state.sort);
      if (state.in_stock === '1') params.set('in_stock', '1');
      return BASE + 'shop/index.html?' + params.toString();
    }

    function renderPagination(totalPages, totalItems, shownCount) {
      if (totalPages <= 1) {
        paginationEl.innerHTML = '';
        return;
      }
      var prevCls = state.page > 1
        ? 'px-3 py-2 text-sm rounded-lg border bg-white border-gray-200 text-gray-700 hover:bg-gray-50'
        : 'px-3 py-2 text-sm rounded-lg border bg-gray-100 border-gray-100 text-gray-300 pointer-events-none';
      var nextCls = state.page < totalPages
        ? 'px-3 py-2 text-sm rounded-lg border bg-white border-gray-200 text-gray-700 hover:bg-gray-50'
        : 'px-3 py-2 text-sm rounded-lg border bg-gray-100 border-gray-100 text-gray-300 pointer-events-none';
      var html = '<nav class="mt-10 flex flex-col sm:flex-row items-center justify-between gap-4" aria-label="Пагінація каталогу">' +
        '<p class="text-xs text-gray-600">Сторінка ' + state.page + ' з ' + totalPages +
        ' · показано ' + shownCount + ' із ' + totalItems + '</p>' +
        '<div class="flex items-center gap-1.5">';
      html += state.page > 1
        ? '<a href="' + esc(pageHref(state.page - 1)) + '" data-shop-page="' + (state.page - 1) + '" class="' + prevCls + '">&larr; Назад</a>'
        : '<a href="' + esc(pageHref(1)) + '" class="' + prevCls + '" aria-disabled="true" tabindex="-1">&larr; Назад</a>';
      for (var p = 1; p <= totalPages; p++) {
        var active = p === state.page;
        html += '<a href="' + esc(pageHref(p)) + '"' + (active ? '' : ' data-shop-page="' + p + '"') +
          ' class="w-9 h-9 flex items-center justify-center text-sm rounded-lg border font-semibold ' +
          (active ? 'bg-blue-600 border-blue-600 text-white' : 'bg-white border-gray-200 text-gray-700 hover:bg-gray-50') + '"' +
          (active ? ' aria-current="page"' : '') + '>' + p + '</a>';
      }
      html += state.page < totalPages
        ? '<a href="' + esc(pageHref(state.page + 1)) + '" data-shop-page="' + (state.page + 1) + '" class="' + nextCls + '">Далі &rarr;</a>'
        : '<a href="' + esc(pageHref(totalPages)) + '" class="' + nextCls + '" aria-disabled="true" tabindex="-1">Далі &rarr;</a>';
      html += '</div></nav>';
      paginationEl.innerHTML = html;
    }

    function renderShop() {
      var filtered = shopFiltered(state);
      var totalItems = filtered.length;
      var totalPages = Math.max(1, Math.ceil(totalItems / SHOP_PER_PAGE));
      if (state.page > totalPages) state.page = totalPages;
      if (state.page < 1) state.page = 1;
      var start = (state.page - 1) * SHOP_PER_PAGE;
      var items = filtered.slice(start, start + SHOP_PER_PAGE);
      var liked = getWishlist();

      var empty = getEmptyEl();
      if (items.length) {
        if (empty) empty.classList.add('hidden');
        grid.classList.remove('hidden');
        grid.innerHTML = items.map(function (p) {
          return productCard(p, liked.indexOf(p.id) !== -1);
        }).join('');
        renderPagination(totalPages, totalItems, items.length);
      } else {
        grid.innerHTML = '';
        grid.classList.add('hidden');
        paginationEl.innerHTML = '';
        if (empty) {
          empty.innerHTML = '<div class="bg-white rounded-2xl p-12 text-center border border-gray-100">' +
            '<div class="text-5xl mb-3" aria-hidden="true">🔍</div>' +
            '<h3 class="text-lg font-bold text-gray-800 mb-1">Товарів не знайдено</h3>' +
            '<p class="text-gray-600 text-sm mb-4">Спробуйте змінити критерії пошуку, зняти фільтр наявності або обрати іншу категорію.</p>' +
            '<a href="' + BASE + 'shop/index.html" class="inline-block bg-blue-600 hover:bg-blue-700 text-white px-5 py-2.5 rounded-lg text-sm font-medium transition">Показати всі товари</a>' +
          '</div>';
          empty.classList.remove('hidden');
        }
      }

      if (summaryEl) {
        var label = SORT_LABELS[state.sort] || SORT_LABELS.newest;
        summaryEl.innerHTML = (state.search
          ? 'Результати за запитом «' + esc(state.search) + '»: <strong>' + totalItems + '</strong>'
          : 'Знайдено товарів: <strong>' + totalItems + '</strong>') +
          ' · сортування: ' + esc(label);
      }
    }

    function syncShopUrl() {
      var params = new URLSearchParams();
      if (state.category !== 'all') params.set('category', state.category);
      if (state.search) params.set('search', state.search);
      if (state.sort !== 'newest') params.set('sort', state.sort);
      if (state.in_stock === '1') params.set('in_stock', '1');
      if (state.page > 1) params.set('page', String(state.page));
      var qs = params.toString();
      try {
        history.replaceState(null, '', window.location.pathname + (qs ? '?' + qs : ''));
      } catch (e) { /* file:// — не критично */ }
    }

    function afterShopChange() {
      applyStateToControls();
      updateChips();
      renderShop();
      syncShopUrl();
    }

    if (form) {
      form.addEventListener('submit', function (e) {
        e.preventDefault();
        state.search = searchInput ? searchInput.value.trim() : '';
        state.category = categorySelect ? categorySelect.value : 'all';
        state.sort = sortSelect ? sortSelect.value : 'newest';
        state.in_stock = inStockInput && inStockInput.checked ? '1' : '';
        state.page = 1;
        afterShopChange();
      });
    }
    if (categorySelect) {
      categorySelect.addEventListener('change', function () {
        state.category = categorySelect.value || 'all';
        state.page = 1;
        afterShopChange();
      });
    }
    if (sortSelect) {
      sortSelect.addEventListener('change', function () {
        state.sort = VALID_SORTS.indexOf(sortSelect.value) !== -1 ? sortSelect.value : 'newest';
        state.page = 1;
        afterShopChange();
      });
    }
    if (inStockInput) {
      inStockInput.addEventListener('change', function () {
        state.in_stock = inStockInput.checked ? '1' : '';
        state.page = 1;
        afterShopChange();
      });
    }
    if (resetLink) {
      resetLink.addEventListener('click', function (e) {
        e.preventDefault();
        state = { category: 'all', search: '', sort: 'newest', in_stock: '', page: 1 };
        afterShopChange();
      });
    }
    if (chipWrap) {
      chipWrap.addEventListener('click', function (e) {
        var chip = e.target.closest('a');
        if (!chip || chips.indexOf(chip) === -1) return;
        e.preventDefault();
        state.category = chip._shopCategory || 'all';
        state.page = 1;
        afterShopChange();
      });
    }
    paginationEl.addEventListener('click', function (e) {
      var link = e.target.closest('a[data-shop-page]');
      if (!link) return;
      e.preventDefault();
      var next = parseInt(link.getAttribute('data-shop-page'), 10);
      if (next >= 1) {
        state.page = next;
        afterShopChange();
        if (grid && grid.scrollIntoView) {
          try { grid.scrollIntoView({ behavior: 'smooth', block: 'start' }); } catch (err) { grid.scrollIntoView(); }
        }
      }
    });

    afterShopChange();
  }

  /* ------------------------------------------------------------------ */
  /* Замовлення: демонстраційне оформлення + сторінка успіху             */
  /* ------------------------------------------------------------------ */

  function getLocalOrders() {
    var raw = readLS(LS_ORDERS, []);
    return Array.isArray(raw) ? raw.filter(function (o) { return o && typeof o === 'object'; }) : [];
  }

  function allOrders() {
    return SEED_ORDERS.concat(getLocalOrders());
  }

  function nextOrderId() {
    var maxId = 0;
    allOrders().forEach(function (o) {
      var id = parseInt(o.id, 10);
      if (id > maxId) maxId = id;
    });
    return maxId + 1;
  }

  function handleOrderSubmit(form) {
    var productId = parseInt(form.getAttribute('data-order-form'), 10);
    var p = PRODUCT_BY_ID[productId];
    if (!p) return;
    var nameInput = form.querySelector('[name="customer_name"]');
    var phoneInput = form.querySelector('[name="customer_phone"]');
    var addressInput = form.querySelector('[name="customer_address"]');
    var qtyInput = form.querySelector('[name="quantity"]');
    var couponInput = form.querySelector('[name="coupon_code"]');

    var name = nameInput ? nameInput.value.trim() : '';
    var phone = phoneInput ? phoneInput.value.trim() : '';
    var address = addressInput ? addressInput.value.trim() : '';
    var qtyRaw = qtyInput ? parseInt(qtyInput.value, 10) : 1;
    var qty = isNaN(qtyRaw) ? 1 : Math.max(1, qtyRaw);
    var coupon = couponInput ? couponInput.value.trim().toUpperCase() : '';

    if (!name || !phone || !address) {
      showFlash("Будь ласка, заповніть усі обов'язкові поля (ПІБ, телефон, адреса доставки).", 'error');
      return;
    }
    if (qty > p.stock) {
      showFlash('Недостатньо товару «' + p.name + '» на складі (доступно ' + p.stock + ' шт.).', 'error');
      return;
    }

    var appliedCoupon = null;
    var percent = 0;
    if (coupon) {
      if (Object.prototype.hasOwnProperty.call(COUPONS, coupon)) {
        appliedCoupon = coupon;
        percent = Number(COUPONS[coupon]) || 0;
      } else {
        showFlash('Промокод "' + coupon + '" не знайдено. Замовлення буде оформлено без знижки.', 'warning');
      }
    }

    var rawTotal = Math.round(p.price * qty * 100) / 100;
    var discountAmount = Math.round(rawTotal * percent / 100 * 100) / 100;
    var totalPrice = Math.max(0, Math.round((rawTotal - discountAmount) * 100) / 100);

    var order = {
      id: nextOrderId(),
      customer_name: name,
      customer_phone: phone,
      customer_address: address,
      status: 'Нове',
      total_price: totalPrice,
      coupon_code: appliedCoupon,
      discount_amount: discountAmount,
      created_at: timestampNow(),
      items: [{
        product_id: p.id,
        product_name: p.name,
        product_category: p.category,
        quantity: qty,
        price: p.price
      }]
    };

    var local = getLocalOrders();
    local.push(order);
    writeLS(LS_ORDERS, local);

    window.location.href = BASE + 'order/success/index.html?id=' + order.id;
  }

  function orderSuccessMarkup(order) {
    var itemsHtml = (order.items || []).map(function (item) {
      var lineTotal = Number(item.price) * Number(item.quantity);
      return '<div class="py-3 flex justify-between items-center text-sm">' +
        '<div>' +
          '<span class="font-bold text-gray-900 block">' + esc(item.product_name) + '</span>' +
          '<span class="text-xs text-gray-500">' + esc(item.product_category) + ' &bull; ' + item.quantity +
          ' шт. &times; ' + Number(item.price).toFixed(2) + ' грн</span>' +
        '</div>' +
        '<span class="font-semibold text-gray-900">' + lineTotal.toFixed(2) + ' грн</span>' +
      '</div>';
    }).join('');

    var couponHtml = order.coupon_code
      ? '<div class="flex justify-between items-center text-emerald-600 font-medium">' +
          '<span class="flex items-center gap-1"><span>🏷️</span> Промокод <strong class="uppercase font-bold">' +
          esc(order.coupon_code) + '</strong>:</span>' +
          '<span>-' + Number(order.discount_amount || 0).toFixed(2) + ' грн</span>' +
        '</div>'
      : '';

    return '<div class="max-w-2xl mx-auto py-8">' +
      '<div class="bg-white rounded-2xl shadow-sm border border-gray-100 p-8 text-center mb-6">' +
        '<div class="w-16 h-16 bg-green-100 text-green-600 rounded-full flex items-center justify-center text-3xl mx-auto mb-4">✓</div>' +
        '<h1 class="text-2xl md:text-3xl font-extrabold text-gray-900 mb-2">Дякуємо за ваше замовлення!</h1>' +
        '<p class="text-gray-600 text-sm mb-4">Замовлення <span class="font-bold text-gray-900">#' + order.id +
        '</span> успішно збережено в базі даних та передано на обробку.</p>' +
        '<span class="inline-block bg-blue-100 text-blue-800 text-xs font-bold px-3 py-1 rounded-full uppercase tracking-wider">Статус: ' +
        esc(order.status) + '</span>' +
      '</div>' +

      '<div class="bg-white rounded-2xl shadow-sm border border-gray-100 overflow-hidden mb-6">' +
        '<div class="p-6 border-b border-gray-100">' +
          '<h2 class="text-base font-bold text-gray-900 mb-4 flex items-center gap-2"><span>📋</span> Інформація про доставку</h2>' +
          '<div class="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">' +
            '<div><span class="text-xs text-gray-400 block mb-0.5">Отримувач:</span>' +
              '<span class="font-semibold text-gray-800">' + esc(order.customer_name) + '</span></div>' +
            '<div><span class="text-xs text-gray-400 block mb-0.5">Телефон:</span>' +
              '<span class="font-semibold text-gray-800">' + esc(order.customer_phone) + '</span></div>' +
            '<div class="sm:col-span-2"><span class="text-xs text-gray-400 block mb-0.5">Адреса доставки:</span>' +
              '<span class="font-medium text-gray-800">' + esc(order.customer_address) + '</span></div>' +
            '<div><span class="text-xs text-gray-400 block mb-0.5">Дата та час створення:</span>' +
              '<span class="text-gray-600">' + esc(order.created_at) + '</span></div>' +
          '</div>' +
        '</div>' +
        '<div class="p-6">' +
          '<h2 class="text-base font-bold text-gray-900 mb-4 flex items-center gap-2"><span>🧥</span> Замовлені товари (Many-to-Many)</h2>' +
          '<div class="divide-y divide-gray-100">' + itemsHtml + '</div>' +
          '<div class="border-t border-gray-200 mt-4 pt-4 space-y-2 text-sm">' + couponHtml +
            '<div class="flex justify-between items-center text-lg font-extrabold text-gray-900 pt-2 border-t border-gray-100">' +
              '<span>Разом до сплати:</span>' +
              '<span class="text-blue-600">' + Number(order.total_price).toFixed(2) + ' грн</span>' +
            '</div>' +
          '</div>' +
        '</div>' +
      '</div>' +

      '<div class="flex flex-col sm:flex-row gap-3 justify-center">' +
        '<a href="' + BASE + 'shop/index.html" class="bg-blue-600 hover:bg-blue-700 text-white font-semibold py-3 px-6 rounded-xl text-sm transition text-center shadow">Повернутися до каталогу</a>' +
        '<a href="' + BASE + 'my-orders/index.html?phone=' + encodeURIComponent(order.customer_phone) +
          '" class="bg-gray-100 hover:bg-gray-200 text-gray-700 font-semibold py-3 px-6 rounded-xl text-sm transition text-center">Відстежувати мої замовлення</a>' +
      '</div>' +
    '</div>';
  }

  function renderOrderSuccessPage() {
    var main = document.querySelector('main');
    if (!main) return;
    var params = new URLSearchParams(window.location.search);
    var id = parseInt(params.get('id') || window.SITE_ORDER_ID || '', 10);
    var order = null;
    allOrders().forEach(function (o) { if (parseInt(o.id, 10) === id) order = o; });

    if (!order) {
      document.title = 'Замовлення не знайдено - Теплий Сезон';
      main.innerHTML = '<div class="max-w-xl mx-auto bg-white rounded-2xl border border-gray-100 shadow-sm p-10 text-center my-10">' +
        '<div class="text-7xl mb-4">🧭</div>' +
        '<h1 class="text-2xl font-extrabold text-gray-900 mb-3">Замовлення не знайдено</h1>' +
        '<p class="text-gray-500 text-sm mb-6">Можливо, замовлення оформлене в іншому браузері або демонстраційні дані очищено.</p>' +
        '<div class="flex flex-col sm:flex-row gap-3 justify-center">' +
          '<a href="' + BASE + 'my-orders/index.html" class="bg-blue-600 hover:bg-blue-700 text-white font-semibold px-6 py-3 rounded-xl text-sm transition">Мої замовлення</a>' +
          '<a href="' + BASE + 'shop/index.html" class="bg-gray-100 hover:bg-gray-200 text-gray-700 font-semibold px-6 py-3 rounded-xl text-sm transition">До каталогу</a>' +
        '</div>' +
      '</div>';
      return;
    }

    document.title = 'Замовлення #' + order.id + ' оформлено - Теплий Сезон';
    main.innerHTML = orderSuccessMarkup(order);
  }

  /* ------------------------------------------------------------------ */
  /* Сторінка «Мої замовлення»                                           */
  /* ------------------------------------------------------------------ */

  function myOrderCard(o) {
    var statusCls = o.status === 'Нове' ? 'bg-blue-100 text-blue-700'
      : o.status === 'В обробці' ? 'bg-amber-100 text-amber-700'
      : o.status === 'Відправлено' ? 'bg-indigo-100 text-indigo-700'
      : o.status === 'Доставлено' ? 'bg-green-100 text-green-700'
      : 'bg-gray-100 text-gray-700';
    var coupon = o.coupon_code
      ? '<div class="sm:col-span-2 text-emerald-600 font-semibold">🏷️ Застосовано промокод: ' + esc(o.coupon_code) +
        ' (знижка: ' + Number(o.discount_amount || 0).toFixed(2) + ' грн)</div>'
      : '';
    return '<div class="bg-white rounded-2xl border border-gray-200 p-6 shadow-sm hover:shadow transition">' +
      '<div class="flex flex-col sm:flex-row justify-between sm:items-center pb-4 border-b border-gray-100 gap-2 mb-4">' +
        '<div>' +
          '<div class="flex items-center gap-3">' +
            '<span class="text-lg font-black text-gray-900">Замовлення #' + o.id + '</span>' +
            '<span class="text-xs px-2.5 py-1 rounded-full font-bold ' + statusCls + '">' + esc(o.status) + '</span>' +
          '</div>' +
          '<span class="text-xs text-gray-400 mt-0.5 block">Дата оформлення: ' + esc(o.created_at) + '</span>' +
        '</div>' +
        '<div class="text-right">' +
          '<span class="text-xs text-gray-400 block">Сума замовлення</span>' +
          '<span class="text-xl font-extrabold text-blue-600">' + Number(o.total_price).toFixed(2) + ' грн</span>' +
        '</div>' +
      '</div>' +
      '<div class="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs text-gray-600 mb-4">' +
        '<div><span class="font-semibold text-gray-700">Отримувач:</span> ' + esc(o.customer_name) + '</div>' +
        '<div><span class="font-semibold text-gray-700">Телефон:</span> ' + esc(o.customer_phone) + '</div>' +
        '<div class="sm:col-span-2"><span class="font-semibold text-gray-700">Адреса доставки:</span> ' + esc(o.customer_address) + '</div>' +
        coupon +
      '</div>' +
      '<div class="pt-2 text-right">' +
        '<a href="' + BASE + 'order/success/index.html?id=' + o.id + '" class="text-xs text-blue-600 hover:text-blue-800 font-bold inline-flex items-center gap-1">Деталі чека та товари &rarr;</a>' +
      '</div>' +
    '</div>';
  }

  function renderMyOrdersPage(phoneOverride) {
    var main = document.querySelector('main');
    if (!main) return;
    var params = new URLSearchParams(window.location.search);
    var phone = (phoneOverride !== undefined ? phoneOverride : (params.get('phone') || '')).trim();

    var orders = [];
    if (phone) {
      var needle = phone.toLowerCase();
      orders = allOrders().filter(function (o) {
        return String(o.customer_phone || '').toLowerCase().indexOf(needle) !== -1;
      });
      orders.sort(function (a, b) {
        if (a.created_at < b.created_at) return 1;
        if (a.created_at > b.created_at) return -1;
        return b.id - a.id;
      });
    }

    var html = '<div class="max-w-4xl mx-auto py-6">' +
      '<div class="mb-6">' +
        '<h1 class="text-3xl font-extrabold text-gray-900 mb-2">Історія замовлень</h1>' +
        '<p class="text-gray-500 text-sm">Введіть ваш номер телефону, щоб перевірити статус оформлених замовлень у магазині «Теплий Сезон»</p>' +
      '</div>' +
      '<div class="bg-white rounded-2xl shadow-sm border border-gray-100 p-6 mb-8">' +
        '<form method="GET" action="' + BASE + 'my-orders/index.html" data-my-orders-form="1" class="flex flex-col sm:flex-row gap-3">' +
          '<div class="flex-grow">' +
            '<input type="text" name="phone" value="' + esc(phone) + '" required placeholder="Введіть номер телефону (наприклад: +380501234567)" ' +
            'class="w-full px-4 py-2.5 border border-gray-300 rounded-xl text-sm focus:ring-2 focus:ring-blue-500 focus:outline-none">' +
          '</div>' +
          '<button type="submit" class="bg-blue-600 hover:bg-blue-700 text-white font-semibold py-2.5 px-6 rounded-xl text-sm transition shadow cursor-pointer">Знайти замовлення</button>' +
        '</form>' +
      '</div>';

    if (phone) {
      if (orders.length) {
        html += '<div class="space-y-4">' +
          '<div class="flex justify-between items-center px-1">' +
            '<h2 class="text-base font-bold text-gray-800">Знайдено замовлень: ' + orders.length + '</h2>' +
          '</div>' +
          orders.map(myOrderCard).join('') +
        '</div>';
      } else {
        html += '<div class="bg-white rounded-2xl border border-gray-100 p-12 text-center">' +
          '<div class="text-5xl mb-3">🔍</div>' +
          '<h3 class="text-base font-bold text-gray-800 mb-1">Замовлень за вказаним номером не знайдено</h3>' +
          '<p class="text-gray-500 text-xs mb-4">Перевірте правильність написання номера телефону або оформіть нове замовлення у каталозі.</p>' +
          '<a href="' + BASE + 'shop/index.html" class="inline-block bg-blue-600 text-white font-medium px-4 py-2 rounded-xl text-xs">Перейти до каталогу</a>' +
        '</div>';
      }
    } else {
      html += '<div class="bg-blue-50 border border-blue-200 rounded-2xl p-6 text-center text-sm text-blue-800">' +
        '<span class="text-2xl block mb-2">📱</span>' +
        '<p class="font-semibold">Введіть номер телефону для відображення ваших покупок</p>' +
        '<p class="text-xs text-blue-600 mt-1">Ви зможете відстежувати зміну статусу: від прийняття до відправки та отримання.</p>' +
      '</div>';
    }

    html += '</div>';
    main.innerHTML = html;
  }

  function handleMyOrdersSubmit(form) {
    var input = form.querySelector('input[name="phone"]');
    var phone = input ? input.value.trim() : '';
    if (!phone) {
      if (input) input.focus();
      return;
    }
    try {
      history.replaceState(null, '', window.location.pathname + '?phone=' + encodeURIComponent(phone));
    } catch (e) { /* ignore */ }
    renderMyOrdersPage(phone);
  }

  /* ------------------------------------------------------------------ */
  /* Відгуки (демонстраційне додавання на сторінці)                      */
  /* ------------------------------------------------------------------ */

  function handleFeedbackSubmit(form) {
    var nameInput = form.querySelector('[name="name"]');
    var emailInput = form.querySelector('[name="email"]');
    var messageInput = form.querySelector('[name="message"]');
    var name = nameInput ? nameInput.value.trim() : '';
    var email = emailInput ? emailInput.value.trim() : '';
    var message = messageInput ? messageInput.value.trim() : '';

    if (!name || !email || !message) {
      showFlash('Будь ласка, заповніть усі поля форми.', 'error');
      return;
    }
    if (!/^[\w.-]+@[\w.-]+\.\w+$/.test(email)) {
      showFlash('Поле "email" має містити коректну адресу електронної пошти.', 'error');
      return;
    }
    if (message.length < 5) {
      showFlash('Поле "message" має містити щонайменше 5 символів.', 'error');
      return;
    }

    showFlash('Дякуємо! Ваш відгук успішно збережено у базі даних.', 'success');

    var headings = Array.prototype.slice.call(document.querySelectorAll('main h2'));
    var heading = headings.filter(function (h) { return h.textContent.indexOf('Відгуки клієнтів') !== -1; })[0];
    if (!heading) return;
    var card = heading.closest('.bg-white');
    if (!card) return;
    var list = card.querySelector('.space-y-4');
    if (!list) {
      var emptyBox = card.querySelector('.text-center');
      list = document.createElement('div');
      list.className = 'space-y-4';
      if (emptyBox && emptyBox.parentNode) emptyBox.parentNode.replaceChild(list, emptyBox);
      else card.appendChild(list);
    }
    var item = document.createElement('div');
    item.className = 'border border-gray-100 rounded-lg p-4 bg-gray-50/50 hover:bg-gray-50 transition';
    item.innerHTML = '<div class="flex justify-between items-start mb-2">' +
        '<div>' +
          '<span class="font-bold text-gray-900 text-sm">' + esc(name) + '</span>' +
          '<span class="text-xs text-gray-400 block">' + esc(email) + '</span>' +
        '</div>' +
        '<span class="text-xs text-gray-400">' + timestampNow() + '</span>' +
      '</div>' +
      '<p class="text-sm text-gray-700 mt-2 whitespace-pre-line">' + esc(message) + '</p>';
    list.insertBefore(item, list.firstChild);

    var badge = card.querySelector('span.bg-blue-50');
    if (badge) badge.textContent = list.children.length + ' відгуків';
    form.reset();
  }

  /* ------------------------------------------------------------------ */
  /* Адмінка: фільтр замовлень за статусом (тільки перегляд)             */
  /* ------------------------------------------------------------------ */

  function initAdmin() {
    if (!/\/admin\/orders\/(index\.html)?$/.test(window.location.pathname)) return;
    var params = new URLSearchParams(window.location.search);
    var status = params.get('status') || '';
    if (status === 'all') status = '';

    var rows = Array.prototype.slice.call(document.querySelectorAll('main table tbody tr'));
    rows.forEach(function (row) {
      var cells = row.querySelectorAll('td');
      if (cells.length < 8) return;
      var rowStatus = cells[5].textContent.trim();
      row.style.display = (!status || rowStatus === status) ? '' : 'none';
    });

    var marker = Array.prototype.slice.call(document.querySelectorAll('main span')).filter(function (span) {
      return span.textContent.indexOf('Фільтр статусу') !== -1;
    })[0];
    var bar = marker ? marker.parentNode : null;
    if (!bar) return;
    Array.prototype.slice.call(bar.querySelectorAll('a')).forEach(function (link) {
      var href = link.getAttribute('href') || '';
      var idx = href.indexOf('?');
      var qs = idx === -1 ? '' : href.slice(idx + 1);
      var linkStatus = '';
      try { linkStatus = new URLSearchParams(qs).get('status') || ''; } catch (e) { linkStatus = ''; }
      if (linkStatus === 'all') linkStatus = '';
      var active = status === linkStatus;
      link.className = 'px-3 py-1.5 rounded-lg text-xs font-semibold transition ' + (active
        ? (linkStatus ? 'bg-blue-600 text-white' : 'bg-slate-900 text-white')
        : 'bg-gray-100 text-gray-700 hover:bg-gray-200');
    });
  }

  /* ------------------------------------------------------------------ */
  /* Делегована обробка форм                                             */
  /* ------------------------------------------------------------------ */

  document.addEventListener('submit', function (e) {
    var form = e.target;
    if (!form || form.tagName !== 'FORM') return;

    if (form.hasAttribute('data-wishlist-toggle')) {
      e.preventDefault();
      e.stopPropagation();
      toggleWishlist(parseInt(form.getAttribute('data-wishlist-toggle'), 10));
    } else if (form.hasAttribute('data-wishlist-clear')) {
      e.preventDefault();
      e.stopPropagation();
      clearWishlist();
    } else if (form.hasAttribute('data-feedback-form')) {
      e.preventDefault();
      e.stopPropagation();
      handleFeedbackSubmit(form);
    } else if (form.hasAttribute('data-my-orders-form')) {
      e.preventDefault();
      e.stopPropagation();
      handleMyOrdersSubmit(form);
    } else if (form.hasAttribute('data-order-form')) {
      e.preventDefault();
      e.stopPropagation();
      handleOrderSubmit(form);
    } else if (form.hasAttribute('data-demo-action')) {
      e.preventDefault();
      e.stopPropagation();
      showAdminFlash('Це статична копія інтерфейсу на GitHub Pages. Змінювати дані (товари, замовлення, купони, відгуки) можна у Flask-версії застосунку. Жива демонстрація працює локально: python app.py або docker compose up.', 'warning');
    }
  }, true);

  /* ------------------------------------------------------------------ */
  /* Ініціалізація сторінки                                              */
  /* ------------------------------------------------------------------ */

  function init() {
    if (PAGE === 'wishlist') {
      renderWishlistPage();
    } else if (PAGE === 'shop') {
      initShop();
      syncWishlistUI();
    } else if (PAGE === 'my-orders') {
      renderMyOrdersPage();
      syncWishlistUI();
    } else if (PAGE === 'order-success') {
      renderOrderSuccessPage();
      syncWishlistUI();
    } else if (PAGE === 'admin') {
      initAdmin();
    } else {
      syncWishlistUI();
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
