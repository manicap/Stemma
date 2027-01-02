(function () {
  const root = document.documentElement;
  try {
    const storedTheme = window.localStorage.getItem("stemma-theme");
    root.dataset.theme = storedTheme === "light" ? "light" : "dark";
  } catch (error) {
    root.dataset.theme = "dark";
  }

  // Obsluha je na dokumentu a prvky se hledají až při použití: po návratu
  // tlačítkem Zpět HTMX vymění obsah stránky za nové prvky.
  const updateThemeLabel = () => {
    const isDark = root.dataset.theme === "dark";
    document.querySelectorAll("[data-theme-toggle]").forEach((toggle) => {
      toggle.hidden = false;
      toggle.setAttribute("aria-label", `Přepnout na ${isDark ? "světlý" : "tmavý"} motiv`);
      toggle.textContent = isDark ? "Světlý motiv" : "Tmavý motiv";
    });
  };
  updateThemeLabel();
  const toggleTheme = () => {
    const nextTheme = root.dataset.theme === "dark" ? "light" : "dark";
    root.dataset.theme = nextTheme;
    try {
      window.localStorage.setItem("stemma-theme", nextTheme);
    } catch (error) {
      // The selected theme remains active for the current page.
    }
    updateThemeLabel();
  };

  // Nabídky „⋯“ jsou nativní <details>; skript jen doplní zavírání a polohu.
  const closeMoreMenus = (except = null) => {
    document.querySelectorAll(".more-menu[open]").forEach((menu) => {
      if (menu !== except) menu.open = false;
    });
  };
  document.addEventListener("toggle", (event) => {
    const menu = event.target;
    if (!menu.matches?.(".more-menu") || !menu.open) return;
    closeMoreMenus(menu);
    menu.classList.remove("opens-up", "opens-right");
    const list = menu.querySelector(".more-menu-list");
    const box = list.getBoundingClientRect();
    const bounds = menu.closest(".detail-region, .app-content")?.getBoundingClientRect();
    const top = Math.max(bounds?.top ?? 0, 0);
    if (box.bottom > window.innerHeight && menu.getBoundingClientRect().top - box.height > top) {
      menu.classList.add("opens-up");
    }
    if (box.left < Math.max(bounds?.left ?? 0, 0)) menu.classList.add("opens-right");
  }, true);

  const appNavigation = () => document.querySelector("#app-navigation");
  const appMenuToggle = () => document.querySelector("[data-app-nav-open]");
  const peoplePanel = () => document.querySelector("#people-panel");
  const listToggle = () => document.querySelector("[data-person-list-open]");
  const isNavigationOpen = () => appNavigation()?.classList.contains("is-open") ?? false;
  const isListOpen = () => peoplePanel()?.classList.contains("is-open") ?? false;
  const appDrawerQuery = window.matchMedia("(max-width: 64rem)");
  const peopleDrawerQuery = window.matchMedia("(max-width: 44rem)");
  const syncDrawerAccessibility = (panel, isOpen, isDrawer) => {
    if (!panel) return;
    panel.inert = isDrawer && !isOpen;
    if (isDrawer) panel.setAttribute("aria-hidden", String(!isOpen));
    else panel.removeAttribute("aria-hidden");
  };
  const setAppNavigationOpen = (isOpen, { moveFocus = false, returnFocus = false } = {}) => {
    appNavigation()?.classList.toggle("is-open", isOpen);
    appMenuToggle()?.setAttribute("aria-expanded", String(isOpen));
    if (isOpen) setListOpen(false);
    syncDrawerAccessibility(appNavigation(), isOpen, appDrawerQuery.matches);
    if (isOpen && moveFocus) {
      appNavigation()?.querySelector(".app-nav [aria-current='page'], .app-nav a")?.focus();
    } else if (!isOpen && returnFocus) {
      appMenuToggle()?.focus();
    }
  };
  const setListOpen = (isOpen, { moveFocus = false, returnFocus = false } = {}) => {
    peoplePanel()?.classList.toggle("is-open", isOpen);
    listToggle()?.setAttribute("aria-expanded", String(isOpen));
    if (isOpen) {
      appNavigation()?.classList.remove("is-open");
      appMenuToggle()?.setAttribute("aria-expanded", "false");
      syncDrawerAccessibility(appNavigation(), false, appDrawerQuery.matches);
    }
    syncDrawerAccessibility(peoplePanel(), isOpen, peopleDrawerQuery.matches);
    if (isOpen && moveFocus) {
      peoplePanel()?.querySelector("[aria-current='page'], a")?.focus();
    } else if (!isOpen && returnFocus) {
      listToggle()?.focus();
    }
  };
  const syncShell = () => {
    updateThemeLabel();
    setAppNavigationOpen(false);
    setListOpen(isListOpen());
  };
  syncShell();
  document.body.addEventListener("htmx:historyRestore", syncShell);
  document.addEventListener("click", (event) => {
    const target = event.target;
    const menu = target.closest?.(".more-menu");
    // Volba v nabídce ji zavře, přepnutí motivu ji nechá otevřenou.
    if (menu && target.closest(".more-menu-list a")) menu.open = false;
    closeMoreMenus(menu);
    if (target.closest?.("[data-theme-toggle]")) toggleTheme();
    else if (target.closest?.("[data-app-nav-open]")) setAppNavigationOpen(!isNavigationOpen(), { moveFocus: true });
    else if (target.closest?.("[data-app-nav-close]")) setAppNavigationOpen(false, { returnFocus: true });
    else if (target.closest?.("[data-person-list-open]")) setListOpen(!isListOpen(), { moveFocus: true });
    else if (target.closest?.("[data-person-list-close]")) setListOpen(false, { returnFocus: true });
  });
  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    const menu = document.querySelector(".more-menu[open]");
    if (menu) {
      menu.open = false;
      menu.querySelector("summary").focus();
      // Jedno stisknutí zavře jen nabídku, ne i to, co je pod ní.
      event.stopImmediatePropagation();
      event.preventDefault();
      return;
    }
    if (event.target.closest?.("[data-person-search-input], .person-suggestion")) {
      return;
    }
    if (isNavigationOpen()) {
      setAppNavigationOpen(false, { returnFocus: true });
    } else if (isListOpen() && peopleDrawerQuery.matches) {
      setListOpen(false, { returnFocus: true });
    }
  }, true);
  const bindMediaQueryChange = (query, handler) => {
    if (typeof query.addEventListener === "function") {
      query.addEventListener("change", handler);
      return;
    }
    query.addListener(handler);
  };
  bindMediaQueryChange(appDrawerQuery, () => {
    setAppNavigationOpen(false);
  });
  bindMediaQueryChange(peopleDrawerQuery, () => {
    setListOpen(isListOpen());
  });

  const selectCurrentPerson = () => {
    document.querySelectorAll(".person-list-item").forEach((link) => {
      const isCurrent = new URL(link.href).pathname === window.location.pathname;
      link.classList.toggle("is-selected", isCurrent);
      if (isCurrent) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    });
  };
  let personSuggestionsDismissed = false;
  const syncPersonSearchAccessibility = () => {
    const input = document.querySelector("[data-person-search-input]");
    const results = document.querySelector("#person-browser-results");
    if (!input || !results) return;
    if (personSuggestionsDismissed) {
      results.querySelector("#person-suggestions")?.setAttribute("hidden", "");
    }
    input.setAttribute(
      "aria-expanded",
      String(results.dataset.hasSuggestions === "true" && !personSuggestionsDismissed),
    );
  };
  const currentPersonBrowserQuery = () => {
    const form = document.querySelector("[data-person-search-form]");
    if (!form) return "";
    const query = new URLSearchParams(new FormData(form));
    if (query.get("sort") === "youngest") query.delete("sort");
    return query.toString();
  };
  // Návratový cíl (next) a filtr životní osy nepatří k hledání osob.
  const mergePersonBrowserQuery = (url, query) => {
    const merged = new URLSearchParams(query);
    ["next", "zivot", "vse", "rodina", "vybrat"].forEach((name) => {
      const value = url.searchParams.get(name);
      if (value) merged.set(name, value);
    });
    return merged.toString();
  };
  const replacePersonBrowserQuery = (element, attribute, query) => {
    const rawUrl = element.getAttribute(attribute);
    if (!rawUrl) return;
    const url = new URL(rawUrl, window.location.origin);
    url.search = mergePersonBrowserQuery(url, query);
    element.setAttribute(attribute, `${url.pathname}${url.search}`);
  };
  const syncPersonBrowserContext = () => {
    const query = currentPersonBrowserQuery();
    const currentUrl = new URL(window.location.href);
    currentUrl.search = mergePersonBrowserQuery(currentUrl, query);
    window.history.replaceState(
      window.history.state,
      "",
      `${currentUrl.pathname}${currentUrl.search}`,
    );
    document.querySelectorAll(
      "[data-person-browser-link], [data-person-browser-links] a",
    ).forEach((element) => {
      replacePersonBrowserQuery(element, "href", query);
      replacePersonBrowserQuery(element, "hx-get", query);
    });
    document.querySelectorAll("[data-person-browser-form]").forEach((form) => {
      replacePersonBrowserQuery(form, "action", query);
      replacePersonBrowserQuery(form, "hx-post", query);
      replacePersonBrowserQuery(form, "data-edit-url", query);
    });
  };
  const foldPersonText = (value) => value
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLocaleLowerCase("cs");
  const romanTokenPattern =
    /^(?=[ivxlcdm])m*(?:cm|cd|d?c{0,3})(?:xc|xl|l?x{0,3})(?:ix|iv|v?i{0,3})$/;
  // Římské pořadí volby („Dvořák Josef II. (nar. 1921)“) se porovnává přesně,
  // aby „I.“ nenašlo „II.“; zbytek textu se hledá jako podřetězec.
  const optionMatchesQuery = (text, query) => {
    const suffixMatch = text.match(/(?:^|\s)([IVXLCDM]+)\.(?=\s|$)/);
    const suffix = suffixMatch ? foldPersonText(suffixMatch[1]) : "";
    const rest = foldPersonText(
      suffixMatch ? text.replace(suffixMatch[0], " ") : text,
    );
    return query.split(/\s+/).filter((token) => /[\p{L}\p{N}]/u.test(token))
      .every((token) => rest.includes(token)
        || (suffix && romanTokenPattern.test(token.replace(/\.+$/, ""))
          && token.replace(/\.+$/, "") === suffix));
  };
  const syncRelationshipPersonIdentification = (scope = document) => {
    scope.querySelectorAll?.("[data-relationship-person-select]").forEach((select) => {
      const picker = select.closest(".relationship-person-picker");
      picker
        ?.querySelector("[data-relationship-person-search-container]")
        ?.removeAttribute("hidden");
      const identification = picker?.querySelector(
        "[data-relationship-person-identification]",
      );
      if (!identification) return;
      identification.removeAttribute("hidden");
      const selected = select.selectedOptions[0];
      identification.textContent = selected?.value
        ? `Vybraná osoba: ${selected.textContent.trim()}`
        : "Dosud nebyla vybrána žádná osoba.";
    });
  };
  const filterRelationshipPersonOptions = (search) => {
    const select = search
      .closest(".relationship-person-picker")
      ?.querySelector("[data-relationship-person-select]");
    if (!select) return;
    const query = foldPersonText(search.value.trim());
    Array.from(select.options).forEach((option) => {
      // Prázdná volba a aktuálně vybraná osoba zůstávají vždy viditelné,
      // aby filtrování nikdy neztratilo zvolenou hodnotu.
      if (!option.value || option.selected) {
        option.hidden = false;
        return;
      }
      option.hidden = Boolean(query)
        && !optionMatchesQuery(option.textContent, query);
    });
  };
  // Boční panel: karta pod ním zůstává, jen je dočasně nepřístupná.
  const sidePanel = () => document.querySelector("#person-panel .side-panel");
  let panelOpener = null;
  let pathBeforePanel = null;
  const focusQuietly = (element) => {
    if (!element) return false;
    if (!element.matches("a[href], button, input, select, textarea, summary")) {
      element.setAttribute("tabindex", "-1");
    }
    element.focus({ preventScroll: true });
    return document.activeElement === element;
  };
  const focusPanel = () => {
    const panel = sidePanel();
    if (!panel) return;
    const first = panel.querySelector("[data-form-error-summary]")
      ?? [...panel.querySelectorAll("form :is(input, select, textarea, button), .panel-choices a")]
        .find((field) => field.type !== "hidden" && field.offsetParent);
    if (!focusQuietly(first)) focusQuietly(panel.querySelector("h3"));
  };
  const syncPanel = () => {
    const detail = document.querySelector("#person-detail");
    if (detail) detail.inert = Boolean(sidePanel());
    document.body.classList.toggle("has-side-panel", Boolean(sidePanel()));
  };
  const clearPanel = () => {
    document.querySelector("#person-panel")?.replaceChildren();
    window.stemmaPanelPath = null;
    syncPanel();
  };
  const returnFocusFromPanel = () => {
    const opener = panelOpener?.isConnected ? panelOpener : null;
    panelOpener = null;
    const target = opener?.closest(".more-menu-list")
      ? opener.closest(".more-menu").querySelector("summary")
      : opener;
    if (!focusQuietly(target)) {
      focusQuietly(document.querySelector("#person-detail :is(h2, h3)"));
    }
  };
  window.addEventListener("stemma:panel-close", () => {
    clearPanel();
    try {
      window.sessionStorage.setItem(
        "htmx-current-path-for-history",
        window.location.pathname + window.location.search,
      );
    } catch {
      // Bez úložiště htmx historii stejně neukládá.
    }
    syncPersonBrowserContext();
    returnFocusFromPanel();
  });
  // Karta, nad kterou se panel otevřel, je předchozí položka historie.
  // Po přímém otevření formuláře žádná není a odkaz normálně vede na kartu.
  document.addEventListener("click", (event) => {
    if (event.button || event.ctrlKey || event.metaKey || event.shiftKey) return;
    const link = event.target.closest?.("#person-panel [data-cancel-edit]");
    if (!link || !window.stemmaPanelPath) return;
    event.preventDefault();
    event.stopPropagation();
    window.history.back();
  }, true);
  document.addEventListener("keydown", (event) => {
    const panel = sidePanel();
    if (!panel || document.querySelector("dialog[open]")) return;
    if (event.key === "Escape" && !event.defaultPrevented) {
      if (event.target.closest?.("[data-person-search-input], .person-suggestion")) return;
      event.preventDefault();
      panel.querySelector("[data-panel-close]")?.click();
      return;
    }
    if (event.key !== "Tab") return;
    const fields = [...panel.querySelectorAll("a[href], button, input, select, textarea, summary")]
      .filter((field) => !field.disabled && field.type !== "hidden" && field.offsetParent);
    const edge = event.shiftKey ? fields[0] : fields.at(-1);
    const inside = panel.contains(document.activeElement);
    if (inside && document.activeElement !== edge && fields.includes(document.activeElement)) return;
    if (inside && !event.shiftKey && !fields.includes(document.activeElement)) return;
    event.preventDefault();
    (event.shiftKey ? fields.at(-1) : fields[0])?.focus();
  });
  // Příjmení se synovi muže doplní, až když se zvolí pohlaví muž.
  // Ženské tvary Stemma netvoří.
  document.addEventListener("change", (event) => {
    const gender = event.target.closest?.("[data-son-surname]");
    const surname = gender?.form.elements.namedItem("last_name");
    if (!surname) return;
    const offered = gender.dataset.sonSurname;
    if (gender.value === gender.dataset.sonGender) {
      if (surname.value.trim()) return;
      surname.value = offered;
      surname.dataset.offered = "true";
    } else if (surname.dataset.offered === "true" && surname.value === offered) {
      surname.value = "";
      surname.dataset.offered = "false";
    }
  });
  document.body.addEventListener("htmx:beforeHistoryUpdate", (event) => {
    // V historii je panel jediná položka: další krok v něm ani uložení
    // novou nepřidá, takže Zpět nikdy neotevře už odeslaný formulář.
    if (sidePanel()) event.detail.history.type = "replace";
    else pathBeforePanel = window.location.pathname;
  });
  document.body.addEventListener("htmx:afterRequest", (event) => {
    if (event.detail.requestConfig?.verb !== "post" || !event.detail.successful) return;
    if (!["person-detail", "person-panel"].includes(event.detail.target?.id)) return;
    // Uložené kopie stránek pro tlačítko Zpět už neplatí.
    try {
      window.sessionStorage.removeItem("htmx-history-cache");
    } catch {
      // Bez úložiště není co mazat.
    }
  });
  document.body.addEventListener("htmx:historyRestore", () => {
    window.stemmaPanelPath = null;
    panelOpener = null;
    syncPanel();
    focusPanel();
  });
  syncPanel();
  focusPanel();
  syncPersonSearchAccessibility();
  syncRelationshipPersonIdentification();
  document.body.addEventListener("htmx:oobAfterSwap", (event) => {
    if (event.detail?.target?.id === "person-browser-results") {
      syncPersonSearchAccessibility();
    }
  });
  document.body.addEventListener("htmx:afterSwap", (event) => {
    const target = event.detail?.target;
    if (!(target instanceof Element)) return;
    if (target.id === "person-browser-results") {
      selectCurrentPerson();
      syncPersonSearchAccessibility();
      syncPersonBrowserContext();
      return;
    }
    if (target.id === "place-content") {
      target.querySelector("[data-form-error-summary]")?.focus();
      return;
    }
    if (target.id === "person-panel") {
      const opener = event.detail.requestConfig?.elt;
      if (!document.querySelector("#person-detail").inert) {
        panelOpener = opener ?? null;
        window.stemmaPanelPath = pathBeforePanel;
      }
      syncPanel();
      setListOpen(false);
      syncRelationshipPersonIdentification(target);
      focusPanel();
      return;
    }
    if (target.id === "person-detail") {
      const wasPanelOpen = Boolean(sidePanel());
      clearPanel();
      panelOpener = null;
      const region = target.closest(".detail-region");
      if (region) region.scrollTop = 0;
      // Adresa bývalé záložky otevře kartu u příslušné části.
      const section = target.querySelector(".card-section h3[autofocus]");
      section?.focus({ preventScroll: true });
      section?.scrollIntoView({ block: "nearest" });
      selectCurrentPerson();
      setListOpen(false);
      if (wasPanelOpen && !section) {
        focusQuietly(target.querySelector(".success-message, h2, h3"));
      }
    }
  });
  document.body.addEventListener("input", (event) => {
    if (event.target.matches?.("[data-person-search-input]")) {
      personSuggestionsDismissed = false;
    }
  });
  document.body.addEventListener("keydown", (event) => {
    const input = event.target.closest?.("[data-person-search-input]");
    if (input && event.key === "Escape") {
      event.preventDefault();
      personSuggestionsDismissed = true;
      document.querySelector("#person-suggestions")?.setAttribute("hidden", "");
      input.setAttribute("aria-expanded", "false");
      return;
    }
    if (input && event.key === "ArrowDown") {
      const firstSuggestion = document.querySelector(".person-suggestion");
      if (firstSuggestion) {
        event.preventDefault();
        personSuggestionsDismissed = false;
        document.querySelector("#person-suggestions")?.removeAttribute("hidden");
        input.setAttribute("aria-expanded", "true");
        firstSuggestion.focus();
      }
      return;
    }
    const suggestion = event.target.closest?.(".person-suggestion");
    if (!suggestion) return;
    const suggestions = Array.from(
      document.querySelectorAll(".person-suggestion"),
    );
    const currentIndex = suggestions.indexOf(suggestion);
    if (event.key === "Enter") {
      event.preventDefault();
      suggestion.click();
    } else if (
      event.key === "ArrowDown"
      && currentIndex < suggestions.length - 1
    ) {
      event.preventDefault();
      suggestions[currentIndex + 1].focus();
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      if (currentIndex > 0) suggestions[currentIndex - 1].focus();
      else document.querySelector("[data-person-search-input]")?.focus();
    } else if (event.key === "Escape") {
      event.preventDefault();
      personSuggestionsDismissed = true;
      document.querySelector("[data-person-search-input]")?.focus();
      document.querySelector("#person-suggestions")?.setAttribute("hidden", "");
      document.querySelector("[data-person-search-input]")?.setAttribute(
        "aria-expanded",
        "false",
      );
    }
  });
  const resetSubmitButton = (form) => {
    const button = form?.querySelector("[data-person-submit]");
    if (!button) return;
    button.textContent = button.dataset.idleLabel;
    button.disabled = false;
  };
  const showRequestError = (event) => {
    const detail = event.detail.target;
    if (!(detail instanceof Element) || !["person-detail", "place-content"].includes(detail.id)) return;
    const form = event.detail.elt?.closest?.("[data-person-form]")
      ?? detail.querySelector("[data-person-form]");
    if (form) {
      form.dataset.dirty = "true";
      form.dataset.submitting = "false";
      resetSubmitButton(form);
      form.querySelector("[data-request-error]")?.remove();
      form.insertAdjacentHTML("afterbegin", '<div class="form-errors" role="alert" data-request-error><strong>Změny se nepodařilo uložit.</strong> Zadané hodnoty zůstaly zachovány. Zkuste akci zopakovat.</div>');
      return;
    }
    if (event.type === "htmx:responseError" && event.detail.xhr.status === 404) {
      detail.innerHTML = event.detail.xhr.responseText;
      return;
    }
    detail.innerHTML = '<div class="detail-empty" role="alert"><h2>Detail se nepodařilo načíst.</h2><p>Zkuste akci zopakovat.</p></div>';
  };
  document.body.addEventListener("htmx:responseError", showRequestError);
  document.body.addEventListener("htmx:sendError", showRequestError);

  const dirtyPersonForm = () => document.querySelector('[data-person-form][data-dirty="true"]');
  const blockingPersonForm = () => document.querySelector('[data-person-form][data-dirty="true"]:not([data-submitting="true"])');
  const markPersonFormDirty = (event) => {
    // Pomocné ovládací prvky (např. vyhledávání v nabídce osob) neukládají
    // žádná data, a proto formulář neoznačují jako neuložený.
    if (event.target.closest?.("[data-form-nondirty]")) return;
    event.target.closest?.("[data-person-form]")?.setAttribute("data-dirty", "true");
  };
  document.body.addEventListener("input", (event) => {
    markPersonFormDirty(event);
    const search = event.target.closest?.("[data-relationship-person-search]");
    if (search) filterRelationshipPersonOptions(search);
  });
  document.body.addEventListener("change", (event) => {
    markPersonFormDirty(event);
    const personSelect = event.target.closest?.("[data-relationship-person-select]");
    if (personSelect) {
      syncRelationshipPersonIdentification(
        personSelect.closest(".relationship-person-picker") ?? document,
      );
    }
  });
  document.body.addEventListener("submit", (event) => {
    event.target.closest?.("[data-person-form]")?.setAttribute("data-submitting", "true");
  });
  document.body.addEventListener("htmx:beforeRequest", (event) => {
    // Pomocné dotazy polí (potvrzení data) nejsou uložením formuláře.
    const form = event.detail.elt;
    if (!form.matches?.("[data-person-form]")) return;
    const button = form.querySelector("[data-person-submit]");
    if (button) button.textContent = button.dataset.loadingLabel;
  });
  const confirmDiscard = () => new Promise((resolve) => {
    const dialog = document.querySelector("#unsaved-dialog");
    if (
      typeof HTMLDialogElement === "undefined"
      || !(dialog instanceof HTMLDialogElement)
    ) {
      resolve(window.confirm("Máte neuložené změny. Chcete je zahodit?"));
      return;
    }
    const finish = () => resolve(dialog.returnValue === "discard");
    dialog.addEventListener("close", finish, { once: true });
    dialog.showModal();
  });
  document.body.addEventListener("htmx:confirm", (event) => {
    const form = dirtyPersonForm();
    if (!form || event.detail.elt === form) return;
    // Dotaz uvnitř formuláře, který mění jen jeho část, nic nezahazuje.
    if (form.contains(event.detail.elt) && form.contains(event.detail.target)) return;
    event.preventDefault();
    confirmDiscard().then((discard) => {
      if (!discard) return;
      form.dataset.dirty = "false";
      event.detail.issueRequest(true);
    });
  });
  window.addEventListener("stemma:confirm-history-discard", (event) => {
    confirmDiscard().then((discard) => {
      if (!discard) return;
      const form = dirtyPersonForm();
      if (form) form.dataset.dirty = "false";
      if (window.stemmaPanelPath) {
        window.history.go(event.detail.delta);
        return;
      }
      window.location.assign(event.detail.targetUrl);
    });
  });
  window.addEventListener("beforeunload", (event) => {
    if (!blockingPersonForm()) return;
    event.preventDefault();
    event.returnValue = "";
  });
}());
