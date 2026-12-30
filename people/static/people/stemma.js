(function () {
  const root = document.documentElement;
  try {
    const storedTheme = window.localStorage.getItem("stemma-theme");
    root.dataset.theme = storedTheme === "light" ? "light" : "dark";
  } catch (error) {
    root.dataset.theme = "dark";
  }

  const themeToggle = document.querySelector("[data-theme-toggle]");
  const updateThemeLabel = () => {
    const isDark = root.dataset.theme === "dark";
    if (!themeToggle) return;
    themeToggle.setAttribute("aria-pressed", String(isDark));
    themeToggle.setAttribute("aria-label", `Přepnout na ${isDark ? "světlý" : "tmavý"} motiv`);
    themeToggle.textContent = isDark ? "Světlý motiv" : "Tmavý motiv";
  };
  updateThemeLabel();

  themeToggle?.addEventListener("click", () => {
    const nextTheme = root.dataset.theme === "dark" ? "light" : "dark";
    root.dataset.theme = nextTheme;
    try {
      window.localStorage.setItem("stemma-theme", nextTheme);
    } catch (error) {
      // The selected theme remains active for the current page.
    }
    updateThemeLabel();
  });

  const appNavigation = document.querySelector("#app-navigation");
  const appMenuToggle = document.querySelector("[data-app-nav-open]");
  const peoplePanel = document.querySelector("#people-panel");
  const listToggle = document.querySelector("[data-person-list-open]");
  const appDrawerQuery = window.matchMedia("(max-width: 64rem)");
  const peopleDrawerQuery = window.matchMedia("(max-width: 44rem)");
  const syncDrawerAccessibility = (panel, isOpen, isDrawer) => {
    if (!panel) return;
    panel.inert = isDrawer && !isOpen;
    if (isDrawer) panel.setAttribute("aria-hidden", String(!isOpen));
    else panel.removeAttribute("aria-hidden");
  };
  const setAppNavigationOpen = (isOpen, { moveFocus = false, returnFocus = false } = {}) => {
    appNavigation?.classList.toggle("is-open", isOpen);
    appMenuToggle?.setAttribute("aria-expanded", String(isOpen));
    if (isOpen) setListOpen(false);
    syncDrawerAccessibility(appNavigation, isOpen, appDrawerQuery.matches);
    if (isOpen && moveFocus) {
      appNavigation?.querySelector("[aria-current='page'], a")?.focus();
    } else if (!isOpen && returnFocus) {
      appMenuToggle?.focus();
    }
  };
  const setListOpen = (isOpen, { moveFocus = false, returnFocus = false } = {}) => {
    peoplePanel?.classList.toggle("is-open", isOpen);
    listToggle?.setAttribute("aria-expanded", String(isOpen));
    if (isOpen) {
      appNavigation?.classList.remove("is-open");
      appMenuToggle?.setAttribute("aria-expanded", "false");
      syncDrawerAccessibility(appNavigation, false, appDrawerQuery.matches);
    }
    syncDrawerAccessibility(peoplePanel, isOpen, peopleDrawerQuery.matches);
    if (isOpen && moveFocus) {
      peoplePanel?.querySelector("[aria-current='page'], a")?.focus();
    } else if (!isOpen && returnFocus) {
      listToggle?.focus();
    }
  };
  setAppNavigationOpen(false);
  setListOpen(peoplePanel?.classList.contains("is-open") ?? false);
  appMenuToggle?.addEventListener(
    "click",
    () => setAppNavigationOpen(
      !appNavigation?.classList.contains("is-open"),
      { moveFocus: true },
    ),
  );
  document.querySelector("[data-app-nav-close]")?.addEventListener(
    "click",
    () => setAppNavigationOpen(false, { returnFocus: true }),
  );
  listToggle?.addEventListener("click", () => setListOpen(
    !peoplePanel?.classList.contains("is-open"),
    { moveFocus: true },
  ));
  document.querySelector("[data-person-list-close]")?.addEventListener(
    "click",
    () => setListOpen(false, { returnFocus: true }),
  );
  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    if (event.target.closest?.("[data-person-search-input], .person-suggestion")) {
      return;
    }
    if (appNavigation?.classList.contains("is-open")) {
      setAppNavigationOpen(false, { returnFocus: true });
    } else if (peoplePanel?.classList.contains("is-open")) {
      setListOpen(false, { returnFocus: true });
    }
  });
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
    setListOpen(peoplePanel?.classList.contains("is-open") ?? false);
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
  const replacePersonBrowserQuery = (element, attribute, query) => {
    const rawUrl = element.getAttribute(attribute);
    if (!rawUrl) return;
    const url = new URL(rawUrl, window.location.origin);
    // Návratový cíl akce (next) nepatří k hledání a musí zůstat zachovaný.
    const next = url.searchParams.get("next");
    url.search = query;
    if (next) url.searchParams.set("next", next);
    element.setAttribute(attribute, `${url.pathname}${url.search}`);
  };
  const syncPersonBrowserContext = () => {
    const query = currentPersonBrowserQuery();
    const currentUrl = new URL(window.location.href);
    currentUrl.search = query;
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
  // Konec období se nabízí jen u typů s rozmezím; vyplněný zůstává vidět,
  // aby se hodnota neodeslala skrytě.
  const syncRelationshipRange = (select) => {
    const supported = select.dataset.rangeTypes.split(" ").includes(select.value);
    select.form?.querySelectorAll("[data-relationship-range]").forEach((block) => {
      block.hidden = !supported && !block.querySelector("input")?.value;
    });
  };
  document.body.addEventListener("change", (event) => {
    const select = event.target.closest?.("[data-relationship-type-select]");
    if (select) syncRelationshipRange(select);
  });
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
    if (target.id === "person-detail") {
      selectCurrentPerson();
      setListOpen(false);
      syncRelationshipPersonIdentification(target);
      target.querySelector("[data-form-error-summary]")?.focus();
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
    const form = detail.querySelector("[data-person-form]");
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
    const form = event.detail.elt.closest?.("[data-person-form]");
    const button = form?.querySelector("[data-person-submit]");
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
      window.location.assign(event.detail.targetUrl);
    });
  });
  window.addEventListener("beforeunload", (event) => {
    if (!blockingPersonForm()) return;
    event.preventDefault();
    event.returnValue = "";
  });
}());
