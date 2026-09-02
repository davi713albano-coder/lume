(function () {
  "use strict";

  const form = document.getElementById("search-form");
  const searchBtn = document.getElementById("search-btn");
  const searchBtnLabel = document.getElementById("search-btn-label");
  const categorySelect = document.getElementById("category");
  const categoryCustom = document.getElementById("category-custom");
  const modeSelect = document.getElementById("mode");
  const districtInput = document.getElementById("district");
  const minRating = document.getElementById("min-rating");
  const minReviews = document.getElementById("min-reviews");
  const sortBy = document.getElementById("sort-by");
  const comPhone = document.getElementById("com-phone");
  const modeHint = document.getElementById("mode-hint");
  const heroHl = document.getElementById("hero-hl");
  const heroLead = document.getElementById("hero-lead");
  const emptyText = document.getElementById("empty-text");
  const alertBox = document.getElementById("alert");
  const results = document.getElementById("results");
  const emptyState = document.getElementById("empty-state");
  const progressPanel = document.getElementById("progress-panel");
  const progressStage = document.getElementById("progress-stage");
  const progressFill = document.getElementById("progress-fill");
  const progressDetail = document.getElementById("progress-detail");
  const sourceBadge = document.getElementById("source-badge");
  const statsBox = document.getElementById("stats");
  const tableBody = document.getElementById("leads-body");
  const tableCount = document.getElementById("table-count");
  const filterText = document.getElementById("filter-text");
  const filterPhone = document.getElementById("filter-phone");
  const exportCsv = document.getElementById("export-csv");
  const exportXlsx = document.getElementById("export-xlsx");
  const historySection = document.getElementById("history");
  const historyBody = document.getElementById("history-body");
  const historyCount = document.getElementById("history-count");
  const historyStatusFilter = document.getElementById("history-status-filter");
  const historyClear = document.getElementById("history-clear");
  const historyExportCsv = document.getElementById("history-export-csv");
  const historyExportXlsx = document.getElementById("history-export-xlsx");
  const radarBips = document.getElementById("radar-bips");
  const radarCaption = document.getElementById("radar-caption");

  let leads = [];
  let filtered = [];
  let polling = false;

  const MODE_COPY = {
    sem_site: {
      hl: "ainda não têm site",
      lead: "Varremos o Google Maps e captamos <strong>só quem não tem site</strong> — telefone, nota e endereço prontos para o primeiro contato.",
      hint: "Comece pelos <strong>Mais recomendados</strong> — são os segmentos que mais compram site. Quanto mais específica a categoria, melhores os sinais: “pizzarias” rende mais que “restaurantes”.",
      empty: "Nenhum negócio sem site encontrado. Experimente aumentar o número de resultados ou trocar a categoria.",
    },
    todos: {
      hl: "têm ou não têm site",
      lead: "Varremos o Google Maps e mostramos <strong>todos os negócios</strong> da categoria — com ou sem site, para você comparar o mercado de uma vez.",
      hint: "Modo amplo: mostra tudo que foi captado. Combine com os filtros de nota e avaliações para refinar.",
      empty: "Nada encontrado para essa busca. Experimente outra cidade ou categoria.",
    },
    com_site: {
      hl: "já têm site",
      lead: "Varremos o Google Maps e mostramos <strong>quem já tem site</strong> — ótima porta de entrada para vender redesign, manutenção ou melhorias.",
      hint: "Foco em redesign: mostra quem já tem presença digital, priorizando nota, avaliações e telefone no score.",
      empty: "Nenhum negócio com site encontrado. Tente outra cidade ou categoria.",
    },
  };

  const STORAGE_KEY = "lume:settings";

  const saveSettings = () => {
    try {
      localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify({
          city: document.getElementById("city").value.trim(),
          category: categorySelect.value,
          categoryCustom: categoryCustom.value.trim(),
          mode: modeSelect.value,
          district: districtInput.value.trim(),
          limit: document.getElementById("limit").value,
          minRating: minRating.value,
          minReviews: minReviews.value,
          sortBy: sortBy.value,
          comPhone: comPhone.checked,
        })
      );
    } catch (_) {
      /* localStorage indisponível: segue sem persistir. */
    }
  };

  const loadSettings = () => {
    let saved = null;
    try {
      saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
    } catch (_) {
      saved = null;
    }
    if (!saved) return;
    const apply = (field, value) => {
      if (value !== undefined && value !== null && value !== "") field.value = value;
    };
    apply(document.getElementById("city"), saved.city);
    apply(categorySelect, saved.category);
    apply(categoryCustom, saved.categoryCustom);
    apply(modeSelect, saved.mode);
    apply(districtInput, saved.district);
    apply(document.getElementById("limit"), saved.limit);
    apply(minRating, saved.minRating);
    apply(minReviews, saved.minReviews);
    apply(sortBy, saved.sortBy);
    comPhone.checked = !!saved.comPhone;
    categoryCustom.hidden = categorySelect.value !== "__outro__";
  };

  const updateModeCopy = () => {
    const copy = MODE_COPY[modeSelect.value] || MODE_COPY.sem_site;
    modeHint.innerHTML = copy.hint;
    if (heroHl) heroHl.textContent = copy.hl;
    if (heroLead) heroLead.innerHTML = copy.lead;
    if (emptyText) emptyText.textContent = copy.empty;
  };

  const esc = (value) =>
    String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");

  const showAlert = (title, detail) => {
    alertBox.className = "alert";
    alertBox.innerHTML = `<strong>${esc(title)}</strong>${detail ? esc(detail) : ""}`;
    alertBox.hidden = false;
  };

  const hideAlert = () => {
    alertBox.hidden = true;
  };

  const formatPhone = (value) => {
    let digits = String(value || "").replace(/\D/g, "");
    if (digits.startsWith("55") && (digits.length === 12 || digits.length === 13)) digits = digits.slice(2);
    if (digits.startsWith("0") && !digits.startsWith("0800") && (digits.length === 11 || digits.length === 12)) digits = digits.slice(1);
    if (digits.length >= 11) return `(${digits.slice(0, 2)}) ${digits.slice(2, 7)}-${digits.slice(7, 11)}`;
    if (digits.length >= 10) return `(${digits.slice(0, 2)}) ${digits.slice(2, 6)}-${digits.slice(6, 10)}`;
    return String(value || "");
  };

  // '11988887777' -> 'https://wa.me/5511988887777'. 0800 e número torto ficam sem link.
  const whatsappLink = (value) => {
    let digits = String(value || "").replace(/\D/g, "");
    if (digits.startsWith("55") && (digits.length === 12 || digits.length === 13)) digits = digits.slice(2);
    if (digits.startsWith("0") || (digits.length !== 10 && digits.length !== 11)) return "";
    return `https://wa.me/55${digits}`;
  };

  const scoreBars = (score) => {
    const filled = Math.max(1, Math.min(4, Math.round(score / 25)));
    let bars = "";
    for (let i = 1; i <= 4; i++) bars += `<i class="${i <= filled ? "filled" : ""}"></i>`;
    return `<div class="score-bars">${bars}</div>`;
  };

  const renderStats = () => {
    const stats = {
      total: leads.length,
      sem_site: leads.filter((l) => l.sem_site).length,
      com_phone: leads.filter((l) => (l.phone || "").trim()).length,
      nota_media: leads.length
        ? (leads.reduce((acc, l) => acc + (l.rating || 0), 0) / leads.length).toFixed(1)
        : "0.0",
    };
    statsBox.innerHTML = `
      <div class="stat"><div class="stat-value">${stats.total}</div><div class="stat-label">Leads captados</div></div>
      <div class="stat stat-amber"><div class="stat-value">${stats.sem_site}</div><div class="stat-label">Sem site</div></div>
      <div class="stat stat-green"><div class="stat-value">${stats.com_phone}</div><div class="stat-label">Com telefone</div></div>
      <div class="stat stat-blue"><div class="stat-value">${stats.nota_media}</div><div class="stat-label">Nota média</div></div>
    `;
  };

  const renderBlips = () => {
    if (!radarBips) return;
    radarBips.innerHTML = "";
    const total = Math.min(leads.length, 16);
    for (let i = 0; i < total; i++) {
      const angle = i * 137.5;
      const radius = 24 + ((i * 17) % 46);
      const rad = (angle * Math.PI) / 180;
      const x = 50 + radius * Math.cos(rad);
      const y = 50 + radius * Math.sin(rad);
      const bip = document.createElement("span");
      bip.className = "bip";
      bip.style.left = `${x.toFixed(2)}%`;
      bip.style.top = `${y.toFixed(2)}%`;
      bip.style.animationDelay = `${i * 90}ms, ${0.5 + i * 0.09}s`;
      radarBips.appendChild(bip);
    }
    if (radarCaption) {
      radarCaption.textContent = `${total} sinal${total === 1 ? "" : "s"} captado${total === 1 ? "" : "s"}`;
      radarCaption.classList.add("live");
    }
  };

  const renderTable = () => {
    filtered = leads.filter((lead) => {
      if (filterPhone.checked && !(lead.phone || "").trim()) return false;
      const q = filterText.value.trim().toLowerCase();
      if (!q) return true;
      const haystack = `${lead.name} ${lead.address} ${lead.phone}`.toLowerCase();
      return haystack.includes(q);
    });

    tableBody.innerHTML = filtered
      .map((lead) => {
        const website = (lead.website || "").trim();
        const whatsapp = (lead.whatsapp || "").trim();
        const waLink = whatsappLink(whatsapp);
        const instagram = (lead.instagram || "").trim();
        const instaHandle = instagram ? "@" + instagram.replace(/^https?:\/\/(www\.)?(mobile\.)?instagram\.com\//i, "").replace(/\/+$/, "") : "";
        const rating = lead.rating || 0;
        return `
          <tr>
            <td><div class="score-cell"><span class="score-num">${esc(lead.score)}</span>${scoreBars(lead.score)}</div></td>
            <td><div class="lead-name">${esc(lead.name)}${lead.history_status ? ` <span class="status-badge status-${esc(lead.history_status)}">${esc(lead.history_status)}</span>` : ""}</div></td>
            <td>
              ${lead.sem_site
                ? `<span class="badge badge-nosite">Sem site</span>`
                : `<span class="badge badge-hassite">Tem site</span>`}
              ${website ? `<br/><a class="link" href="${esc(website)}" target="_blank" rel="noopener">${esc(website.replace(/^https?:\/\//, ""))}</a>` : ""}
            </td>
            <td class="mono">${esc(formatPhone(lead.phone)) || '<span class="rating-muted">—</span>'}</td>
            <td>${waLink ? `<a class="link-whats" href="${esc(waLink)}" target="_blank" rel="noopener"><span class="badge badge-whats">WhatsApp</span><br/><span class="mono">${esc(formatPhone(whatsapp))}</span></a>` : '<span class="rating-muted">—</span>'}</td>
            <td>${instagram ? `<a class="link-maps" href="${esc(instagram)}" target="_blank" rel="noopener">${esc(instaHandle)} ↗</a>` : '<span class="rating-muted">—</span>'}</td>
            <td>${rating ? `<span class="rating">★ ${esc(rating)}</span>` : '<span class="rating-muted">—</span>'}</td>
            <td class="mono">${esc(lead.reviews ?? "") || '<span class="rating-muted">—</span>'}</td>
            <td><div class="address">${esc(lead.address) || "—"}</div></td>
            <td>${lead.maps_url ? `<a class="link-maps" href="${esc(lead.maps_url)}" target="_blank" rel="noopener">Abrir no Maps ↗</a>` : '<span class="rating-muted">—</span>'}</td>
          </tr>
        `;
      })
      .join("");

    tableCount.textContent = `Mostrando ${filtered.length} de ${leads.length} leads`;
  };

  const setLoading = (loading) => {
    searchBtn.disabled = loading;
    searchBtnLabel.textContent = loading ? "Varrendo…" : "Varrer a cidade";
    if (loading) {
      const spinner = document.createElement("span");
      spinner.className = "spinner";
      searchBtn.prepend(spinner);
    } else {
      const spinner = searchBtn.querySelector(".spinner");
      if (spinner) spinner.remove();
    }
  };

  const updateProgress = (stage, current, total) => {
    progressStage.textContent = stage;
    if (total > 0) {
      const pct = Math.round((current / total) * 100);
      progressFill.style.width = `${Math.max(4, pct)}%`;
      progressDetail.textContent = `${current} de ${total}`;
    }
  };

  const pollJob = async (jobId) => {
    if (polling) return;
    polling = true;
    try {
      while (true) {
        const response = await fetch(`/api/search/status?job_id=${encodeURIComponent(jobId)}`);
        const data = await response.json();
        if (data.status === "running" || data.status === "queued") {
          updateProgress(data.stage, data.current, data.total);
          await new Promise((r) => setTimeout(r, 900));
          continue;
        }
        progressPanel.hidden = true;
        if (data.status === "error") {
          showAlert("Não foi possível buscar os leads", data.error || "Erro desconhecido.");
          return;
        }
        leads = data.leads || [];
        if (leads.length === 0) {
          emptyState.hidden = false;
          if (radarCaption) {
            radarCaption.textContent = "nenhum sinal";
            radarCaption.classList.remove("live");
          }
          return;
        }
        if (data.source === "apify") {
          sourceBadge.textContent = "Dados via Apify (fallback)";
        } else {
          sourceBadge.textContent = "Scraping local";
        }
        sourceBadge.hidden = false;
        renderBlips();
        renderStats();
        renderTable();
        results.hidden = false;
        results.scrollIntoView({ behavior: "smooth", block: "start" });
        return;
      }
    } catch (err) {
      showAlert("Erro ao acompanhar a busca", err.message);
    } finally {
      polling = false;
    }
  };

  categorySelect.addEventListener("change", () => {
    const isCustom = categorySelect.value === "__outro__";
    categoryCustom.hidden = !isCustom;
    if (isCustom) categoryCustom.focus();
  });

  modeSelect.addEventListener("change", updateModeCopy);

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    hideAlert();
    results.hidden = true;
    emptyState.hidden = true;
    sourceBadge.hidden = true;

    const isCustom = categorySelect.value === "__outro__";
    const category = (isCustom ? categoryCustom.value : categorySelect.value).trim();
    if (!category) {
      showAlert("Escolha o tipo de negócio", "Selecione uma categoria na lista ou digite uma personalizada.");
      return;
    }

    const payload = {
      city: document.getElementById("city").value.trim(),
      category,
      district: districtInput.value.trim(),
      mode: modeSelect.value,
      limit: Number(document.getElementById("limit").value),
      min_rating: Number(minRating.value),
      min_reviews: Number(minReviews.value),
      sort_by: sortBy.value,
      com_phone: comPhone.checked,
    };
    if (!payload.city) {
      showAlert("Informe a cidade", "Digite a cidade para buscar.");
      return;
    }

    saveSettings();

    if (radarCaption) {
      radarCaption.textContent = "varrendo a cidade…";
      radarCaption.classList.add("live");
    }

    setLoading(true);
    progressPanel.hidden = false;
    updateProgress("Preparando…", 0, 0);
    try {
      const response = await fetch("/api/search", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.error || "Erro inesperado ao iniciar a busca.");
      }
      await pollJob(data.job_id);
    } catch (err) {
      progressPanel.hidden = true;
      showAlert("Não foi possível iniciar a busca", err.message);
    } finally {
      setLoading(false);
    }
  });

  filterText.addEventListener("input", renderTable);
  filterPhone.addEventListener("change", renderTable);

  const downloadExport = async (response, format) => {
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = response.headers.get("X-Filename") || `leads.${format === "csv" ? "csv" : "xlsx"}`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  };

  const exportLeads = async (format) => {
    if (!filtered.length) return;
    const isCustom = categorySelect.value === "__outro__";
    const category = isCustom ? categoryCustom.value.trim() : categorySelect.value;
    try {
      const response = await fetch("/api/export", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          format,
          leads: filtered,
          city: document.getElementById("city").value.trim(),
          category,
        }),
      });
      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.error || "Falha ao exportar.");
      }
      await downloadExport(response, format);
    } catch (err) {
      showAlert("Não foi possível exportar", err.message);
    }
  };

  const exportHistory = async (format) => {
    const status = historyStatusFilter ? historyStatusFilter.value : "";
    try {
      const response = await fetch("/api/export/history", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ format, status }),
      });
      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.error || "Falha ao exportar.");
      }
      await downloadExport(response, format);
    } catch (err) {
      showAlert("Não foi possível exportar o histórico", err.message);
    }
  };

  const statusLabels = { novo: "novo", contatado: "contatado", recusou: "recusou", fechou: "fechou" };

  const loadHistory = async () => {
    if (!historyBody) return;
    const status = historyStatusFilter ? historyStatusFilter.value : "";
    try {
      const response = await fetch(`/api/leads${status ? `?status=${encodeURIComponent(status)}` : ""}`);
      const rows = await response.json();
      if (rows.length === 0) {
        historyBody.innerHTML = `<tr><td colspan="7" class="history-empty">Nenhum lead salvo ainda — faça uma busca para começar seu histórico.</td></tr>`;
        historyCount.textContent = "";
      } else {
        historyBody.innerHTML = rows
          .map((lead) => `
            <tr>
              <td><span class="status-badge status-${esc(lead.status)}">${esc(lead.status)}</span></td>
              <td><div class="lead-name">${esc(lead.name)}</div></td>
              <td class="mono">${esc(formatPhone(lead.phone)) || '<span class="rating-muted">—</span>'}</td>
              <td>${esc(lead.city)}</td>
              <td>${esc(lead.category)}</td>
              <td>${lead.rating ? `<span class="rating">★ ${esc(lead.rating)}</span>` : '<span class="rating-muted">—</span>'}</td>
              <td>
                <select class="history-status-select" data-id="${lead.id}">
                  ${Object.keys(statusLabels).map((s) => `<option value="${s}" ${s === lead.status ? "selected" : ""}>${statusLabels[s]}</option>`).join("")}
                </select>
              </td>
            </tr>
          `)
          .join("");
        historyCount.textContent = `${rows.length} lead${rows.length === 1 ? "" : "s"} no histórico`;
      }
      if (historySection) historySection.hidden = false;
    } catch (err) {
      historyCount.textContent = "";
    }
  };

  if (historyBody) {
    historyBody.addEventListener("change", async (event) => {
      const select = event.target;
      if (!select.classList.contains("history-status-select")) return;
      try {
        await fetch(`/api/leads/${select.dataset.id}/status`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ status: select.value }),
        });
      } catch (err) {
        showAlert("Não foi possível atualizar o status", err.message);
      }
      loadHistory();
    });
    if (historyStatusFilter) historyStatusFilter.addEventListener("change", loadHistory);
    if (historyClear) {
      historyClear.addEventListener("click", async () => {
        if (!confirm("Apagar TODOS os leads do histórico? Essa ação não pode ser desfeita.")) return;
        try {
          const response = await fetch("/api/leads/clear", { method: "POST" });
          if (!response.ok) throw new Error("Falha ao limpar o histórico.");
          loadHistory();
        } catch (err) {
          showAlert("Não foi possível limpar o histórico", err.message);
        }
      });
    }
    loadHistory();
  }

  exportCsv.addEventListener("click", () => exportLeads("csv"));
  exportXlsx.addEventListener("click", () => exportLeads("xlsx"));
  if (historyExportCsv) historyExportCsv.addEventListener("click", () => exportHistory("csv"));
  if (historyExportXlsx) historyExportXlsx.addEventListener("click", () => exportHistory("xlsx"));

  const revealOnScroll = () => {
    const items = document.querySelectorAll("[data-reveal]");
    if (!("IntersectionObserver" in window)) {
      items.forEach((el) => el.classList.add("revealed"));
      return;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("revealed");
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.12 }
    );
    items.forEach((el) => observer.observe(el));
  };

  revealOnScroll();
  loadSettings();
  updateModeCopy();
})();