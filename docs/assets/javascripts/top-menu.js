/* Top navigation drop-downs (overrides/partials/tabs.html).
   One menu is open at a time.
   - Pointing at a group opens it; moving away closes it.
   - Clicking a group holds it open. It closes on a second click, a click elsewhere,
     Escape, keyboard focus leaving it, or pointing at another group (which opens instead).
   Listeners sit on the document, so they keep working when the theme swaps the page in place. */
(function () {
  if (window.__lcTopMenu) return;
  window.__lcTopMenu = true;

  var open = null;      // the open menu's <li>, or null
  var held = false;     // true when a click is holding it open
  var timer = 0;

  function button(menu) { return menu.querySelector(".lc-menu__button"); }

  function close() {
    clearTimeout(timer);
    if (open) {
      open.classList.remove("lc-menu--open");
      var b = button(open);
      if (b) b.setAttribute("aria-expanded", "false");
    }
    open = null;
    held = false;
  }

  function show(menu, hold) {
    clearTimeout(timer);
    if (open !== menu) close();
    open = menu;
    held = hold;
    menu.classList.add("lc-menu--open");
    var b = button(menu);
    if (b) b.setAttribute("aria-expanded", "true");
  }

  function menuOf(node) { return node && node.closest ? node.closest(".md-tabs .lc-menu") : null; }

  document.addEventListener("pointerover", function (e) {
    if (e.pointerType !== "mouse") return;
    var menu = menuOf(e.target);
    if (!menu) return;
    if (menu === open) { clearTimeout(timer); return; }
    show(menu, false);
  });

  document.addEventListener("pointerout", function (e) {
    if (e.pointerType !== "mouse") return;
    var menu = menuOf(e.target);
    if (!menu || menu !== open || held) return;
    if (menuOf(e.relatedTarget) === menu) return;
    clearTimeout(timer);
    timer = setTimeout(function () { if (!held) close(); }, 160);
  });

  document.addEventListener("click", function (e) {
    var b = e.target.closest ? e.target.closest(".md-tabs .lc-menu__button") : null;
    if (b) {
      var menu = menuOf(b);
      if (menu === open && held) close(); else show(menu, true);
      return;
    }
    close();   // a link in the menu, or anywhere else on the page
  });

  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape" || !open) return;
    var b = button(open);
    var inside = open.contains(document.activeElement);
    close();
    if (inside && b) b.focus();
  });

  document.addEventListener("focusout", function (e) {
    if (!open || !open.contains(e.target)) return;
    if (e.relatedTarget && !open.contains(e.relatedTarget)) close();
  });
})();
