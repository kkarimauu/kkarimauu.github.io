(function () {
  var chips = Array.prototype.slice.call(document.querySelectorAll('.chip[data-filter]'));
  var cards = Array.prototype.slice.call(document.querySelectorAll('.post-card'));
  if (!chips.length) return;

  function apply(cat) {
    chips.forEach(function (c) {
      var on = c.getAttribute('data-filter') === cat;
      c.classList.toggle('is-active', on);
      c.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    cards.forEach(function (el) {
      el.hidden = cat !== '전체' && el.getAttribute('data-cat') !== cat;
    });
  }

  chips.forEach(function (c) {
    c.addEventListener('click', function () {
      var cat = c.getAttribute('data-filter');
      apply(cat);
      try {
        var url = cat === '전체'
          ? location.pathname + location.search
          : '#' + encodeURIComponent(cat);
        history.replaceState(null, '', url);
      } catch (e) {}
    });
  });

  var hash = '';
  try { hash = decodeURIComponent(location.hash.replace('#', '')); } catch (e) {}
  var known = chips.some(function (c) { return c.getAttribute('data-filter') === hash; });
  apply(known ? hash : '전체');
})();
