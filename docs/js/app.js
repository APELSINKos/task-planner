/* Main UI controller for Task Planner web application. */

const PRIORITY_LABELS = {
  high: "Высокий",
  medium: "Средний",
  low: "Низкий",
};

const STATUS_LABELS = {
  todo: "К выполнению",
  in_progress: "В работе",
  done: "Выполнено",
};

const VIEW_LABELS = {
  all: "Все задачи",
  active: "Активные задачи",
  completed: "Выполненные задачи",
  overdue: "Просроченные задачи",
};

const state = {
  user: null,
  showingShowcase: false,
  categories: [],
  tasks: [],
  totalMatchingTasks: 0,
  loadingMoreTasks: false,
  stats: null,
  selectedCategoryId: null,
  statusFilter: "all",
  priorityFilter: "",
  search: "",
  sort: "created_at",
  activeDetailTaskId: null,
  searchTimer: null,
  toastTimer: null,
  workspaceRequestSeq: 0,
  tasksRequestSeq: 0,
  detailRequestSeq: 0,
  sessionRequestSeq: 0,
  pendingRequestedView: null,
  taskModalSessionSeq: 0,
  categoryModalSessionSeq: 0,
  taskModalInitialDueDate: null,
  togglingTaskIds: new Set(),
  workspaceDatesStale: false,
  lastLoadedDate: null,
  lastFocusedElement: null,
  confirmResolver: null,
};

const el = {
  topbar: document.getElementById("topbar"),
  brandLink: document.getElementById("brand-link"),
  topbarAnchors: document.getElementById("topbar-anchors"),
  topbarGuest: document.getElementById("topbar-guest"),
  btnTopbarDemo: document.getElementById("btn-topbar-demo"),
  btnTopbarSignin: document.getElementById("btn-topbar-signin"),
  headerActions: document.getElementById("header-actions"),
  headerUsername: document.getElementById("header-username"),
  btnToggleShowcase: document.getElementById("btn-toggle-showcase"),
  btnLogout: document.getElementById("btn-logout"),
  btnOpenCreate: document.getElementById("btn-open-create"),
  btnOpenCreateMobile: document.getElementById("btn-open-create-mobile"),
  btnEmptyCreate: document.getElementById("btn-empty-create"),
  btnHeroStart: document.getElementById("btn-hero-start"),
  btnSandboxOpen: document.getElementById("btn-sandbox-open"),
  authDemoWrap: document.getElementById("auth-demo-wrap"),
  btnAuthDemo: document.getElementById("btn-auth-demo"),

  globalError: document.getElementById("global-error"),
  globalErrorText: document.getElementById("global-error-text"),
  btnRetry: document.getElementById("btn-retry"),
  globalToast: document.getElementById("global-toast"),
  globalToastText: document.getElementById("global-toast-text"),

  landingView: document.getElementById("landing-view"),
  authView: document.getElementById("auth-view"),
  appView: document.getElementById("app-view"),
  authSegmented: document.getElementById("auth-segmented"),
  tabLogin: document.getElementById("tab-login"),
  tabRegister: document.getElementById("tab-register"),
  authError: document.getElementById("auth-error"),
  authErrorText: document.getElementById("auth-error-text"),
  loginForm: document.getElementById("login-form"),
  loginSubmitBtn: document.querySelector("#login-form button[type='submit']"),
  registerForm: document.getElementById("register-form"),
  registerSubmitBtn: document.querySelector("#register-form button[type='submit']"),

  wsDate: document.getElementById("ws-date"),
  wsGreeting: document.getElementById("ws-greeting"),
  wsProgressLabel: document.getElementById("ws-progress-label"),
  wsProgressFill: document.getElementById("ws-progress-fill"),
  demoModeBanner: document.getElementById("demo-mode-banner"),

  statTotal: document.getElementById("stat-total"),
  statActive: document.getElementById("stat-active"),
  statCompleted: document.getElementById("stat-completed"),
  statOverdue: document.getElementById("stat-overdue"),
  navCountTotal: document.getElementById("nav-count-total"),
  navCountActive: document.getElementById("nav-count-active"),
  navCountCompleted: document.getElementById("nav-count-completed"),
  navCountOverdue: document.getElementById("nav-count-overdue"),

  categoryList: document.getElementById("category-list"),
  categoryForm: document.getElementById("category-form"),
  categorySubmitBtn: document.querySelector("#category-form button[type='submit']"),
  newCategoryName: document.getElementById("new-category-name"),
  newCategoryColor: document.getElementById("new-category-color"),

  mobileCategoryStrip: document.getElementById("mobile-category-strip"),
  btnMobileCatToggle: document.getElementById("btn-mobile-cat-toggle"),
  mobileCatDrawer: document.getElementById("mobile-cat-drawer"),
  mobileCategoryForm: document.getElementById("mobile-category-form"),
  mobileCategorySubmitBtn: document.querySelector("#mobile-category-form button[type='submit']"),
  mobileCategoryName: document.getElementById("mobile-category-name"),
  mobileCategoryColor: document.getElementById("mobile-category-color"),
  mobileCategoryManageList: document.getElementById("mobile-category-manage-list"),

  filterSearch: document.getElementById("filter-search"),
  btnClearSearch: document.getElementById("btn-clear-search"),
  searchKbdHint: document.getElementById("search-kbd-hint"),
  filterStatus: document.getElementById("filter-status"),
  filterPriority: document.getElementById("filter-priority"),
  filterSort: document.getElementById("filter-sort"),
  tasksHeading: document.getElementById("tasks-heading"),
  tasksCount: document.getElementById("tasks-count"),
  btnResetFilters: document.getElementById("btn-reset-filters"),

  tasksLoading: document.getElementById("tasks-loading"),
  tasksEmpty: document.getElementById("tasks-empty"),
  tasksEmptyTitle: document.getElementById("tasks-empty-title"),
  tasksEmptyText: document.getElementById("tasks-empty-text"),
  taskList: document.getElementById("task-list"),
  tasksPagination: document.getElementById("tasks-pagination"),
  btnLoadMore: document.getElementById("btn-load-more"),

  taskModal: document.getElementById("task-modal"),
  taskModalTitle: document.getElementById("task-modal-title"),
  taskFormError: document.getElementById("task-form-error"),
  taskFormErrorText: document.getElementById("task-form-error-text"),
  taskForm: document.getElementById("task-form"),
  taskId: document.getElementById("task-id"),
  taskTitle: document.getElementById("task-title"),
  taskDescription: document.getElementById("task-description"),
  taskCategory: document.getElementById("task-category"),
  taskPriority: document.getElementById("task-priority"),
  taskStatus: document.getElementById("task-status"),
  taskDueDate: document.getElementById("task-due-date"),
  btnSaveTask: document.getElementById("btn-save-task"),

  detailModal: document.getElementById("detail-modal"),
  detailModalTitle: document.getElementById("detail-modal-title"),
  detailError: document.getElementById("detail-error"),
  detailErrorText: document.getElementById("detail-error-text"),
  detailBadges: document.getElementById("detail-badges"),
  detailDescription: document.getElementById("detail-description"),
  detailDates: document.getElementById("detail-dates"),
  detailSubtasksRatio: document.getElementById("detail-subtasks-ratio"),
  detailSubtasksBar: document.getElementById("detail-subtasks-bar"),
  detailSubtasksBarFill: document.getElementById("detail-subtasks-bar-fill"),
  detailSubtaskList: document.getElementById("detail-subtask-list"),
  detailSubtasksEmpty: document.getElementById("detail-subtasks-empty"),
  subtaskForm: document.getElementById("subtask-form"),
  subtaskSubmitBtn: document.querySelector("#subtask-form button[type='submit']"),
  newSubtaskTitle: document.getElementById("new-subtask-title"),
  btnDetailToggle: document.getElementById("btn-detail-toggle"),
  btnDetailEdit: document.getElementById("btn-detail-edit"),

  categoryModal: document.getElementById("category-modal"),
  categoryEditError: document.getElementById("category-edit-error"),
  categoryEditErrorText: document.getElementById("category-edit-error-text"),
  categoryEditForm: document.getElementById("category-edit-form"),
  editCategoryId: document.getElementById("edit-category-id"),
  editCategoryName: document.getElementById("edit-category-name"),
  editCategoryColor: document.getElementById("edit-category-color"),
  editCategoryColorHex: document.getElementById("edit-category-color-hex"),
  btnSaveCategory: document.getElementById("btn-save-category"),

  confirmModal: document.getElementById("confirm-modal"),
  confirmModalTitle: document.getElementById("confirm-modal-title"),
  confirmModalText: document.getElementById("confirm-modal-text"),
  btnConfirmCancel: document.getElementById("btn-confirm-cancel"),
  btnConfirmAccept: document.getElementById("btn-confirm-accept"),
};

function showGlobalError(message) {
  el.globalErrorText.textContent = message;
  el.globalError.hidden = false;
}

function hideGlobalError() {
  el.globalError.hidden = true;
}

function showToast(message, type = "success") {
  el.globalToastText.textContent = message;
  el.globalToast.classList.toggle("toast--error", type === "error");
  el.globalToast.hidden = false;
  clearTimeout(state.toastTimer);
  state.toastTimer = setTimeout(() => {
    el.globalToast.hidden = true;
    el.globalToast.classList.remove("toast--error");
  }, type === "error" ? 4200 : 3000);
}

function resetPasswordVisibility() {
  document.querySelectorAll("[data-toggle-password]").forEach((btn) => {
    const targetId = btn.getAttribute("data-toggle-password");
    const input = targetId ? document.getElementById(targetId) : null;
    if (input) input.type = "password";
    btn.setAttribute("aria-pressed", "false");
    btn.setAttribute("aria-label", "Показать пароль");
    btn.setAttribute("title", "Показать пароль");
  });
}

function flushDemoRecoveryNotice() {
  if (typeof api.consumeRecoveryNotice !== "function") return false;
  const notice = api.consumeRecoveryNotice();
  if (notice) {
    showToast(notice, "error");
    return true;
  }
  return false;
}

function isSameSession(sessionSeq, token) {
  return sessionSeq === state.sessionRequestSeq && api.getToken() === token && Boolean(state.user);
}

let activeTaskRowAnimations = [];

function stopTaskRowMotion() {
  for (const anim of activeTaskRowAnimations) {
    try {
      anim.cancel();
    } catch (_e) {}
  }
  activeTaskRowAnimations = [];
}

function captureTaskRowTops() {
  const tops = new Map();
  if (!el.taskList) return tops;
  stopTaskRowMotion();
  el.taskList.querySelectorAll(".task-row[data-task-id]").forEach((row) => {
    tops.set(row.dataset.taskId, row.getBoundingClientRect().top);
  });
  return tops;
}

function animateSurvivingTaskRows(prevTops) {
  if (!prevTops || prevTops.size === 0 || prefersReducedMotion() || !Element.prototype.animate) {
    return;
  }
  const created = [];
  el.taskList.querySelectorAll(".task-row[data-task-id]").forEach((row) => {
    const prevTop = prevTops.get(row.dataset.taskId);
    if (prevTop === undefined) return;
    const dy = prevTop - row.getBoundingClientRect().top;
    if (Math.abs(dy) < 2 || Math.abs(dy) > 900) return;
    const anim = row.animate(
      [
        { transform: `translate3d(0, ${dy.toFixed(1)}px, 0)` },
        { transform: "translate3d(0, 0, 0)" },
      ],
      { duration: 190, easing: "cubic-bezier(0.22, 1, 0.36, 1)" }
    );
    created.push(anim);
  });
  activeTaskRowAnimations = created;
}

function syncSearchControls() {
  if (!el.filterSearch) return;
  const hasValue = Boolean(el.filterSearch.value);
  if (el.btnClearSearch) {
    el.btnClearSearch.hidden = !hasValue;
  }
  if (el.searchKbdHint) {
    el.searchKbdHint.hidden = hasValue || document.activeElement === el.filterSearch;
  }
}

function showAuthError(message) {
  el.authErrorText.textContent = message;
  el.authError.hidden = false;
}

function hideAuthError() {
  el.authError.hidden = true;
}

function showDetailError(message) {
  if (!el.detailError || !el.detailErrorText) {
    showGlobalError(message);
    return;
  }
  el.detailErrorText.textContent = message;
  el.detailError.hidden = false;
}

function hideDetailError() {
  if (el.detailError) {
    el.detailError.hidden = true;
  }
}

function handleDetailError(err, fallbackMessage = "Произошла ошибка") {
  if (err && err.status === 401) {
    handleApiError(err, fallbackMessage);
    return;
  }
  if (!el.detailModal.hidden && el.detailError) {
    showDetailError(err?.message || fallbackMessage);
    return;
  }
  handleApiError(err, fallbackMessage);
}

function formatDateRu(isoDate) {
  if (!isoDate) return "";
  const parts = isoDate.split("-");
  if (parts.length !== 3) return isoDate;
  return `${parts[2]}.${parts[1]}.${parts[0]}`;
}

function getLocalTodayIso(baseDate = new Date()) {
  if (window.plannerMotion && typeof window.plannerMotion.getLocalIsoDate === "function") {
    return window.plannerMotion.getLocalIsoDate(0, baseDate);
  }
  const y = baseDate.getFullYear();
  const m = String(baseDate.getMonth() + 1).padStart(2, "0");
  const d = String(baseDate.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

function formatDueBadge(task, isDetail = false) {
  if (!task.due_date) return null;
  const formatted = formatDateRu(task.due_date);
  if (task.is_overdue) {
    return {
      text: isDetail ? `Просрочено: ${formatted}` : `Просрочено · ${formatted}`,
      modifier: "chip--overdue",
    };
  }
  if (!task.is_completed && task.due_date === getLocalTodayIso()) {
    return {
      text: isDetail ? `Срок: сегодня (${formatted})` : `Сегодня · ${formatted}`,
      modifier: "chip--today",
    };
  }
  return {
    text: isDetail ? `Срок: ${formatted}` : `До ${formatted}`,
    modifier: "",
  };
}

function createEditPencilSvg() {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 20 20");
  svg.setAttribute("width", "15");
  svg.setAttribute("height", "15");
  svg.setAttribute("fill", "none");
  svg.setAttribute("stroke", "currentColor");
  svg.setAttribute("stroke-width", "1.8");
  svg.setAttribute("stroke-linecap", "round");
  svg.setAttribute("stroke-linejoin", "round");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  path.setAttribute("d", "M13.5 3.5l3 3L7 16H4v-3l9.5-9.5z");
  svg.appendChild(path);
  return svg;
}

function createInkCheckbox(checked, ariaLabel, onChange) {
  const wrap = document.createElement("label");
  wrap.className = "ink-check";

  const input = document.createElement("input");
  input.type = "checkbox";
  input.className = "ink-check__input";
  input.checked = Boolean(checked);
  if (ariaLabel) {
    input.setAttribute("aria-label", ariaLabel);
  }
  input.addEventListener("change", () => onChange(input));

  const box = document.createElement("span");
  box.className = "ink-check__box";
  box.setAttribute("aria-hidden", "true");

  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 16 16");
  svg.setAttribute("class", "ink-check__svg");

  const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  path.setAttribute("class", "ink-check__path");
  path.setAttribute("pathLength", "1");
  path.setAttribute("d", "M3 8.5 L6.5 12 L13 4.5");

  svg.appendChild(path);
  box.appendChild(svg);
  wrap.appendChild(input);
  wrap.appendChild(box);
  return { wrap, input };
}

function setAuthTab(mode, focusTab = false) {
  resetPasswordVisibility();
  const isLogin = mode === "login";
  el.authSegmented.setAttribute("data-active-index", isLogin ? "0" : "1");
  el.tabLogin.classList.toggle("segmented__btn--active", isLogin);
  el.tabRegister.classList.toggle("segmented__btn--active", !isLogin);
  el.tabLogin.setAttribute("aria-selected", String(isLogin));
  el.tabRegister.setAttribute("aria-selected", String(!isLogin));
  el.tabLogin.setAttribute("tabindex", isLogin ? "0" : "-1");
  el.tabRegister.setAttribute("tabindex", isLogin ? "-1" : "0");
  el.loginForm.hidden = !isLogin;
  el.registerForm.hidden = isLogin;
  hideAuthError();
  if (focusTab) {
    (isLogin ? el.tabLogin : el.tabRegister).focus();
  }
}

function prefersReducedMotion() {
  return Boolean(
    window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches
  );
}

function scrollToAuth() {
  if (el.authView) {
    const reduceMotion = prefersReducedMotion();
    const scrollTarget = el.authView.querySelector(".auth-card") || el.authView;
    scrollTarget.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "center" });
    setTimeout(() => {
      const targetInput = el.loginForm.hidden
        ? document.getElementById("reg-username")
        : document.getElementById("login-identifier");
      if (targetInput) {
        targetInput.focus();
      }
    }, reduceMotion ? 0 : 420);
  }
}

function updateTopbarMode() {
  const isLoggedIn = Boolean(state.user);
  const onLanding = !isLoggedIn || state.showingShowcase;

  if (el.topbar) {
    el.topbar.classList.toggle("topbar--authed", isLoggedIn);
  }
  el.landingView.hidden = !onLanding;
  el.appView.hidden = onLanding;
  el.topbarAnchors.hidden = !onLanding;
  el.topbarGuest.hidden = isLoggedIn;
  el.headerActions.hidden = !isLoggedIn;
  el.authView.hidden = isLoggedIn;

  if (isLoggedIn) {
    el.headerUsername.textContent = state.user.username;
    el.btnToggleShowcase.textContent = state.showingShowcase ? "К задачам" : "Обзор";
    el.btnHeroStart.textContent = "Перейти к задачам";
  } else {
    el.btnHeroStart.textContent = api.isDemoMode
      ? "Открыть демо-планировщик"
      : "Открыть планировщик";
  }

  if (window.plannerMotion) {
    requestAnimationFrame(() => {
      if (window.plannerMotion.storyController) {
        window.plannerMotion.storyController.refresh();
      }
      if (window.plannerMotion.constellationController) {
        window.plannerMotion.constellationController.refresh();
      }
    });
  }
}

function clearWorkspaceUi() {
  clearTimeout(state.searchTimer);
  stopTaskRowMotion();
  state.categories = [];
  state.tasks = [];
  state.totalMatchingTasks = 0;
  state.loadingMoreTasks = false;
  state.stats = null;
  state.activeDetailTaskId = null;
  state.workspaceRequestSeq += 1;
  state.tasksRequestSeq += 1;
  state.detailRequestSeq += 1;
  state.taskModalSessionSeq += 1;
  state.categoryModalSessionSeq += 1;
  state.taskModalInitialDueDate = null;
  state.togglingTaskIds.clear();
  state.workspaceDatesStale = false;
  state.lastLoadedDate = null;

  el.taskList.innerHTML = "";
  el.taskList.setAttribute("aria-busy", "false");
  if (el.tasksCount) {
    el.tasksCount.textContent = "";
  }
  el.categoryList.innerHTML = "";
  el.mobileCategoryStrip.innerHTML = "";
  if (el.categoryForm) {
    el.categoryForm.reset();
    if (el.newCategoryColor) el.newCategoryColor.value = "#0b6a55";
  }
  if (el.mobileCategoryForm) {
    el.mobileCategoryForm.reset();
    if (el.mobileCategoryColor) el.mobileCategoryColor.value = "#0b6a55";
  }
  if (el.mobileCategoryManageList) {
    el.mobileCategoryManageList.innerHTML = "";
    el.mobileCategoryManageList.hidden = true;
  }
  if (el.mobileCatDrawer) {
    el.mobileCatDrawer.hidden = true;
    el.btnMobileCatToggle.setAttribute("aria-expanded", "false");
  }
  if (el.taskCategory) {
    el.taskCategory.innerHTML = "";
    const noneOpt = document.createElement("option");
    noneOpt.value = "";
    noneOpt.textContent = "Без категории";
    el.taskCategory.appendChild(noneOpt);
  }
  if (el.taskForm) {
    el.taskForm.reset();
    el.taskId.value = "";
    el.taskFormError.hidden = true;
  }
  if (el.categoryEditForm) {
    el.categoryEditForm.reset();
    el.editCategoryId.value = "";
    el.categoryEditError.hidden = true;
  }
  el.detailModalTitle.textContent = "";
  hideDetailError();
  el.detailBadges.innerHTML = "";
  el.detailDescription.textContent = "";
  el.detailDates.textContent = "";
  el.detailSubtaskList.innerHTML = "";
  el.detailSubtasksRatio.textContent = "";
  el.detailSubtasksBar.hidden = true;
  el.detailSubtasksBarFill.style.transform = "scaleX(0)";
  el.detailSubtasksEmpty.hidden = true;
  el.newSubtaskTitle.value = "";

  el.tasksLoading.hidden = true;
  el.tasksEmpty.hidden = true;
  if (el.tasksPagination) el.tasksPagination.hidden = true;
  if (el.btnLoadMore) el.btnLoadMore.disabled = false;

  el.statTotal.textContent = "0";
  el.statActive.textContent = "0";
  el.statCompleted.textContent = "0";
  el.statOverdue.textContent = "0";
  el.navCountTotal.textContent = "0";
  el.navCountActive.textContent = "0";
  el.navCountCompleted.textContent = "0";
  el.navCountOverdue.textContent = "0";
  el.wsProgressLabel.textContent = "0 из 0 выполнено";
  el.wsProgressFill.style.transform = "scaleX(0)";
  el.headerUsername.textContent = "";
  el.wsGreeting.textContent = "Мои задачи";
}

function showAuthView(message = "", focusAuth = false) {
  state.sessionRequestSeq += 1;
  state.user = null;
  state.showingShowcase = true;
  closeAllModals();
  clearWorkspaceUi();
  resetPasswordVisibility();
  if (el.loginForm) el.loginForm.reset();
  if (el.registerForm) el.registerForm.reset();
  hideGlobalError();
  updateTopbarMode();
  if (message) {
    showAuthError(message);
  }
  if (focusAuth) {
    scrollToAuth();
  } else {
    window.scrollTo({ top: 0, behavior: "auto" });
  }
}

function showAppView({ autoLoad = true } = {}) {
  state.showingShowcase = false;
  updateTopbarMode();
  if (window.plannerMotion && typeof window.plannerMotion.syncLiveDates === "function") {
    window.plannerMotion.syncLiveDates();
  } else if (el.wsDate && window.plannerMotion) {
    el.wsDate.textContent = window.plannerMotion.formatRussianToday();
  }
  if (el.wsGreeting && state.user) {
    el.wsGreeting.textContent = `Здравствуйте, ${state.user.username}`;
  }
  window.scrollTo({ top: 0, behavior: "auto" });
  const todayIso = getLocalTodayIso();
  if (state.user && autoLoad && !state.lastLoadedDate) {
    loadWorkspace();
  } else if (
    state.user &&
    (state.workspaceDatesStale || (state.lastLoadedDate && state.lastLoadedDate !== todayIso))
  ) {
    loadTasks();
  }
}

function handleApiError(err, fallbackMessage = "Произошла ошибка") {
  if (err && err.status === 401) {
    api.setToken(null);
    resetFilters();
    closeAllModals();
    showAuthView("Сессия истекла. Пожалуйста, войдите снова.", true);
    return;
  }
  showGlobalError(err?.message || fallbackMessage);
}

const modalReturnFocus = new WeakMap();
const modalReturnFocusKey = new WeakMap();

function getTopOpenModal() {
  if (!el.confirmModal.hidden) return el.confirmModal;
  if (el.categoryModal && !el.categoryModal.hidden) return el.categoryModal;
  if (!el.taskModal.hidden) return el.taskModal;
  if (!el.detailModal.hidden) return el.detailModal;
  return null;
}

function getFocusableElements(container) {
  const selector =
    'a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';
  return Array.from(container.querySelectorAll(selector)).filter((node) => {
    if (node.closest("[hidden]")) return false;
    const style = window.getComputedStyle(node);
    return style.display !== "none" && style.visibility !== "hidden";
  });
}

function openModal(modalElement) {
  if (modalElement !== el.detailModal) {
    state.detailRequestSeq += 1;
  }
  if (document.activeElement instanceof HTMLElement && !modalElement.contains(document.activeElement)) {
    modalReturnFocus.set(modalElement, document.activeElement);
    const stableKey =
      document.activeElement.dataset.focusKey
        ? { attr: "data-focus-key", value: document.activeElement.dataset.focusKey }
        : document.activeElement.dataset.catFocusKey
          ? { attr: "data-cat-focus-key", value: document.activeElement.dataset.catFocusKey }
          : null;
    if (stableKey) {
      modalReturnFocusKey.set(modalElement, stableKey);
    } else {
      modalReturnFocusKey.delete(modalElement);
    }
    state.lastFocusedElement = document.activeElement;
  }
  modalElement.hidden = false;
  document.body.style.overflow = "hidden";
}

function closeModal(modalElement) {
  if (!modalElement || modalElement.hidden) return;
  if (document.activeElement instanceof HTMLElement && modalElement.contains(document.activeElement)) {
    document.activeElement.blur();
  }
  modalElement.hidden = true;

  if (modalElement === el.taskModal) {
    state.taskModalSessionSeq += 1;
    state.taskModalInitialDueDate = null;
  }

  if (modalElement === el.categoryModal) {
    state.categoryModalSessionSeq += 1;
  }

  if (modalElement === el.detailModal) {
    state.detailRequestSeq += 1;
    state.activeDetailTaskId = null;
  }

  if (modalElement === el.confirmModal && state.confirmResolver) {
    const resolve = state.confirmResolver;
    state.confirmResolver = null;
    resolve(false);
  }

  let returnTarget = modalReturnFocus.get(modalElement) || state.lastFocusedElement;
  const savedKey = modalReturnFocusKey.get(modalElement);
  modalReturnFocus.delete(modalElement);
  modalReturnFocusKey.delete(modalElement);

  if (
    (!returnTarget || !document.contains(returnTarget) || returnTarget.closest("[hidden]")) &&
    savedKey
  ) {
    const rebuilt = document.querySelector(`[${savedKey.attr}="${CSS.escape(savedKey.value)}"]`);
    if (rebuilt instanceof HTMLElement && !rebuilt.disabled && !rebuilt.closest("[hidden]")) {
      returnTarget = rebuilt;
    }
  }

  if (
    el.taskModal.hidden &&
    el.detailModal.hidden &&
    el.confirmModal.hidden &&
    (!el.categoryModal || el.categoryModal.hidden)
  ) {
    document.body.style.overflow = "";
    state.lastFocusedElement = null;
  }
  if (
    returnTarget &&
    returnTarget !== document.body &&
    document.contains(returnTarget) &&
    !returnTarget.closest("[hidden]")
  ) {
    returnTarget.focus({ preventScroll: true });
  }
}

function closeAllModals() {
  closeModal(el.confirmModal);
  if (el.categoryModal) closeModal(el.categoryModal);
  closeModal(el.taskModal);
  closeModal(el.detailModal);
}

function askConfirm(title, message, acceptLabel = "Удалить") {
  if (state.confirmResolver) {
    state.confirmResolver(false);
    state.confirmResolver = null;
  }
  el.confirmModalTitle.textContent = title;
  el.confirmModalText.textContent = message;
  el.btnConfirmAccept.textContent = acceptLabel;
  openModal(el.confirmModal);
  el.btnConfirmCancel.focus();

  return new Promise((resolve) => {
    state.confirmResolver = resolve;
  });
}

function resetFilters() {
  clearTimeout(state.searchTimer);
  state.selectedCategoryId = null;
  state.statusFilter = "all";
  state.priorityFilter = "";
  state.search = "";
  state.sort = "created_at";
  el.filterSearch.value = "";
  syncSearchControls();
  el.filterStatus.value = "all";
  el.filterPriority.value = "";
  el.filterSort.value = "created_at";
  syncActiveFiltersUi();
}

function hasActiveFilters() {
  return (
    state.selectedCategoryId !== null ||
    state.statusFilter !== "all" ||
    Boolean(state.priorityFilter) ||
    Boolean(state.search.trim())
  );
}

function syncActiveFiltersUi() {
  el.filterStatus.value = state.statusFilter;

  document.querySelectorAll("[data-smart]").forEach((btn) => {
    const val = btn.getAttribute("data-smart");
    const active = state.statusFilter === val && state.selectedCategoryId === null;
    btn.classList.toggle("smart-nav__item--active", active);
    btn.setAttribute("aria-pressed", String(active));
  });

  document.querySelectorAll("[data-metric-filter]").forEach((cell) => {
    const val = cell.getAttribute("data-metric-filter");
    const active = state.statusFilter === val;
    cell.classList.toggle("metrics__cell--active", active);
    cell.setAttribute("aria-pressed", String(active));
  });

  let heading = VIEW_LABELS[state.statusFilter] || "Все задачи";
  if (state.selectedCategoryId !== null) {
    const cat = state.categories.find((c) => c.id === state.selectedCategoryId);
    if (cat) {
      heading = state.statusFilter === "all" ? cat.name : `${cat.name} · ${heading.toLowerCase()}`;
    }
  }
  el.tasksHeading.textContent = heading;
  el.btnResetFilters.hidden = !hasActiveFilters();
}

function renderStats() {
  if (!state.stats) return;
  const { total, active, completed, overdue } = state.stats;
  el.statTotal.textContent = String(total);
  el.statActive.textContent = String(active);
  el.statCompleted.textContent = String(completed);
  el.statOverdue.textContent = String(overdue);

  el.navCountTotal.textContent = String(total);
  el.navCountActive.textContent = String(active);
  el.navCountCompleted.textContent = String(completed);
  el.navCountOverdue.textContent = String(overdue);

  const ratio = total > 0 ? completed / total : 0;
  el.wsProgressLabel.textContent =
    total > 0
      ? `Выполнено ${completed} из ${total} (${Math.round(ratio * 100)}%)`
      : "Задач пока нет";
  el.wsProgressFill.style.transform = `scaleX(${ratio.toFixed(4)})`;
}

function renderCategories({ scrollMobile = false } = {}) {
  let focusedCatKey = null;
  let focusedZone = null;
  let focusedIdx = -1;
  const activeEl = document.activeElement;
  if (activeEl instanceof HTMLElement && !activeEl.disabled) {
    if (el.categoryList.contains(activeEl)) {
      focusedZone = "desk";
      focusedCatKey = activeEl.dataset.catFocusKey || null;
      const rowEl = activeEl.closest(".category-list__row");
      if (rowEl) focusedIdx = Array.prototype.indexOf.call(el.categoryList.children, rowEl);
    } else if (el.mobileCategoryStrip.contains(activeEl)) {
      focusedZone = "mob";
      focusedCatKey = activeEl.dataset.catFocusKey || null;
      focusedIdx = Array.prototype.indexOf.call(el.mobileCategoryStrip.children, activeEl);
    } else if (el.mobileCategoryManageList && el.mobileCategoryManageList.contains(activeEl)) {
      focusedZone = "mob-manage";
      focusedCatKey = activeEl.dataset.catFocusKey || null;
      const itemEl = activeEl.closest(".mobile-cat-drawer__item");
      if (itemEl) {
        focusedIdx = Array.prototype.indexOf.call(el.mobileCategoryManageList.children, itemEl);
      }
    }
  }

  // Desktop sidebar list
  el.categoryList.innerHTML = "";
  const allItem = document.createElement("li");
  allItem.className = "category-list__row";
  const allBtn = document.createElement("button");
  allBtn.type = "button";
  allBtn.className = `category-list__btn ${state.selectedCategoryId === null ? "category-list__btn--all-active" : ""}`;
  allBtn.setAttribute("aria-pressed", String(state.selectedCategoryId === null));
  allBtn.dataset.catFocusKey = "desk:all";
  allBtn.textContent = "Все категории";
  allBtn.addEventListener("click", () => {
    state.selectedCategoryId = null;
    renderCategories();
    syncActiveFiltersUi();
    loadTasks();
  });
  allItem.appendChild(allBtn);
  el.categoryList.appendChild(allItem);

  // Mobile horizontal strip & mobile drawer manage list
  el.mobileCategoryStrip.innerHTML = "";
  if (el.mobileCategoryManageList) {
    el.mobileCategoryManageList.innerHTML = "";
    el.mobileCategoryManageList.hidden = state.categories.length === 0;
  }
  const allPill = document.createElement("button");
  allPill.type = "button";
  allPill.className = `cat-pill ${state.selectedCategoryId === null ? "cat-pill--active" : ""}`;
  allPill.setAttribute("aria-pressed", String(state.selectedCategoryId === null));
  allPill.dataset.catFocusKey = "mob:all";
  allPill.textContent = "Все";
  allPill.addEventListener("click", () => {
    state.selectedCategoryId = null;
    renderCategories({ scrollMobile: true });
    syncActiveFiltersUi();
    loadTasks();
  });
  el.mobileCategoryStrip.appendChild(allPill);

  for (const cat of state.categories) {
    // Sidebar item
    const li = document.createElement("li");
    li.className = "category-list__row";

    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `category-list__btn ${state.selectedCategoryId === cat.id ? "category-list__btn--active" : ""}`;
    btn.setAttribute("aria-pressed", String(state.selectedCategoryId === cat.id));
    btn.dataset.catFocusKey = `desk:cat:${cat.id}`;

    const dot = document.createElement("span");
    dot.className = "category-list__dot";
    dot.style.backgroundColor = cat.color;
    dot.setAttribute("aria-hidden", "true");

    const label = document.createElement("span");
    label.className = "category-list__name";
    label.textContent = cat.name;

    btn.appendChild(dot);
    btn.appendChild(label);
    btn.addEventListener("click", () => {
      state.selectedCategoryId = cat.id;
      renderCategories();
      syncActiveFiltersUi();
      loadTasks();
    });

    const actionsWrap = document.createElement("div");
    actionsWrap.className = "category-list__actions";

    const editBtn = document.createElement("button");
    editBtn.type = "button";
    editBtn.className = "icon-btn icon-btn--quiet";
    editBtn.dataset.catFocusKey = `desk:edit:${cat.id}`;
    editBtn.setAttribute("aria-label", `Изменить категорию ${cat.name}`);
    editBtn.title = "Изменить категорию";
    editBtn.appendChild(createEditPencilSvg());
    editBtn.addEventListener("click", () => openCategoryModal(cat));

    const delBtn = document.createElement("button");
    delBtn.type = "button";
    delBtn.className = "icon-btn icon-btn--quiet";
    delBtn.dataset.catFocusKey = `desk:del:${cat.id}`;
    delBtn.textContent = "×";
    delBtn.setAttribute("aria-label", `Удалить категорию ${cat.name}`);
    delBtn.addEventListener("click", () => handleDeleteCategory(cat));

    actionsWrap.appendChild(editBtn);
    actionsWrap.appendChild(delBtn);
    li.appendChild(btn);
    li.appendChild(actionsWrap);
    el.categoryList.appendChild(li);

    // Mobile pill
    const pill = document.createElement("button");
    pill.type = "button";
    pill.className = `cat-pill ${state.selectedCategoryId === cat.id ? "cat-pill--active" : ""}`;
    pill.setAttribute("aria-pressed", String(state.selectedCategoryId === cat.id));
    pill.dataset.catFocusKey = `mob:cat:${cat.id}`;
    const pDot = document.createElement("span");
    pDot.className = "category-list__dot";
    pDot.style.backgroundColor = cat.color;
    pDot.setAttribute("aria-hidden", "true");
    pill.appendChild(pDot);
    pill.appendChild(document.createTextNode(cat.name));
    pill.addEventListener("click", () => {
      state.selectedCategoryId = cat.id;
      renderCategories({ scrollMobile: true });
      syncActiveFiltersUi();
      loadTasks();
    });
    el.mobileCategoryStrip.appendChild(pill);

    // Mobile drawer delete item
    if (el.mobileCategoryManageList) {
      const mLi = document.createElement("li");
      mLi.className = "mobile-cat-drawer__item";
      const mDot = document.createElement("span");
      mDot.className = "category-list__dot";
      mDot.style.backgroundColor = cat.color;
      mDot.setAttribute("aria-hidden", "true");
      const mName = document.createElement("span");
      mName.textContent = cat.name;
      const mActions = document.createElement("div");
      mActions.className = "category-list__actions";
      const mEdit = document.createElement("button");
      mEdit.type = "button";
      mEdit.className = "icon-btn icon-btn--quiet";
      mEdit.dataset.catFocusKey = `mob:edit:${cat.id}`;
      mEdit.setAttribute("aria-label", `Изменить категорию ${cat.name}`);
      mEdit.title = "Изменить категорию";
      mEdit.appendChild(createEditPencilSvg());
      mEdit.addEventListener("click", () => openCategoryModal(cat));
      const mDel = document.createElement("button");
      mDel.type = "button";
      mDel.className = "icon-btn icon-btn--quiet mobile-cat-drawer__del";
      mDel.dataset.catFocusKey = `mob:del:${cat.id}`;
      mDel.textContent = "×";
      mDel.setAttribute("aria-label", `Удалить категорию ${cat.name}`);
      mDel.addEventListener("click", () => handleDeleteCategory(cat));
      mActions.appendChild(mEdit);
      mActions.appendChild(mDel);
      mLi.appendChild(mDot);
      mLi.appendChild(mName);
      mLi.appendChild(mActions);
      el.mobileCategoryManageList.appendChild(mLi);
    }
  }

  // Sync category options inside task modal select
  const currentVal = el.taskCategory.value;
  el.taskCategory.innerHTML = "";
  const noneOpt = document.createElement("option");
  noneOpt.value = "";
  noneOpt.textContent = "Без категории";
  el.taskCategory.appendChild(noneOpt);

  for (const cat of state.categories) {
    const opt = document.createElement("option");
    opt.value = String(cat.id);
    opt.textContent = cat.name;
    el.taskCategory.appendChild(opt);
  }
  el.taskCategory.value = currentVal;

  if (scrollMobile && el.mobileCategoryStrip) {
    const activeMobilePill = el.mobileCategoryStrip.querySelector(".cat-pill--active");
    if (activeMobilePill) {
      const strip = el.mobileCategoryStrip;
      const targetLeft =
        activeMobilePill.offsetLeft - Math.max(0, (strip.clientWidth - activeMobilePill.offsetWidth) / 2);
      strip.scrollLeft = Math.max(0, targetLeft);
    }
  }

  if (focusedZone && !el.appView.hidden && !getTopOpenModal()) {
    const container =
      focusedZone === "desk"
        ? el.categoryList
        : focusedZone === "mob"
          ? el.mobileCategoryStrip
          : el.mobileCategoryManageList;
    if (container) {
      const exact = focusedCatKey
        ? container.querySelector(`[data-cat-focus-key="${focusedCatKey}"]`)
        : null;
      if (exact && !exact.disabled) {
        exact.focus({ preventScroll: true });
      } else if (focusedZone === "desk") {
        const isDel = Boolean(focusedCatKey && focusedCatKey.startsWith("desk:del:"));
        const candidates = isDel
          ? container.querySelectorAll('[data-cat-focus-key^="desk:del:"]:not([disabled])')
          : container.querySelectorAll(".category-list__btn:not([disabled])");
        if (candidates.length > 0) {
          const idx = Math.max(0, Math.min(isDel ? focusedIdx - 1 : focusedIdx, candidates.length - 1));
          candidates[idx].focus({ preventScroll: true });
        } else {
          allBtn.focus({ preventScroll: true });
        }
      } else if (focusedZone === "mob") {
        const pills = container.querySelectorAll(".cat-pill:not([disabled])");
        if (pills.length > 0) {
          const idx = Math.max(0, Math.min(focusedIdx, pills.length - 1));
          pills[idx].focus({ preventScroll: true });
        }
      } else if (focusedZone === "mob-manage") {
        const delBtns = container.querySelectorAll(".mobile-cat-drawer__del:not([disabled])");
        if (delBtns.length > 0) {
          const idx = Math.max(0, Math.min(focusedIdx, delBtns.length - 1));
          delBtns[idx].focus({ preventScroll: true });
        } else if (el.mobileCategoryName && !el.mobileCatDrawer.hidden) {
          el.mobileCategoryName.focus({ preventScroll: true });
        }
      }
    }
  }
}

function createChip(text, modifier = "", dotColor = null) {
  const span = document.createElement("span");
  span.className = modifier ? `chip ${modifier}` : "chip";
  if (dotColor) {
    const dot = document.createElement("span");
    dot.className = "category-list__dot";
    dot.style.backgroundColor = dotColor;
    dot.setAttribute("aria-hidden", "true");
    span.appendChild(dot);
  }
  span.appendChild(document.createTextNode(text));
  return span;
}

function renderTasks({ animate = false } = {}) {
  const prevRowTops = animate ? captureTaskRowTops() : null;
  let focusedKey = null;
  let focusedRowIdx = -1;
  const activeEl = document.activeElement;
  if (activeEl instanceof HTMLElement && !activeEl.disabled && el.taskList.contains(activeEl)) {
    focusedKey = activeEl.dataset.focusKey || null;
    const rowEl = activeEl.closest(".task-row");
    if (rowEl) {
      focusedRowIdx = Array.prototype.indexOf.call(el.taskList.children, rowEl);
    }
  }

  el.taskList.innerHTML = "";

  if (el.tasksCount) {
    if (state.stats) {
      const total = state.stats.total;
      const shown = state.tasks.length;
      const matched = Math.max(shown, state.totalMatchingTasks || shown);
      if (total === 0) {
        el.tasksCount.textContent = "";
      } else if (hasActiveFilters()) {
        el.tasksCount.textContent =
          matched > shown
            ? `Показано ${shown} из ${matched} найденных`
            : `Найдено ${matched} из ${total}`;
      } else {
        el.tasksCount.textContent = `Показано ${shown} из ${total}`;
      }
    } else {
      el.tasksCount.textContent = "";
    }
  }

  if (el.tasksPagination) {
    const hasMore = state.tasks.length > 0 && state.tasks.length < state.totalMatchingTasks;
    el.tasksPagination.hidden = !hasMore;
    if (el.btnLoadMore && hasMore) {
      const remaining = state.totalMatchingTasks - state.tasks.length;
      el.btnLoadMore.textContent = `Показать ещё (осталось ${remaining})`;
      el.btnLoadMore.disabled = state.loadingMoreTasks;
    }
  }

  if (state.tasks.length === 0) {
    el.tasksEmpty.hidden = false;
    if (hasActiveFilters()) {
      el.tasksEmptyTitle.textContent = "Ничего не найдено";
      el.tasksEmptyText.textContent = "Попробуйте ослабить фильтры или создайте новую задачу.";
    } else {
      el.tasksEmptyTitle.textContent = "Список задач пока пуст";
      el.tasksEmptyText.textContent = "Добавьте первую задачу, чтобы наметить план на день.";
    }
    if (focusedKey && !el.appView.hidden && el.btnEmptyCreate && !el.tasksEmpty.hidden) {
      el.btnEmptyCreate.focus({ preventScroll: true });
    }
    return;
  }
  el.tasksEmpty.hidden = true;

  state.tasks.forEach((task) => {
    const li = document.createElement("li");
    const prioClass = `task-row--prio-${task.priority || "medium"}`;
    li.className = `task-row ${prioClass} ${task.is_completed ? "task-row--completed" : ""}`;
    li.dataset.taskId = String(task.id);

    const mainRow = document.createElement("div");
    mainRow.className = "task-row__main";

    const { wrap: checkWrap, input: checkInput } = createInkCheckbox(
      task.is_completed,
      `Отметить задачу «${task.title}» выполненной`,
      (checkboxEl) => handleToggleTask(task.id, checkboxEl)
    );
    checkInput.dataset.taskCheck = String(task.id);
    checkInput.dataset.focusKey = `task:${task.id}:check`;
    checkInput.disabled = state.togglingTaskIds.has(task.id);

    const content = document.createElement("div");
    content.className = "task-row__content";

    const titleBtn = document.createElement("button");
    titleBtn.type = "button";
    titleBtn.className = "task-row__title-btn";
    titleBtn.dataset.focusKey = `task:${task.id}:title`;
    titleBtn.textContent = task.title;
    titleBtn.addEventListener("click", () => openDetailModal(task.id));
    content.appendChild(titleBtn);

    if (task.description) {
      const desc = document.createElement("p");
      desc.className = "task-row__desc";
      desc.textContent =
        task.description.length > 140 ? `${task.description.slice(0, 140)}…` : task.description;
      content.appendChild(desc);
    }

    const meta = document.createElement("div");
    meta.className = "task-row__meta";

    meta.appendChild(
      createChip(PRIORITY_LABELS[task.priority] || task.priority, `chip--prio-${task.priority}`)
    );
    meta.appendChild(createChip(STATUS_LABELS[task.status] || task.status));

    if (task.category) {
      meta.appendChild(createChip(task.category.name, "", task.category.color));
    }

    const dueBadge = formatDueBadge(task, false);
    if (dueBadge) {
      meta.appendChild(createChip(dueBadge.text, dueBadge.modifier));
    }

    if (task.subtasks && task.subtasks.length > 0) {
      const doneCount = task.subtasks.filter((s) => s.is_completed).length;
      meta.appendChild(createChip(`Подзадачи: ${doneCount}/${task.subtasks.length}`));
    }

    content.appendChild(meta);
    mainRow.appendChild(checkWrap);
    mainRow.appendChild(content);

    const actions = document.createElement("div");
    actions.className = "task-row__actions";

    const detailBtn = document.createElement("button");
    detailBtn.type = "button";
    detailBtn.className = "btn btn--secondary btn--compact";
    detailBtn.dataset.focusKey = `task:${task.id}:detail`;
    detailBtn.textContent = "Подробнее";
    detailBtn.setAttribute("aria-label", `Подробнее о задаче «${task.title}»`);
    detailBtn.addEventListener("click", () => openDetailModal(task.id));

    const editBtn = document.createElement("button");
    editBtn.type = "button";
    editBtn.className = "btn btn--ghost btn--compact";
    editBtn.dataset.focusKey = `task:${task.id}:edit`;
    editBtn.textContent = "Изменить";
    editBtn.setAttribute("aria-label", `Изменить задачу «${task.title}»`);
    editBtn.addEventListener("click", () => openTaskModal(task));

    const delBtn = document.createElement("button");
    delBtn.type = "button";
    delBtn.className = "btn btn--danger-ghost btn--compact";
    delBtn.dataset.focusKey = `task:${task.id}:delete`;
    delBtn.textContent = "Удалить";
    delBtn.setAttribute("aria-label", `Удалить задачу «${task.title}»`);
    delBtn.addEventListener("click", () => handleDeleteTask(task));

    actions.appendChild(detailBtn);
    actions.appendChild(editBtn);
    actions.appendChild(delBtn);

    li.appendChild(mainRow);
    li.appendChild(actions);
    el.taskList.appendChild(li);
  });

  if (animate) {
    animateSurvivingTaskRows(prevRowTops);
  }

  if (focusedKey && !el.appView.hidden) {
    const exact = el.taskList.querySelector(`[data-focus-key="${focusedKey}"]`);
    if (exact && !exact.disabled) {
      exact.focus({ preventScroll: true });
    } else {
      const remaining = el.taskList.querySelectorAll("[data-task-check]:not([disabled])");
      if (remaining.length > 0) {
        const fallbackIdx = Math.max(0, Math.min(focusedRowIdx, remaining.length - 1));
        remaining[fallbackIdx].focus({ preventScroll: true });
      }
    }
  }
}

async function loadWorkspace() {
  hideGlobalError();
  const isInitialLoad = !state.lastLoadedDate && state.tasks.length === 0;
  if (isInitialLoad) {
    el.tasksLoading.hidden = false;
    el.tasksEmpty.hidden = true;
  }
  const workspaceSeq = ++state.workspaceRequestSeq;
  const sessionSeq = state.sessionRequestSeq;
  const token = api.getToken();
  try {
    const categories = await api.getCategories();
    if (workspaceSeq !== state.workspaceRequestSeq || !isSameSession(sessionSeq, token)) {
      return;
    }
    state.categories = categories;
    if (
      state.selectedCategoryId !== null &&
      !state.categories.some((c) => c.id === state.selectedCategoryId)
    ) {
      state.selectedCategoryId = null;
    }
    renderCategories();
    syncActiveFiltersUi();
    await loadTasks({ animate: !isInitialLoad });
  } catch (err) {
    if (workspaceSeq !== state.workspaceRequestSeq || !isSameSession(sessionSeq, token)) {
      return;
    }
    el.tasksLoading.hidden = true;
    handleApiError(err, "Не удалось загрузить рабочую область");
  }
}

async function loadTasks({ animate = false } = {}) {
  hideGlobalError();
  const isInitialLoad = !state.lastLoadedDate && state.tasks.length === 0;
  if (isInitialLoad) {
    el.tasksLoading.hidden = false;
    el.tasksEmpty.hidden = true;
  } else {
    el.taskList.setAttribute("aria-busy", "true");
  }

  const requestSeq = ++state.tasksRequestSeq;
  const sessionSeq = state.sessionRequestSeq;
  const token = api.getToken();
  const todayIso = getLocalTodayIso();
  const params = {
    sort: state.sort,
    search: state.search,
    today: todayIso,
  };
  if (state.statusFilter === "active") {
    params.completed = false;
  } else if (state.statusFilter === "overdue") {
    params.overdue = true;
  } else if (state.statusFilter === "completed") {
    params.completed = true;
  }
  if (state.priorityFilter) params.priority = state.priorityFilter;
  if (state.selectedCategoryId !== null) params.category_id = state.selectedCategoryId;

  try {
    const [rawTasks, stats] = await Promise.all([api.getTasks(params), api.getStats(todayIso)]);
    if (requestSeq !== state.tasksRequestSeq || !isSameSession(sessionSeq, token)) {
      return;
    }
    state.tasks = rawTasks;
    state.totalMatchingTasks =
      typeof api.lastTasksTotalCount === "number" ? api.lastTasksTotalCount : rawTasks.length;
    state.loadingMoreTasks = false;
    state.stats = stats;
    state.workspaceDatesStale = false;
    state.lastLoadedDate = getLocalTodayIso();
    el.tasksLoading.hidden = true;
    el.taskList.setAttribute("aria-busy", "false");
    renderStats();
    syncActiveFiltersUi();
    renderTasks({ animate: animate && !isInitialLoad });
  } catch (err) {
    if (requestSeq !== state.tasksRequestSeq || !isSameSession(sessionSeq, token)) {
      return;
    }
    el.tasksLoading.hidden = true;
    el.taskList.setAttribute("aria-busy", "false");
    handleApiError(err, "Не удалось загрузить задачи");
  }
}

async function loadMoreTasks() {
  if (state.loadingMoreTasks || state.tasks.length >= state.totalMatchingTasks) return;
  const requestSeq = state.tasksRequestSeq;
  const sessionSeq = state.sessionRequestSeq;
  const token = api.getToken();
  const todayIso = getLocalTodayIso();
  const params = {
    sort: state.sort,
    search: state.search,
    today: todayIso,
    limit: 100,
    offset: state.tasks.length,
  };
  if (state.statusFilter === "active") {
    params.completed = false;
  } else if (state.statusFilter === "overdue") {
    params.overdue = true;
  } else if (state.statusFilter === "completed") {
    params.completed = true;
  }
  if (state.priorityFilter) params.priority = state.priorityFilter;
  if (state.selectedCategoryId !== null) params.category_id = state.selectedCategoryId;

  state.loadingMoreTasks = true;
  if (el.btnLoadMore) el.btnLoadMore.disabled = true;
  try {
    const pageTasks = await api.getTasks(params);
    if (requestSeq !== state.tasksRequestSeq || !isSameSession(sessionSeq, token)) return;
    const seen = new Set(state.tasks.map((t) => t.id));
    for (const item of pageTasks) {
      if (!seen.has(item.id)) {
        state.tasks.push(item);
        seen.add(item.id);
      }
    }
    if (typeof api.lastTasksTotalCount === "number") {
      state.totalMatchingTasks = api.lastTasksTotalCount;
    } else if (pageTasks.length === 0) {
      state.totalMatchingTasks = state.tasks.length;
    }
    renderTasks({ animate: false });
  } catch (err) {
    if (requestSeq !== state.tasksRequestSeq || !isSameSession(sessionSeq, token)) return;
    handleApiError(err, "Не удалось загрузить дополнительные задачи");
  } finally {
    if (requestSeq === state.tasksRequestSeq) {
      state.loadingMoreTasks = false;
      if (el.btnLoadMore) el.btnLoadMore.disabled = false;
    }
  }
}

function openTaskModal(task = null) {
  state.taskModalSessionSeq += 1;
  if (el.btnSaveTask) el.btnSaveTask.disabled = false;
  el.taskFormError.hidden = true;
  el.taskForm.reset();
  renderCategories();

  if (task) {
    el.taskModalTitle.textContent = "Редактировать задачу";
    el.taskId.value = String(task.id);
    el.taskTitle.value = task.title;
    el.taskDescription.value = task.description || "";
    el.taskCategory.value = task.category_id ? String(task.category_id) : "";
    el.taskPriority.value = task.priority;
    el.taskStatus.value = task.status;
    const initialDue = task.due_date || "";
    el.taskDueDate.value = initialDue;
    state.taskModalInitialDueDate = initialDue;
  } else {
    el.taskModalTitle.textContent = "Новая задача";
    el.taskId.value = "";
    el.taskPriority.value = "medium";
    el.taskStatus.value = "todo";
    state.taskModalInitialDueDate = null;
    if (state.selectedCategoryId !== null) {
      el.taskCategory.value = String(state.selectedCategoryId);
    }
  }

  openModal(el.taskModal);
  el.taskTitle.focus();
}

async function handleSaveTask(event) {
  event.preventDefault();
  if (el.btnSaveTask && el.btnSaveTask.disabled) return;
  el.taskFormError.hidden = true;

  const title = el.taskTitle.value.trim();
  if (!title) {
    el.taskFormErrorText.textContent = "Введите название задачи";
    el.taskFormError.hidden = false;
    el.taskTitle.focus();
    return;
  }

  if (el.taskDueDate.validity && !el.taskDueDate.validity.valid) {
    el.taskFormErrorText.textContent = "Укажите корректную дату срока выполнения";
    el.taskFormError.hidden = false;
    el.taskDueDate.focus();
    return;
  }

  const existingId = el.taskId.value ? Number(el.taskId.value) : null;
  const currentDueDate = el.taskDueDate.value || "";
  const payload = {
    title,
    description: el.taskDescription.value.trim() || null,
    category_id: el.taskCategory.value ? Number(el.taskCategory.value) : null,
    priority: el.taskPriority.value,
    status: el.taskStatus.value,
  };
  if (!existingId || currentDueDate !== (state.taskModalInitialDueDate ?? "")) {
    payload.due_date = currentDueDate || null;
  }

  const saveModalSeq = state.taskModalSessionSeq;
  const sessionSeq = state.sessionRequestSeq;
  const token = api.getToken();
  if (el.btnSaveTask) el.btnSaveTask.disabled = true;
  try {
    if (existingId) {
      await api.updateTask(existingId, payload);
      if (!isSameSession(sessionSeq, token)) return;
      showToast("Задача обновлена");
    } else {
      await api.createTask(payload);
      if (!isSameSession(sessionSeq, token)) return;
      showToast("Задача создана");
    }
    if (saveModalSeq === state.taskModalSessionSeq) {
      closeModal(el.taskModal);
    }
    await loadTasks({ animate: true });
    if (
      isSameSession(sessionSeq, token) &&
      state.activeDetailTaskId &&
      existingId === state.activeDetailTaskId &&
      !el.detailModal.hidden
    ) {
      await renderDetailTask(existingId);
    }
  } catch (err) {
    if (!isSameSession(sessionSeq, token)) return;
    if (err.status === 401) {
      handleApiError(err);
      return;
    }
    if (saveModalSeq === state.taskModalSessionSeq) {
      el.taskFormErrorText.textContent = err.message || "Не удалось сохранить задачу";
      el.taskFormError.hidden = false;
    }
  } finally {
    if (el.btnSaveTask && saveModalSeq === state.taskModalSessionSeq) {
      el.btnSaveTask.disabled = false;
    }
  }
}

async function handleToggleTask(taskId, checkboxEl = null) {
  if (state.togglingTaskIds.has(taskId)) {
    if (checkboxEl) checkboxEl.checked = !checkboxEl.checked;
    return;
  }
  // Capture activeElement BEFORE setting disabled=true (Chromium blurs disabled controls)
  const restoreCheckFocus = Boolean(checkboxEl && document.activeElement === checkboxEl);
  const restoreDetailToggleFocus = Boolean(
    el.btnDetailToggle && document.activeElement === el.btnDetailToggle
  );
  const prevIdx = state.tasks.findIndex((t) => t.id === taskId);

  state.togglingTaskIds.add(taskId);
  if (state.activeDetailTaskId === taskId && el.btnDetailToggle) {
    el.btnDetailToggle.disabled = true;
  }
  if (checkboxEl) checkboxEl.disabled = true;

  const sessionSeq = state.sessionRequestSeq;
  const token = api.getToken();
  let toggledOk = false;
  try {
    if (!el.detailModal.hidden && state.activeDetailTaskId === taskId) {
      hideDetailError();
    }
    await api.toggleTask(taskId);
    if (!isSameSession(sessionSeq, token)) return;
    toggledOk = true;
    await loadTasks({ animate: true });
    if (isSameSession(sessionSeq, token) && state.activeDetailTaskId === taskId && !el.detailModal.hidden) {
      await renderDetailTask(taskId);
    }
  } catch (err) {
    if (!isSameSession(sessionSeq, token)) return;
    if (checkboxEl && !toggledOk) {
      checkboxEl.checked = !checkboxEl.checked;
    }
    if (!el.detailModal.hidden && state.activeDetailTaskId === taskId) {
      handleDetailError(err, "Не удалось обновить статус задачи");
    } else {
      handleApiError(err, "Не удалось обновить статус задачи");
    }
  } finally {
    state.togglingTaskIds.delete(taskId);
    if (checkboxEl && checkboxEl.isConnected) {
      checkboxEl.disabled = false;
    }
    const rebuiltCheck = el.taskList.querySelector(`[data-task-check="${taskId}"]`);
    if (rebuiltCheck) {
      rebuiltCheck.disabled = false;
    }
    if (el.btnDetailToggle && state.activeDetailTaskId === taskId) {
      el.btnDetailToggle.disabled = false;
    }

    const activeNow = document.activeElement;
    const focusUnclaimed =
      !activeNow ||
      activeNow === document.body ||
      activeNow === checkboxEl ||
      activeNow === el.btnDetailToggle ||
      !activeNow.isConnected;

    if (restoreCheckFocus && focusUnclaimed && !el.appView.hidden && !getTopOpenModal()) {
      if (rebuiltCheck && !rebuiltCheck.disabled) {
        rebuiltCheck.focus({ preventScroll: true });
      } else {
        const remaining = el.taskList.querySelectorAll("[data-task-check]:not([disabled])");
        if (remaining.length > 0) {
          const fallbackIdx = Math.max(0, Math.min(prevIdx, remaining.length - 1));
          remaining[fallbackIdx].focus({ preventScroll: true });
        } else if (el.btnEmptyCreate && !el.tasksEmpty.hidden) {
          el.btnEmptyCreate.focus({ preventScroll: true });
        }
      }
    } else if (
      restoreDetailToggleFocus &&
      focusUnclaimed &&
      state.activeDetailTaskId === taskId &&
      !el.detailModal.hidden &&
      getTopOpenModal() === el.detailModal &&
      el.btnDetailToggle &&
      !el.btnDetailToggle.disabled
    ) {
      el.btnDetailToggle.focus({ preventScroll: true });
    }
  }
}

async function handleDeleteTask(task) {
  const sessionSeq = state.sessionRequestSeq;
  const token = api.getToken();
  const confirmed = await askConfirm(
    "Удалить задачу?",
    `Задача «${task.title}» и все её подзадачи будут удалены без возможности восстановления.`,
    "Удалить задачу"
  );
  if (!confirmed || !isSameSession(sessionSeq, token)) return;

  try {
    await api.deleteTask(task.id);
    if (!isSameSession(sessionSeq, token)) return;
    showToast("Задача удалена");
    await loadTasks({ animate: true });
  } catch (err) {
    if (!isSameSession(sessionSeq, token)) return;
    handleApiError(err, "Не удалось удалить задачу");
  }
}

function openCategoryModal(cat) {
  if (!el.categoryModal || !cat) return;
  state.categoryModalSessionSeq += 1;
  el.categoryEditError.hidden = true;
  el.editCategoryId.value = String(cat.id);
  el.editCategoryName.value = cat.name;
  el.editCategoryColor.value = cat.color || "#0b6a55";
  if (el.editCategoryColorHex) {
    el.editCategoryColorHex.textContent = (cat.color || "#0b6a55").toLowerCase();
  }
  if (el.btnSaveCategory) el.btnSaveCategory.disabled = false;
  openModal(el.categoryModal);
  el.editCategoryName.focus();
}

async function handleSaveCategory(event) {
  event.preventDefault();
  if (el.btnSaveCategory && el.btnSaveCategory.disabled) return;
  el.categoryEditError.hidden = true;

  const catId = Number(el.editCategoryId.value);
  const name = el.editCategoryName.value.trim();
  const color = (el.editCategoryColor.value || "#0b6a55").toLowerCase();
  if (!name) {
    el.categoryEditErrorText.textContent = "Введите название категории";
    el.categoryEditError.hidden = false;
    el.editCategoryName.focus();
    return;
  }

  const modalSeq = state.categoryModalSessionSeq;
  const sessionSeq = state.sessionRequestSeq;
  if (el.btnSaveCategory) el.btnSaveCategory.disabled = true;
  try {
    await api.updateCategory(catId, { name, color });
    if (sessionSeq !== state.sessionRequestSeq) return;
    if (modalSeq === state.categoryModalSessionSeq) {
      closeModal(el.categoryModal);
    }
    showToast("Категория обновлена");
    await loadWorkspace();
  } catch (err) {
    if (sessionSeq !== state.sessionRequestSeq) return;
    if (err && err.status === 401) {
      handleApiError(err);
      return;
    }
    if (modalSeq === state.categoryModalSessionSeq) {
      el.categoryEditErrorText.textContent = err.message || "Не удалось обновить категорию";
      el.categoryEditError.hidden = false;
    } else {
      showToast(err.message || "Не удалось обновить категорию", "error");
    }
  } finally {
    if (modalSeq === state.categoryModalSessionSeq && el.btnSaveCategory) {
      el.btnSaveCategory.disabled = false;
    }
  }
}

async function handleDeleteCategory(cat) {
  const sessionSeq = state.sessionRequestSeq;
  const token = api.getToken();
  const confirmed = await askConfirm(
    "Удалить категорию?",
    `Категория «${cat.name}» будет удалена. Все задачи сохранятся и перейдут в раздел без категории.`,
    "Удалить категорию"
  );
  if (!confirmed || !isSameSession(sessionSeq, token)) return;

  try {
    await api.deleteCategory(cat.id);
    if (!isSameSession(sessionSeq, token)) return;
    if (state.selectedCategoryId === cat.id) {
      state.selectedCategoryId = null;
    }
    showToast("Категория удалена");
    await loadWorkspace();
  } catch (err) {
    if (!isSameSession(sessionSeq, token)) return;
    handleApiError(err, "Не удалось удалить категорию");
  }
}

async function submitNewCategory(nameInput, colorInput, onSuccess, submitBtn = null) {
  if (submitBtn && submitBtn.disabled) return;
  const name = nameInput.value.trim();
  const color = colorInput.value;
  if (!name) {
    showToast("Введите название категории", "error");
    nameInput.focus();
    return;
  }
  const sessionSeq = state.sessionRequestSeq;
  const token = api.getToken();
  if (submitBtn) submitBtn.disabled = true;
  try {
    await api.createCategory({ name, color });
    if (!isSameSession(sessionSeq, token)) return;
    nameInput.value = "";
    showToast("Категория добавлена");
    if (onSuccess) onSuccess();
    await loadWorkspace();
  } catch (err) {
    if (!isSameSession(sessionSeq, token)) return;
    handleApiError(err, "Не удалось создать категорию");
  } finally {
    if (submitBtn) submitBtn.disabled = false;
  }
}

async function renderDetailTask(taskId, expectedSeq = null) {
  const requestSeq = expectedSeq !== null ? expectedSeq : ++state.detailRequestSeq;
  const task = await api.getTask(taskId, getLocalTodayIso());
  if (requestSeq !== state.detailRequestSeq || !state.user) {
    return false;
  }
  state.activeDetailTaskId = task.id;
  hideDetailError();
  el.detailModalTitle.textContent = task.title;

  el.detailBadges.innerHTML = "";
  el.detailBadges.appendChild(
    createChip(PRIORITY_LABELS[task.priority] || task.priority, `chip--prio-${task.priority}`)
  );
  el.detailBadges.appendChild(createChip(STATUS_LABELS[task.status] || task.status));
  if (task.category) {
    el.detailBadges.appendChild(createChip(task.category.name, "", task.category.color));
  }
  const detailDue = formatDueBadge(task, true);
  if (detailDue) {
    el.detailBadges.appendChild(createChip(detailDue.text, detailDue.modifier));
  }

  el.detailDescription.textContent = task.description || "Описание не указано.";
  el.detailDates.textContent = `Создано: ${new Date(task.created_at).toLocaleString("ru-RU")}`;

  el.btnDetailToggle.textContent = task.is_completed ? "Вернуть в работу" : "Отметить выполненной";
  el.btnDetailToggle.disabled = state.togglingTaskIds.has(task.id);
  el.btnDetailToggle.onclick = () => handleToggleTask(task.id);
  el.btnDetailEdit.onclick = () => {
    closeModal(el.detailModal);
    openTaskModal(task);
  };

  let focusedSubKey = null;
  const activeSubEl = document.activeElement;
  if (
    activeSubEl instanceof HTMLElement &&
    !activeSubEl.disabled &&
    el.detailSubtaskList.contains(activeSubEl)
  ) {
    focusedSubKey = activeSubEl.dataset.focusKey || null;
  }

  el.detailSubtaskList.innerHTML = "";
  const subtasks = task.subtasks || [];
  if (subtasks.length === 0) {
    el.detailSubtasksEmpty.hidden = false;
    el.detailSubtasksRatio.textContent = "";
    el.detailSubtasksBar.hidden = true;
  } else {
    el.detailSubtasksEmpty.hidden = true;
    const doneCount = subtasks.filter((s) => s.is_completed).length;
    el.detailSubtasksRatio.textContent = `${doneCount} из ${subtasks.length}`;
    el.detailSubtasksBar.hidden = false;
    el.detailSubtasksBarFill.style.transform = `scaleX(${(doneCount / subtasks.length).toFixed(4)})`;

    subtasks.forEach((sub, subIdx) => {
      const li = document.createElement("li");
      li.className = "subtask-list__item";

      const label = document.createElement("div");
      label.className = `subtask-list__label ${sub.is_completed ? "subtask-list__label--done" : ""}`;

      const { wrap: cbWrap, input: cbInput } = createInkCheckbox(
        sub.is_completed,
        `Отметить подзадачу «${sub.title}» выполненной`,
        async (cbEl) => {
          if (cbEl.disabled) return;
          const hadFocus = document.activeElement === cbEl;
          const sessionSeq = state.sessionRequestSeq;
          const token = api.getToken();
          cbEl.disabled = true;
          let toggledSubOk = false;
          let rebuilt = null;
          try {
            hideDetailError();
            await api.toggleSubtask(sub.id);
            if (!isSameSession(sessionSeq, token)) return;
            toggledSubOk = true;
            if (state.activeDetailTaskId === task.id && !el.detailModal.hidden) {
              const rendered = await renderDetailTask(task.id);
              if (rendered) {
                rebuilt = el.detailSubtaskList.querySelector(`[data-subtask-check="${sub.id}"]`);
              }
            }
            await loadTasks();
          } catch (err) {
            if (!isSameSession(sessionSeq, token)) return;
            if (!toggledSubOk) {
              cbEl.checked = !cbEl.checked;
            }
            handleDetailError(err, "Не удалось обновить подзадачу");
          } finally {
            if (cbEl.isConnected) {
              cbEl.disabled = false;
            }
            const activeNow = document.activeElement;
            const focusUnclaimed =
              !activeNow ||
              activeNow === document.body ||
              activeNow === cbEl ||
              !activeNow.isConnected;
            if (
              hadFocus &&
              focusUnclaimed &&
              state.activeDetailTaskId === task.id &&
              !el.detailModal.hidden &&
              getTopOpenModal() === el.detailModal
            ) {
              if (rebuilt && rebuilt.isConnected && !rebuilt.disabled) {
                rebuilt.focus({ preventScroll: true });
              } else if (cbEl.isConnected && !cbEl.disabled) {
                cbEl.focus({ preventScroll: true });
              }
            }
          }
        }
      );
      cbInput.dataset.subtaskCheck = String(sub.id);
      cbInput.dataset.focusKey = `sub:${sub.id}:check`;

      const text = document.createElement("span");
      text.textContent = sub.title;
      label.appendChild(cbWrap);
      label.appendChild(text);

      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "icon-btn icon-btn--quiet";
      delBtn.dataset.subtaskDel = String(sub.id);
      delBtn.dataset.focusKey = `sub:${sub.id}:delete`;
      delBtn.textContent = "×";
      delBtn.setAttribute("aria-label", `Удалить подзадачу ${sub.title}`);
      delBtn.addEventListener("click", async () => {
        if (delBtn.disabled) return;
        const hadFocus = document.activeElement === delBtn;
        const sessionSeq = state.sessionRequestSeq;
        const token = api.getToken();
        delBtn.disabled = true;
        let renderedAfterDelete = false;
        try {
          hideDetailError();
          await api.deleteSubtask(sub.id);
          if (!isSameSession(sessionSeq, token)) return;
          if (state.activeDetailTaskId === task.id && !el.detailModal.hidden) {
            renderedAfterDelete = await renderDetailTask(task.id);
          }
          await loadTasks();
        } catch (err) {
          if (!isSameSession(sessionSeq, token)) return;
          handleDetailError(err, "Не удалось удалить подзадачу");
        } finally {
          if (delBtn.isConnected) {
            delBtn.disabled = false;
          }
          const activeNow = document.activeElement;
          const focusUnclaimed =
            !activeNow ||
            activeNow === document.body ||
            activeNow === delBtn ||
            !activeNow.isConnected;
          if (
            hadFocus &&
            focusUnclaimed &&
            state.activeDetailTaskId === task.id &&
            !el.detailModal.hidden &&
            getTopOpenModal() === el.detailModal
          ) {
            if (renderedAfterDelete) {
              const remainingBtns = el.detailSubtaskList.querySelectorAll(
                "[data-subtask-del]:not([disabled])"
              );
              if (remainingBtns.length > 0) {
                const nextBtn = remainingBtns[Math.min(subIdx, remainingBtns.length - 1)];
                nextBtn.focus({ preventScroll: true });
              } else if (el.newSubtaskTitle) {
                el.newSubtaskTitle.focus({ preventScroll: true });
              }
            } else if (delBtn.isConnected && !delBtn.disabled) {
              delBtn.focus({ preventScroll: true });
            }
          }
        }
      });

      li.appendChild(label);
      li.appendChild(delBtn);
      el.detailSubtaskList.appendChild(li);
    });
  }

  if (focusedSubKey && !el.detailModal.hidden) {
    const exactSub = el.detailSubtaskList.querySelector(`[data-focus-key="${focusedSubKey}"]`);
    if (exactSub && !exactSub.disabled) {
      exactSub.focus({ preventScroll: true });
    } else if (el.newSubtaskTitle) {
      el.newSubtaskTitle.focus({ preventScroll: true });
    }
  }
  return true;
}

async function openDetailModal(taskId) {
  hideDetailError();
  el.newSubtaskTitle.value = "";
  const requestSeq = ++state.detailRequestSeq;
  try {
    const rendered = await renderDetailTask(taskId, requestSeq);
    if (!rendered || requestSeq !== state.detailRequestSeq || !state.user || state.showingShowcase) {
      return;
    }
    openModal(el.detailModal);
    const closeBtn = el.detailModal.querySelector("[data-close-modal='detail-modal'].icon-btn");
    if (closeBtn) closeBtn.focus();
  } catch (err) {
    if (requestSeq !== state.detailRequestSeq) {
      return;
    }
    handleApiError(err, "Не удалось загрузить детали задачи");
  }
}

async function enterDemoWorkspace() {
  if (!api.isDemoMode) {
    scrollToAuth();
    return;
  }
  const reqSeq = ++state.sessionRequestSeq;
  try {
    const result = await api.login({ login: "demo_user", password: "demo" });
    if (reqSeq !== state.sessionRequestSeq) return;
    state.pendingRequestedView = null;
    api.setToken(result.access_token);
    state.user = result.user;
    resetPasswordVisibility();
    if (el.loginForm) el.loginForm.reset();
    if (el.registerForm) el.registerForm.reset();
    showAppView({ autoLoad: false });
    if (!flushDemoRecoveryNotice()) {
      showToast("Открыт интерактивный демо-режим");
    }
    await loadWorkspace();
  } catch (err) {
    if (reqSeq !== state.sessionRequestSeq) return;
    showGlobalError(err.message || "Не удалось открыть демо");
  }
}

function bindEvents() {
  if (el.loginForm) el.loginForm.removeAttribute("inert");
  if (el.registerForm) el.registerForm.removeAttribute("inert");

  document.querySelectorAll("[data-toggle-password]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetId = btn.getAttribute("data-toggle-password");
      const input = targetId ? document.getElementById(targetId) : null;
      if (!input) return;
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      btn.setAttribute("aria-pressed", String(show));
      const label = show ? "Скрыть пароль" : "Показать пароль";
      btn.setAttribute("aria-label", label);
      btn.setAttribute("title", label);
    });
  });

  el.tabLogin.addEventListener("click", () => setAuthTab("login"));
  el.tabRegister.addEventListener("click", () => setAuthTab("register"));
  el.authSegmented.addEventListener("keydown", (event) => {
    if (event.key === "ArrowRight" || event.key === "ArrowLeft") {
      event.preventDefault();
      const next = el.loginForm.hidden ? "login" : "register";
      setAuthTab(next, true);
    } else if (event.key === "Home") {
      event.preventDefault();
      setAuthTab("login", true);
    } else if (event.key === "End") {
      event.preventDefault();
      setAuthTab("register", true);
    }
  });

  el.brandLink.addEventListener("click", (event) => {
    if (state.user) {
      event.preventDefault();
      if (state.showingShowcase) {
        showAppView({ autoLoad: true });
      } else {
        window.scrollTo({ top: 0, behavior: prefersReducedMotion() ? "auto" : "smooth" });
      }
    }
  });

  el.btnTopbarSignin.addEventListener("click", (event) => {
    event.preventDefault();
    scrollToAuth();
  });

  el.btnHeroStart.addEventListener("click", () => {
    if (state.user) {
      showAppView({ autoLoad: true });
    } else if (api.isDemoMode) {
      enterDemoWorkspace();
    } else {
      scrollToAuth();
    }
  });

  if (el.btnSandboxOpen) {
    el.btnSandboxOpen.addEventListener("click", () => {
      if (state.user) {
        showAppView({ autoLoad: true });
      } else if (api.isDemoMode) {
        enterDemoWorkspace();
      } else {
        scrollToAuth();
      }
    });
  }

  if (el.btnTopbarDemo) {
    el.btnTopbarDemo.addEventListener("click", enterDemoWorkspace);
  }
  if (el.btnAuthDemo) {
    el.btnAuthDemo.addEventListener("click", enterDemoWorkspace);
  }

  el.btnToggleShowcase.addEventListener("click", () => {
    if (!state.user) return;
    if (!state.showingShowcase) {
      state.showingShowcase = true;
      state.detailRequestSeq += 1;
      closeAllModals();
      if (window.plannerMotion && typeof window.plannerMotion.syncLiveDates === "function") {
        window.plannerMotion.syncLiveDates();
      }
      updateTopbarMode();
      window.scrollTo({ top: 0, behavior: "auto" });
    } else {
      showAppView({ autoLoad: true });
    }
  });

  el.loginForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (el.loginSubmitBtn && el.loginSubmitBtn.disabled) return;
    hideAuthError();
    const login = document.getElementById("login-identifier").value.trim();
    const password = document.getElementById("login-password").value;
    if (!login || !password) {
      showAuthError("Заполните логин и пароль");
      return;
    }
    const reqSeq = ++state.sessionRequestSeq;
    if (el.loginSubmitBtn) el.loginSubmitBtn.disabled = true;
    try {
      const result = await api.login({ login, password });
      if (reqSeq !== state.sessionRequestSeq) return;
      state.pendingRequestedView = null;
      api.setToken(result.access_token);
      state.user = result.user;
      resetPasswordVisibility();
      el.loginForm.reset();
      el.registerForm.reset();
      showAppView({ autoLoad: false });
      flushDemoRecoveryNotice();
      await loadWorkspace();
    } catch (err) {
      if (reqSeq !== state.sessionRequestSeq) return;
      showAuthError(err.message || "Ошибка авторизации");
    } finally {
      if (el.loginSubmitBtn) el.loginSubmitBtn.disabled = false;
    }
  });

  el.registerForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (el.registerSubmitBtn && el.registerSubmitBtn.disabled) return;
    hideAuthError();
    const username = document.getElementById("reg-username").value.trim();
    const email = document.getElementById("reg-email").value.trim();
    const password = document.getElementById("reg-password").value;
    const emailValid = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) && !email.includes("..");
    const passwordBytes =
      typeof TextEncoder === "function" ? new TextEncoder().encode(password).length : password.length;
    if (username.length < 3 || !emailValid || password.length < 6) {
      showAuthError(
        "Проверьте корректность имени (от 3 символов), email и пароля (от 6 символов)"
      );
      return;
    }
    if (!password.trim()) {
      showAuthError("Пароль не может состоять только из пробелов");
      return;
    }
    if (passwordBytes > 72) {
      showAuthError("Пароль превышает допустимую длину (72 байта в UTF-8)");
      return;
    }
    const reqSeq = ++state.sessionRequestSeq;
    if (el.registerSubmitBtn) el.registerSubmitBtn.disabled = true;
    try {
      const result = await api.register({ username, email, password });
      if (reqSeq !== state.sessionRequestSeq) return;
      state.pendingRequestedView = null;
      api.setToken(result.access_token);
      state.user = result.user;
      resetPasswordVisibility();
      el.loginForm.reset();
      el.registerForm.reset();
      showAppView({ autoLoad: false });
      if (!flushDemoRecoveryNotice()) {
        showToast("Учётная запись создана");
      }
      await loadWorkspace();
    } catch (err) {
      if (reqSeq !== state.sessionRequestSeq) return;
      showAuthError(err.message || "Не удалось зарегистрироваться");
    } finally {
      if (el.registerSubmitBtn) el.registerSubmitBtn.disabled = false;
    }
  });

  el.btnLogout.addEventListener("click", () => {
    const tokenToRevoke = api.getToken();
    state.pendingRequestedView = null;
    api.setToken(null);
    resetFilters();
    closeAllModals();
    el.loginForm.reset();
    el.registerForm.reset();
    setAuthTab("login");
    showAuthView();
    if (typeof api.logout === "function" && tokenToRevoke) {
      api.logout(tokenToRevoke).catch(() => {});
    }
  });

  if (el.btnLoadMore) {
    el.btnLoadMore.addEventListener("click", loadMoreTasks);
  }

  el.btnRetry.addEventListener("click", () => {
    if (!state.user && api.getToken()) {
      initSession();
    } else {
      loadWorkspace();
    }
  });

  el.btnOpenCreate.addEventListener("click", () => {
    if (state.showingShowcase) showAppView();
    openTaskModal();
  });
  el.btnOpenCreateMobile.addEventListener("click", () => openTaskModal());
  el.btnEmptyCreate.addEventListener("click", () => openTaskModal());
  el.taskForm.addEventListener("submit", handleSaveTask);
  if (el.categoryEditForm) {
    el.categoryEditForm.addEventListener("submit", handleSaveCategory);
  }
  if (el.editCategoryColor && el.editCategoryColorHex) {
    el.editCategoryColor.addEventListener("input", () => {
      el.editCategoryColorHex.textContent = el.editCategoryColor.value.toLowerCase();
    });
  }

  el.categoryForm.addEventListener("submit", (event) => {
    event.preventDefault();
    submitNewCategory(el.newCategoryName, el.newCategoryColor, null, el.categorySubmitBtn);
  });

  el.btnMobileCatToggle.addEventListener("click", () => {
    const willShow = el.mobileCatDrawer.hidden;
    el.mobileCatDrawer.hidden = !willShow;
    el.btnMobileCatToggle.setAttribute("aria-expanded", String(willShow));
    if (willShow) el.mobileCategoryName.focus();
  });

  el.mobileCategoryForm.addEventListener("submit", (event) => {
    event.preventDefault();
    submitNewCategory(
      el.mobileCategoryName,
      el.mobileCategoryColor,
      () => {
        el.mobileCatDrawer.hidden = true;
        el.btnMobileCatToggle.setAttribute("aria-expanded", "false");
      },
      el.mobileCategorySubmitBtn
    );
  });

  el.subtaskForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (el.subtaskSubmitBtn && el.subtaskSubmitBtn.disabled) return;
    const rawDraft = el.newSubtaskTitle.value;
    const title = rawDraft.trim();
    const targetTaskId = state.activeDetailTaskId;
    const detailSeq = state.detailRequestSeq;
    const sessionSeq = state.sessionRequestSeq;
    const token = api.getToken();
    if (!targetTaskId) return;
    if (!title) {
      showDetailError("Введите название подзадачи");
      el.newSubtaskTitle.focus();
      return;
    }
    if (el.subtaskSubmitBtn) el.subtaskSubmitBtn.disabled = true;
    try {
      hideDetailError();
      await api.createSubtask(targetTaskId, title);
      if (!isSameSession(sessionSeq, token)) return;
      if (
        detailSeq === state.detailRequestSeq &&
        state.activeDetailTaskId === targetTaskId &&
        el.newSubtaskTitle.value === rawDraft
      ) {
        el.newSubtaskTitle.value = "";
      }
      if (state.activeDetailTaskId === targetTaskId && !el.detailModal.hidden) {
        await renderDetailTask(targetTaskId);
      }
      await loadTasks();
    } catch (err) {
      if (!isSameSession(sessionSeq, token)) return;
      if (detailSeq === state.detailRequestSeq && state.activeDetailTaskId === targetTaskId) {
        handleDetailError(err, "Не удалось добавить подзадачу");
      }
    } finally {
      if (el.subtaskSubmitBtn) el.subtaskSubmitBtn.disabled = false;
    }
  });

  // Smart views & clickable metrics
  document.querySelectorAll("[data-smart]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.statusFilter = btn.getAttribute("data-smart");
      state.selectedCategoryId = null;
      renderCategories();
      syncActiveFiltersUi();
      loadTasks();
    });
  });

  document.querySelectorAll("[data-metric-filter]").forEach((cell) => {
    cell.addEventListener("click", () => {
      state.statusFilter = cell.getAttribute("data-metric-filter");
      syncActiveFiltersUi();
      loadTasks();
    });
  });

  el.btnResetFilters.addEventListener("click", () => {
    const hadFocus = document.activeElement === el.btnResetFilters;
    resetFilters();
    renderCategories();
    if (hadFocus && el.filterSearch) {
      el.filterSearch.focus({ preventScroll: true });
    }
    loadTasks();
  });

  el.filterSearch.addEventListener("input", () => {
    syncSearchControls();
    clearTimeout(state.searchTimer);
    state.searchTimer = setTimeout(() => {
      state.search = el.filterSearch.value;
      syncActiveFiltersUi();
      loadTasks();
    }, 220);
  });

  el.filterSearch.addEventListener("focus", syncSearchControls);
  el.filterSearch.addEventListener("blur", syncSearchControls);
  el.filterSearch.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && el.filterSearch.value) {
      event.preventDefault();
      event.stopPropagation();
      clearTimeout(state.searchTimer);
      el.filterSearch.value = "";
      state.search = "";
      syncSearchControls();
      syncActiveFiltersUi();
      loadTasks();
    }
  });

  if (el.btnClearSearch) {
    el.btnClearSearch.addEventListener("click", () => {
      clearTimeout(state.searchTimer);
      el.filterSearch.value = "";
      state.search = "";
      syncSearchControls();
      syncActiveFiltersUi();
      el.filterSearch.focus({ preventScroll: true });
      loadTasks();
    });
  }

  el.filterStatus.addEventListener("change", () => {
    state.statusFilter = el.filterStatus.value;
    syncActiveFiltersUi();
    loadTasks({ animate: true });
  });

  el.filterPriority.addEventListener("change", () => {
    state.priorityFilter = el.filterPriority.value;
    syncActiveFiltersUi();
    loadTasks({ animate: true });
  });

  el.filterSort.addEventListener("change", () => {
    state.sort = el.filterSort.value;
    loadTasks({ animate: true });
  });

  // Confirm modal actions
  el.btnConfirmCancel.addEventListener("click", () => closeModal(el.confirmModal));
  el.btnConfirmAccept.addEventListener("click", () => {
    const resolve = state.confirmResolver;
    state.confirmResolver = null;
    closeModal(el.confirmModal);
    if (resolve) resolve(true);
  });

  document.querySelectorAll("[data-close-modal]").forEach((node) => {
    node.addEventListener("click", () => {
      const targetId = node.getAttribute("data-close-modal");
      const modal = document.getElementById(targetId);
      if (modal) closeModal(modal);
    });
  });

  document.addEventListener("keydown", (event) => {
    const activeModal = getTopOpenModal();
    if (event.key === "Escape") {
      if (activeModal) {
        closeModal(activeModal);
      } else {
        state.detailRequestSeq += 1;
      }
      return;
    }

    if (event.key === "Tab" && activeModal) {
      const focusables = getFocusableElements(activeModal);
      if (focusables.length === 0) {
        event.preventDefault();
        return;
      }
      const first = focusables[0];
      const last = focusables[focusables.length - 1];
      if (event.shiftKey) {
        if (document.activeElement === first || !activeModal.contains(document.activeElement)) {
          event.preventDefault();
          last.focus();
        }
      } else if (document.activeElement === last || !activeModal.contains(document.activeElement)) {
        event.preventDefault();
        first.focus();
      }
      return;
    }

    const activeEl = document.activeElement;
    const isHiddenEl = activeEl instanceof HTMLElement && Boolean(activeEl.closest("[hidden]"));
    const nonTextInputTypes = new Set([
      "checkbox",
      "radio",
      "button",
      "submit",
      "reset",
      "color",
      "file",
      "range",
    ]);
    const isTextInput =
      activeEl instanceof HTMLInputElement &&
      !nonTextInputTypes.has((activeEl.type || "text").toLowerCase());
    const inTextField =
      !isHiddenEl &&
      (isTextInput ||
        activeEl instanceof HTMLTextAreaElement ||
        activeEl instanceof HTMLSelectElement ||
        (activeEl instanceof HTMLElement && activeEl.isContentEditable));

    // Focus search input with '/' or open new task modal with 'N' when inside workspace
    if (
      !event.repeat &&
      !event.ctrlKey &&
      !event.metaKey &&
      !event.altKey &&
      !el.appView.hidden &&
      !activeModal &&
      !inTextField
    ) {
      if (event.key === "/" || (!event.shiftKey && event.code === "Slash")) {
        event.preventDefault();
        el.filterSearch.focus();
      } else if (event.code === "KeyN") {
        event.preventDefault();
        openTaskModal();
      }
    }
  });
  window.addEventListener("storage", (event) => {
    const activeTokenKey = api.isDemoMode
      ? "task_planner_ghpages_token"
      : "task_planner_jwt";
    if (event.key !== null && event.key !== activeTokenKey) {
      return;
    }
    const currentToken = api.getToken();
    if (!currentToken || (event.key !== null && !event.newValue)) {
      resetFilters();
      closeAllModals();
      showAuthView();
    } else if (event.key === null || event.newValue !== event.oldValue) {
      state.user = null;
      resetFilters();
      closeAllModals();
      clearWorkspaceUi();
      initSession();
    }
  });
}

function consumeRequestedView() {
  let view = null;
  let cleanUrl = null;
  try {
    const url = new URL(window.location.href);
    const parsed = url.searchParams.get("view");
    if (parsed !== "landing" && parsed !== "planner") {
      return null;
    }
    view = parsed;
    url.searchParams.delete("view");
    const query = url.searchParams.toString();
    cleanUrl = url.pathname + (query ? `?${query}` : "") + url.hash;
  } catch (_e) {
    return null;
  }
  try {
    window.history.replaceState(null, "", cleanUrl);
  } catch (_e) {}
  return view;
}

async function initSession() {
  const requestedView = consumeRequestedView() || state.pendingRequestedView;
  state.pendingRequestedView = requestedView;

  if (api.isDemoMode) {
    el.btnTopbarDemo.hidden = false;
    el.authDemoWrap.hidden = false;
    if (el.demoModeBanner) {
      el.demoModeBanner.hidden = false;
    }
    const authLead = document.querySelector(".auth-shell__lead");
    if (authLead) {
      authLead.textContent =
        "Автономное учебное демо в браузере: профили и задачи сохраняются локально в этом браузере. Не используйте здесь реальные пароли.";
    }
    const authSub = document.querySelector(".auth-card__sub");
    if (authSub) {
      authSub.textContent = "Учебное локальное хранилище браузера · вход по логину или демо-кнопке";
    }
  }

  const token = api.getToken();
  if (!token) {
    state.pendingRequestedView = null;
    if (requestedView === "planner") {
      if (api.isDemoMode) {
        await enterDemoWorkspace();
        return;
      }
      showAuthView("", true);
      return;
    }
    showAuthView();
    return;
  }

  const sessionSeq = ++state.sessionRequestSeq;
  hideGlobalError();
  try {
    const me = await api.getMe();
    if (sessionSeq !== state.sessionRequestSeq || api.getToken() !== token) {
      return;
    }
    state.pendingRequestedView = null;
    state.user = me;
    if (requestedView === "landing") {
      state.showingShowcase = true;
      updateTopbarMode();
      window.scrollTo({ top: 0, behavior: "auto" });
      return;
    }
    showAppView({ autoLoad: false });
    flushDemoRecoveryNotice();
    await loadWorkspace();
  } catch (err) {
    if (sessionSeq !== state.sessionRequestSeq || api.getToken() !== token) {
      return;
    }
    if (err && err.status === 401) {
      state.pendingRequestedView = null;
      api.setToken(null);
      if (requestedView === "landing") {
        showAuthView();
        return;
      }
      if (requestedView === "planner" && api.isDemoMode) {
        await enterDemoWorkspace();
        return;
      }
      showAuthView("Сессия истекла. Пожалуйста, войдите снова.", true);
      return;
    }
    // Preserve token on transient server/network error so Retry recovers cleanly
    state.user = null;
    clearWorkspaceUi();
    state.showingShowcase = true;
    updateTopbarMode();
    showGlobalError(
      err?.message || "Сервер временно недоступен. Нажмите «Повторить» после восстановления связи."
    );
  }
}

function initDateRefreshWatcher() {
  let lastDate = getLocalTodayIso();
  let lastSlot =
    window.plannerMotion && typeof window.plannerMotion.getTimeSlot === "function"
      ? window.plannerMotion.getTimeSlot()
      : "";
  let refreshInFlight = false;

  async function checkDateFreshness() {
    if (refreshInFlight) return;
    const now = new Date();
    const nextDate = getLocalTodayIso(now);
    const nextSlot =
      window.plannerMotion && typeof window.plannerMotion.getTimeSlot === "function"
        ? window.plannerMotion.getTimeSlot(now)
        : "";
    const dayChanged = nextDate !== lastDate;
    const slotChanged = nextSlot !== lastSlot;
    const workspaceNeedsRefresh = Boolean(
      state.user &&
        !state.showingShowcase &&
        (dayChanged ||
          state.workspaceDatesStale ||
          (state.lastLoadedDate && state.lastLoadedDate !== nextDate))
    );

    if (!dayChanged && !slotChanged && !workspaceNeedsRefresh) {
      return;
    }
    lastDate = nextDate;
    lastSlot = nextSlot;

    if (
      (dayChanged || slotChanged) &&
      window.plannerMotion &&
      typeof window.plannerMotion.syncLiveDates === "function"
    ) {
      window.plannerMotion.syncLiveDates(now);
    }
    if (dayChanged && state.user && state.showingShowcase) {
      state.workspaceDatesStale = true;
    } else if (workspaceNeedsRefresh) {
      refreshInFlight = true;
      try {
        await loadTasks();
        if (state.activeDetailTaskId && !el.detailModal.hidden) {
          try {
            await renderDetailTask(state.activeDetailTaskId);
          } catch (_e) {}
        }
      } finally {
        refreshInFlight = false;
      }
    }
  }

  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") {
      checkDateFreshness();
    }
  });
  window.addEventListener("focus", checkDateFreshness);
  setInterval(checkDateFreshness, 60000);
}

// Register lightweight PWA service worker when supported
if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("sw.js").catch(() => {});
  });
}

if (window.plannerMotion) {
  window.plannerMotion.init();
}
bindEvents();
initDateRefreshWatcher();
initSession();
