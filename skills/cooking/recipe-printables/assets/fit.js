// Shrinks each .page's --fit until no content runs past its frame (or grows
// a sparse page up to 120%), then
// records the outcome on <body> so render_recipe.py can refuse a cut-off PDF.
(function () {
  var MIN = 0.7, MAX = 1.2, STEP = 0.02;

  function overflows(page) {
    var box = page.querySelector('.frame') || page;
    var r = box.getBoundingClientRect();
    var cs = getComputedStyle(box);
    var bottom = r.bottom - parseFloat(cs.paddingBottom) - parseFloat(cs.borderBottomWidth) + 0.5;
    var right = r.right - parseFloat(cs.paddingRight) - parseFloat(cs.borderRightWidth) + 0.5;
    var leaves = box.querySelectorAll('h1, .meta, .sec, li, p, img, .fine');
    for (var i = 0; i < leaves.length; i++) {
      var b = leaves[i].getBoundingClientRect();
      if (b.height === 0) continue;
      if (b.bottom > bottom || b.right > right) return true;
    }
    return false;
  }

  function fitAll() {
    var pages = document.querySelectorAll('.page');
    var bad = [], fits = [];
    for (var i = 0; i < pages.length; i++) {
      var f = 1;
      pages[i].style.setProperty('--fit', f);
      while (overflows(pages[i]) && f > MIN + 1e-9) {
        f = Math.round((f - STEP) * 100) / 100;
        pages[i].style.setProperty('--fit', f);
      }
      // Sparse pages grow a little so a short recipe doesn't sit in a corner.
      if (f === 1 && !overflows(pages[i])) {
        while (f < MAX - 1e-9) {
          var g = Math.round((f + STEP) * 100) / 100;
          pages[i].style.setProperty('--fit', g);
          if (overflows(pages[i])) { pages[i].style.setProperty('--fit', f); break; }
          f = g;
        }
      }
      fits.push(f);
      if (overflows(pages[i])) bad.push(i + 1);
    }
    document.body.setAttribute('data-fit', fits.join(','));
    document.body.setAttribute('data-overflow', bad.join(','));
    document.body.setAttribute('data-fit-done', '1');
  }

  window.addEventListener('load', function () {
    (document.fonts ? document.fonts.ready : Promise.resolve()).then(fitAll);
  });
})();
