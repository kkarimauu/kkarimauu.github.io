(function () {
  'use strict';

  var STORAGE_KEY = 'subs.items.v1';

  var CATEGORIES = [
    { id: 'ott', name: 'OTT/콘텐츠', color: '#6366f1' },
    { id: 'shopping', name: '쇼핑/멤버십', color: '#f59e0b' },
    { id: 'telecom', name: '통신/인터넷', color: '#10b981' },
    { id: 'finance', name: '보험/금융', color: '#ef4444' },
    { id: 'etc', name: '기타', color: '#8b5cf6' }
  ];

  var SAMPLE = [
    { name: '스트리밍 서비스', amount: 13500, cycle: 'monthly', day: 15, month: null, category: 'ott', memo: '예시 데이터 · 가족 공유', active: true },
    { name: '음악 스트리밍', amount: 10900, cycle: 'monthly', day: 5, month: null, category: 'ott', memo: '예시 데이터', active: true },
    { name: '멤버십 쇼핑', amount: 7890, cycle: 'monthly', day: 2, month: null, category: 'shopping', memo: '예시 데이터', active: true },
    { name: '휴대폰 요금', amount: 55000, cycle: 'monthly', day: 25, month: null, category: 'telecom', memo: '예시 데이터', active: true },
    { name: '정기 보험료', amount: 82000, cycle: 'monthly', day: 10, month: null, category: 'finance', memo: '예시 데이터', active: true },
    { name: '클라우드 저장공간', amount: 1100, cycle: 'monthly', day: 20, month: null, category: 'etc', memo: '예시 데이터', active: true },
    { name: '도메인 갱신', amount: 20000, cycle: 'yearly', day: 12, month: 3, category: 'etc', memo: '예시 데이터 · 연 1회', active: true }
  ];

  var state = { items: [], editingId: null, error: '' };

  /* ---------- elements ---------- */
  var $ = function (id) { return document.getElementById(id); };
  var elList = $('list');
  var elEmpty = $('empty');
  var elChart = $('chart');
  var elChartEmpty = $('chart-empty');
  var elChartTotal = $('chart-total');
  var elSort = $('sort');
  var elFilter = $('filter');
  var overlay = $('overlay');
  var form = $('form');
  var elFormError = $('form-error');
  var elName = $('f-name');
  var elAmount = $('f-amount');
  var elDay = $('f-day');
  var elMonth = $('f-month');
  var elCategory = $('f-category');
  var elMemo = $('f-memo');
  var elActive = $('f-active');
  var elModalTitle = $('modal-title');
  var elDayHint = $('day-hint');
  var importFile = $('import-file');

  var CAT_MAP = {};
  CATEGORIES.forEach(function (c) { CAT_MAP[c.id] = c; });

  /* ---------- helpers ---------- */
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (ch) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch];
    });
  }

  function won(n) {
    var v = Math.round(Number(n) || 0);
    return v.toLocaleString('ko-KR') + '원';
  }

  function todayStart() {
    var d = new Date();
    return new Date(d.getFullYear(), d.getMonth(), d.getDate());
  }

  function daysInMonth(y, m) {
    return new Date(y, m + 1, 0).getDate();
  }

  function nextDue(item, from) {
    var t = from || todayStart();
    var day = clampInt(item.day, 1, 31, 1);
    if (item.cycle === 'yearly') {
      var mon = clampInt(item.month, 1, 12, 1) - 1;
      var y = t.getFullYear();
      var cand = new Date(y, mon, Math.min(day, daysInMonth(y, mon)));
      if (cand < t) {
        cand = new Date(y + 1, mon, Math.min(day, daysInMonth(y + 1, mon)));
      }
      return cand;
    }
    var m = t.getMonth();
    var c = new Date(t.getFullYear(), m, Math.min(day, daysInMonth(t.getFullYear(), m)));
    if (c < t) {
      var nm = m + 1;
      var ny = t.getFullYear() + (nm > 11 ? 1 : 0);
      nm = nm % 12;
      c = new Date(ny, nm, Math.min(day, daysInMonth(ny, nm)));
    }
    return c;
  }

  function daysUntil(item) {
    var t = todayStart();
    var d = nextDue(item, t);
    return Math.round((d.getTime() - t.getTime()) / 86400000);
  }

  function clampInt(v, min, max, fallback) {
    var n = parseInt(v, 10);
    if (isNaN(n)) return fallback;
    return Math.max(min, Math.min(max, n));
  }

  function monthlyEquiv(item) {
    var a = Number(item.amount) || 0;
    return item.cycle === 'yearly' ? a / 12 : a;
  }

  function scheduleLabel(item) {
    var day = clampInt(item.day, 1, 31, 1);
    if (item.cycle === 'yearly') {
      return '매년 ' + clampInt(item.month, 1, 12, 1) + '월 ' + day + '일';
    }
    return '매월 ' + day + '일';
  }

  function catOf(item) {
    return CAT_MAP[item.category] || CAT_MAP.etc;
  }

  function uid() {
    if (window.crypto && crypto.randomUUID) return crypto.randomUUID();
    return 's' + Date.now().toString(36) + Math.random().toString(36).slice(2, 8);
  }

  /* ---------- storage ---------- */
  function load() {
    try {
      var raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return [];
      var parsed = JSON.parse(raw);
      if (!Array.isArray(parsed)) return [];
      return parsed.filter(isValidItem).map(normalizeItem);
    } catch (e) {
      return [];
    }
  }

  function save() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state.items));
    } catch (e) {
      alert('저장에 실패했습니다. 브라우저 저장 공간을 확인해 주세요.');
    }
  }

  function isValidItem(it) {
    return !!it && typeof it === 'object' &&
      typeof it.name === 'string' && it.name.trim() !== '' &&
      isFinite(Number(it.amount)) && Number(it.amount) >= 0 &&
      (it.cycle === 'monthly' || it.cycle === 'yearly');
  }

  function normalizeItem(it) {
    return {
      id: typeof it.id === 'string' && it.id ? it.id : uid(),
      name: String(it.name).trim().slice(0, 40),
      amount: Math.max(0, Math.round(Number(it.amount) || 0)),
      cycle: it.cycle === 'yearly' ? 'yearly' : 'monthly',
      day: clampInt(it.day, 1, 31, 1),
      month: it.cycle === 'yearly' ? clampInt(it.month, 1, 12, 1) : null,
      category: CAT_MAP[it.category] ? it.category : 'etc',
      memo: typeof it.memo === 'string' ? it.memo.trim().slice(0, 60) : '',
      active: it.active === false ? false : true
    };
  }

  /* ---------- render ---------- */
  function render() {
    renderSummary();
    renderList();
    renderChart();
  }

  function renderSummary() {
    var active = state.items.filter(function (i) { return i.active; });
    var monthly = active.reduce(function (s, i) { return s + monthlyEquiv(i); }, 0);
    var yearly = active.reduce(function (s, i) {
      return s + (i.cycle === 'yearly' ? Number(i.amount) : Number(i.amount) * 12);
    }, 0);

    $('sum-monthly').textContent = won(monthly);
    $('sum-yearly').textContent = won(yearly);
    $('sum-count').textContent = active.length + '건';
    $('sum-count-note').textContent = '전체 ' + state.items.length + '건' +
      (state.items.length > active.length ? ' · 일시정지 ' + (state.items.length - active.length) + '건' : '');

    var nextEl = $('sum-next');
    var nextNote = $('sum-next-note');
    if (!active.length) {
      nextEl.textContent = '—';
      nextNote.textContent = '등록된 구독이 없습니다';
    } else {
      var sorted = active.slice().sort(function (a, b) { return daysUntil(a) - daysUntil(b); });
      var n = sorted[0];
      var d = daysUntil(n);
      nextEl.textContent = (d === 0 ? '오늘' : 'D-' + d) + ' · ' + won(n.amount);
      var soon = active.filter(function (i) { return daysUntil(i) <= 7; }).length;
      nextNote.textContent = n.name + (soon > 1 ? ' 외 ' + (soon - 1) + '건 (7일 내)' : '');
    }
  }

  function renderList() {
    var items = state.items.slice();
    var filter = elFilter.value;

    if (filter !== 'all') {
      items = items.filter(function (i) { return i.category === filter; });
    }

    if (elSort.value === 'amount') {
      items.sort(function (a, b) { return monthlyEquiv(b) - monthlyEquiv(a); });
    } else {
      items.sort(function (a, b) {
        if (a.active !== b.active) return a.active ? -1 : 1;
        return daysUntil(a) - daysUntil(b);
      });
    }

    var hasAny = state.items.length > 0;
    elEmpty.classList.toggle('hidden', hasAny);
    elList.classList.toggle('hidden', !hasAny);

    if (!hasAny) {
      elList.innerHTML = '';
      return;
    }

    if (!items.length) {
      elList.innerHTML = '<p class="chart-empty">이 카테고리에 해당하는 구독이 없습니다.</p>';
      return;
    }

    elList.innerHTML = items.map(function (it) {
      var cat = catOf(it);
      var d = daysUntil(it);
      var dCls = d === 0 ? 'dday today' : (d <= 7 ? 'dday soon' : 'dday');
      var dText = d === 0 ? '오늘' : 'D-' + d;
      var metaBits = [won(it.amount), scheduleLabel(it)];
      if (it.cycle === 'yearly') metaBits.push('월 환산 ' + won(monthlyEquiv(it)));

      return '' +
        '<article class="item' + (it.active ? '' : ' is-off') + '" data-id="' + esc(it.id) + '">' +
          '<div class="item-main">' +
            '<div class="badge" style="background:' + cat.color + '">' + esc(cat.name.split('/')[0].slice(0, 3)) + '</div>' +
            '<div class="item-body">' +
              '<div class="item-name">' + esc(it.name) +
                (it.active ? '' : '<span class="pill off">일시정지</span>') +
              '</div>' +
              '<div class="item-meta">' + esc(metaBits.join(' · ')) + '</div>' +
              (it.memo ? '<div class="item-memo">' + esc(it.memo) + '</div>' : '') +
            '</div>' +
          '</div>' +
          '<div class="item-side">' +
            '<span class="' + dCls + '">' + dText + '</span>' +
            '<div class="item-actions">' +
              '<button type="button" data-act="edit" aria-label="' + esc(it.name) + ' 수정">수정</button>' +
              '<button type="button" data-act="del" class="del" aria-label="' + esc(it.name) + ' 삭제">삭제</button>' +
            '</div>' +
          '</div>' +
        '</article>';
    }).join('');
  }

  function renderChart() {
    var active = state.items.filter(function (i) { return i.active; });
    var sums = {};
    var total = 0;
    active.forEach(function (i) {
      var k = CAT_MAP[i.category] ? i.category : 'etc';
      sums[k] = (sums[k] || 0) + monthlyEquiv(i);
      total += monthlyEquiv(i);
    });

    elChartTotal.textContent = '합계 ' + won(total);

    var rows = CATEGORIES.map(function (c) {
      return { cat: c, sum: sums[c.id] || 0 };
    }).filter(function (r) { return r.sum > 0; });

    var hasRows = rows.length > 0;
    elChartEmpty.classList.toggle('hidden', hasRows);
    elChart.classList.toggle('hidden', !hasRows);

    if (!hasRows) {
      elChart.innerHTML = '';
      return;
    }

    rows.sort(function (a, b) { return b.sum - a.sum; });
    var max = rows[0].sum || 1;

    elChart.innerHTML = rows.map(function (r) {
      var pct = Math.max(2, (r.sum / max) * 100);
      var share = total > 0 ? Math.round((r.sum / total) * 100) : 0;
      return '' +
        '<div class="bar-row">' +
          '<span class="bar-label" title="' + esc(r.cat.name) + '">' + esc(r.cat.name) + '</span>' +
          '<span class="bar-track"><span class="bar-fill" style="width:' + pct.toFixed(1) + '%;background:' + r.cat.color + '"></span></span>' +
          '<span class="bar-value">' + won(r.sum) + ' <span style="color:#9aa0ad;font-weight:600">' + share + '%</span></span>' +
        '</div>';
    }).join('');
  }

  /* ---------- selects init ---------- */
  function initSelects() {
    var dayOpts = '';
    for (var d = 1; d <= 31; d++) dayOpts += '<option value="' + d + '">' + d + '일</option>';
    elDay.innerHTML = dayOpts;

    var monthOpts = '';
    for (var m = 1; m <= 12; m++) monthOpts += '<option value="' + m + '">' + m + '월</option>';
    elMonth.innerHTML = monthOpts;

    elCategory.innerHTML = CATEGORIES.map(function (c) {
      return '<option value="' + c.id + '">' + c.name + '</option>';
    }).join('');

    elFilter.innerHTML = '<option value="all">전체 카테고리</option>' +
      CATEGORIES.map(function (c) {
        return '<option value="' + c.id + '">' + c.name + '</option>';
      }).join('');
  }

  /* ---------- modal ---------- */
  function currentCycle() {
    var checked = form.querySelector('input[name="cycle"]:checked');
    return checked ? checked.value : 'monthly';
  }

  function syncCycleUI() {
    var yearly = currentCycle() === 'yearly';
    elMonth.classList.toggle('hidden', !yearly);
    elDayHint.textContent = yearly
      ? '해당 월에 없는 날짜(예: 2월 31일)는 그 달 마지막 날로 계산됩니다.'
      : '해당 월에 없는 날짜는 그 달 마지막 날로 계산됩니다.';
  }

  function openModal(item) {
    state.editingId = item ? item.id : null;
    state.error = '';
    elFormError.classList.add('hidden');
    elModalTitle.textContent = item ? '구독 수정' : '구독 추가';

    elName.value = item ? item.name : '';
    elAmount.value = item ? String(item.amount) : '';
    elMemo.value = item ? item.memo : '';
    elCategory.value = item ? item.category : 'ott';
    elActive.checked = item ? item.active : true;

    var cycle = item ? item.cycle : 'monthly';
    form.querySelectorAll('input[name="cycle"]').forEach(function (r) {
      r.checked = r.value === cycle;
    });

    elDay.value = String(item ? clampInt(item.day, 1, 31, 1) : todayStart().getDate());
    elMonth.value = String(item && item.month ? clampInt(item.month, 1, 12, 1) : todayStart().getMonth() + 1);

    syncCycleUI();
    overlay.classList.remove('hidden');
    document.body.style.overflow = 'hidden';
    setTimeout(function () { elName.focus(); }, 30);
  }

  function closeModal() {
    overlay.classList.add('hidden');
    document.body.style.overflow = '';
    state.editingId = null;
  }

  function showError(msg) {
    state.error = msg;
    elFormError.textContent = msg;
    elFormError.classList.remove('hidden');
  }

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    var name = elName.value.trim();
    var amount = Number(elAmount.value);

    if (!name) {
      showError('서비스명을 입력해 주세요.');
      elName.focus();
      return;
    }
    if (elAmount.value === '' || !isFinite(amount) || amount < 0) {
      showError('금액을 0원 이상의 숫자로 입력해 주세요.');
      elAmount.focus();
      return;
    }

    var item = normalizeItem({
      id: state.editingId || undefined,
      name: name,
      amount: amount,
      cycle: currentCycle(),
      day: elDay.value,
      month: elMonth.value,
      category: elCategory.value,
      memo: elMemo.value,
      active: elActive.checked
    });

    if (state.editingId) {
      var idx = state.items.findIndex(function (i) { return i.id === state.editingId; });
      if (idx >= 0) state.items[idx] = item;
    } else {
      state.items.push(item);
    }

    save();
    closeModal();
    render();
  });

  /* ---------- events ---------- */
  $('add-btn').addEventListener('click', function () { openModal(null); });
  $('empty-add').addEventListener('click', function () { openModal(null); });
  $('cancel-btn').addEventListener('click', closeModal);
  $('modal-close').addEventListener('click', closeModal);

  overlay.addEventListener('click', function (e) {
    if (e.target === overlay) closeModal();
  });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && !overlay.classList.contains('hidden')) closeModal();
  });

  form.querySelectorAll('input[name="cycle"]').forEach(function (r) {
    r.addEventListener('change', syncCycleUI);
  });

  elSort.addEventListener('change', renderList);
  elFilter.addEventListener('change', renderList);

  elList.addEventListener('click', function (e) {
    var btn = e.target.closest('button[data-act]');
    if (!btn) return;
    var card = btn.closest('.item');
    if (!card) return;
    var id = card.getAttribute('data-id');
    var item = state.items.find(function (i) { return i.id === id; });
    if (!item) return;

    if (btn.getAttribute('data-act') === 'edit') {
      openModal(item);
    } else if (btn.getAttribute('data-act') === 'del') {
      if (confirm('"' + item.name + '" 구독을 삭제할까요?')) {
        state.items = state.items.filter(function (i) { return i.id !== id; });
        save();
        render();
      }
    }
  });

  $('sample-btn').addEventListener('click', function () {
    if (state.items.length && !confirm('예시 데이터를 추가할까요? 기존 목록은 그대로 유지됩니다.')) return;
    var added = SAMPLE.map(function (s) {
      return normalizeItem(Object.assign({ id: uid() }, s));
    });
    state.items = state.items.concat(added);
    save();
    render();
  });

  $('export-btn').addEventListener('click', function () {
    if (!state.items.length) {
      alert('내보낼 데이터가 없습니다.');
      return;
    }
    var now = new Date();
    var stamp = now.getFullYear() + pad(now.getMonth() + 1) + pad(now.getDate());
    var payload = {
      app: 'subscriptions-manager',
      version: 1,
      exportedAt: now.toISOString(),
      items: state.items
    };
    var blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url;
    a.download = 'subscriptions-' + stamp + '.json';
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
  });

  $('import-btn').addEventListener('click', function () {
    importFile.value = '';
    importFile.click();
  });

  importFile.addEventListener('change', function () {
    var file = importFile.files && importFile.files[0];
    if (!file) return;
    var reader = new FileReader();
    reader.onload = function () {
      var data;
      try {
        data = JSON.parse(String(reader.result));
      } catch (err) {
        alert('JSON 파일을 읽을 수 없습니다. 내보내기로 만든 파일인지 확인해 주세요.');
        return;
      }
      var arr = Array.isArray(data) ? data : (data && Array.isArray(data.items) ? data.items : null);
      if (!arr) {
        alert('구독 목록 형식이 아닙니다. 최상위에 items 배열이 있어야 합니다.');
        return;
      }
      var valid = arr.filter(isValidItem).map(normalizeItem);
      if (!valid.length) {
        alert('가져올 수 있는 구독 항목이 없습니다.');
        return;
      }
      var msg = valid.length + '건을 가져옵니다.\n현재 목록 ' + state.items.length + '건은 모두 교체됩니다. 계속할까요?';
      if (!confirm(msg)) return;
      state.items = valid;
      save();
      render();
      alert(valid.length + '건을 가져왔습니다.');
    };
    reader.onerror = function () {
      alert('파일을 읽는 중 오류가 발생했습니다.');
    };
    reader.readAsText(file, 'utf-8');
  });

  $('reset-btn').addEventListener('click', function () {
    if (!state.items.length) {
      alert('삭제할 데이터가 없습니다.');
      return;
    }
    if (!confirm('모든 구독 데이터(' + state.items.length + '건)를 삭제합니다. 되돌릴 수 없습니다. 계속할까요?')) return;
    state.items = [];
    save();
    render();
  });

  function pad(n) { return n < 10 ? '0' + n : String(n); }

  /* ---------- boot ---------- */
  initSelects();
  state.items = load();
  render();
  syncCycleUI();
})();
