const state = {
  studies: [],
  selectedStudyId: null,
  selectedMemoId: null,
  activeJobId: null,
};

document.addEventListener("DOMContentLoaded", () => {
  bindRevealAnimations();
  bindHeroMotion();
  bindModeSelector();
  bindFileLabels();
  bindStudyForm();
  loadStudies();
});

function bindRevealAnimations() {
  const observer = new IntersectionObserver(
    (entries) => {
      for (const entry of entries) {
        if (entry.isIntersecting) {
          entry.target.classList.add("is-visible");
        }
      }
    },
    { threshold: 0.15 }
  );
  document.querySelectorAll(".reveal").forEach((node) => observer.observe(node));
}

function bindHeroMotion() {
  const plane = document.querySelector(".hero-plane");
  const visual = document.querySelector(".hero-visual");
  if (!plane || !visual) {
    return;
  }
  visual.addEventListener("pointermove", (event) => {
    const bounds = visual.getBoundingClientRect();
    const x = (event.clientX - bounds.left) / bounds.width - 0.5;
    const y = (event.clientY - bounds.top) / bounds.height - 0.5;
    plane.style.transform = `rotateX(${(-y * 7).toFixed(2)}deg) rotateY(${(x * 10).toFixed(2)}deg) translateY(-4px)`;
  });
  visual.addEventListener("pointerleave", () => {
    plane.style.transform = "rotateX(0deg) rotateY(0deg)";
  });
}

function bindModeSelector() {
  const selectorInput = document.getElementById("selector-input");
  document.querySelectorAll('input[name="mode"]').forEach((input) => {
    input.addEventListener("change", () => {
      selectorInput.value = input.value === "eod" ? "1545" : "16:00";
    });
  });
}

function bindFileLabels() {
  const bindings = [
    ["option-files", "option-files-label", "Choose CSV or ZIP files"],
    ["future-files", "future-files-label", "Add ES sidecar CSVs"],
    ["chart-history-file", "chart-history-label", "Add chart history CSV or JSON"],
  ];
  for (const [inputId, labelId, emptyLabel] of bindings) {
    const input = document.getElementById(inputId);
    const label = document.getElementById(labelId);
    if (!input || !label) {
      continue;
    }
    input.addEventListener("change", () => {
      const count = input.files?.length ?? 0;
      label.textContent = count ? `${count} file${count > 1 ? "s" : ""} selected` : emptyLabel;
    });
  }
}

function bindStudyForm() {
  const form = document.getElementById("study-form");
  if (!form) {
    return;
  }
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const formData = new FormData(form);
    updateJobStatus("Submitting");
    writeJobLog("Uploading files and creating the study job.");
    try {
      const response = await fetch("/api/studies", {
        method: "POST",
        body: formData,
      });
      if (!response.ok) {
        const payload = await response.json();
        throw new Error(payload.detail ?? "Failed to create study");
      }
      const payload = await response.json();
      state.activeJobId = payload.job_id;
      renderJob(payload);
      if (payload.status === "SUCCEEDED" || payload.status === "FAILED") {
        await loadStudies(payload.study_id);
        return;
      }
      pollJob(payload.job_id, payload.study_id);
    } catch (error) {
      updateJobStatus("Failed");
      writeJobLog(String(error));
    }
  });
}

async function pollJob(jobId, studyId) {
  const tick = async () => {
    const response = await fetch(`/api/jobs/${jobId}`);
    if (!response.ok) {
      updateJobStatus("Failed");
      writeJobLog("Lost job status.");
      return;
    }
    const payload = await response.json();
    renderJob(payload);
    if (payload.status === "SUCCEEDED" || payload.status === "FAILED") {
      await loadStudies(studyId);
      return;
    }
    window.setTimeout(tick, 900);
  };
  await tick();
}

async function loadStudies(preferredStudyId = null) {
  const response = await fetch("/api/studies");
  if (!response.ok) {
    return;
  }
  state.studies = await response.json();
  renderStudyList();
  const nextStudy =
    preferredStudyId ||
    state.selectedStudyId ||
    state.studies[0]?.study_id ||
    null;
  if (nextStudy) {
    await selectStudy(nextStudy);
  }
}

function renderStudyList() {
  const container = document.getElementById("study-list");
  if (!container) {
    return;
  }
  if (!state.studies.length) {
    container.innerHTML = '<p class="empty-state">No studies yet. Upload official files to create the first run.</p>';
    return;
  }
  container.innerHTML = "";
  for (const study of state.studies) {
    const button = document.createElement("button");
    button.className = `study-item${study.study_id === state.selectedStudyId ? " active" : ""}`;
    button.type = "button";
    button.innerHTML = `
      <p class="study-title">${escapeHtml(study.study_id)}</p>
      <p class="study-meta">
        ${study.snapshot_count} snapshots · ${study.source_count} sources ·
        validation ${formatState(study.validation_pass)} · flagship ${formatState(study.pass_flag)}
      </p>
      <p class="study-meta">
        matched pairs ${study.matched_pair_count ?? "—"} · max EWR divergence ${formatNumber(study.max_ewr_divergence)}
      </p>
    `;
    button.addEventListener("click", () => selectStudy(study.study_id));
    container.appendChild(button);
  }
}

async function selectStudy(studyId) {
  const response = await fetch(`/api/studies/${encodeURIComponent(studyId)}`);
  if (!response.ok) {
    return;
  }
  const detail = await response.json();
  state.selectedStudyId = studyId;
  state.selectedMemoId = Object.keys(detail.memos ?? {})[0] ?? null;
  renderStudyList();
  renderStudyDetail(detail);
}

function renderStudyDetail(detail) {
  const summary = document.getElementById("detail-summary");
  const summaryMarkdown = document.getElementById("summary-markdown");
  const failureMarkdown = document.getElementById("failure-markdown");
  const memoTabs = document.getElementById("memo-tabs");
  const memoContent = document.getElementById("memo-content");

  const packageArtifact = detail.package;
  const validation = detail.validation;
  const flagship = detail.flagship;
  const menuExpansions = detail.menu_expansions ?? [];
  const sourceArtifacts = detail.source_artifacts ?? [];

  summary.innerHTML = `
    <div>
      <p class="eyebrow">Selected Study</p>
      <h3>${escapeHtml(detail.study_id)}</h3>
      <p class="detail-meta">
        Validation ${formatState(validation?.pass_flag)} · Flagship ${formatState(flagship?.pass_flag)}
      </p>
    </div>
    <div class="detail-stat-row">
      <div class="detail-stat">
        <span>Snapshots</span>
        <strong>${packageArtifact?.snapshot_ids?.length ?? 0}</strong>
      </div>
      <div class="detail-stat">
        <span>Sources</span>
        <strong>${sourceArtifacts.length}</strong>
      </div>
      <div class="detail-stat">
        <span>Matched pairs</span>
        <strong>${flagship?.summary_metrics?.matched_pair_count ?? "—"}</strong>
      </div>
      <div class="detail-stat">
        <span>Max EWR divergence</span>
        <strong>${formatNumber(flagship?.summary_metrics?.max_ewr_divergence)}</strong>
      </div>
      <div class="detail-stat">
        <span>Hard fails</span>
        <strong>${flagship?.summary_metrics?.hard_fail_count ?? "—"}</strong>
      </div>
      <div class="detail-stat">
        <span>Menu expansions</span>
        <strong>${menuExpansions.length}</strong>
      </div>
    </div>
    <div class="detail-stat-row">
      <div class="detail-stat">
        <span>Source lineage</span>
        <strong>${sourceArtifacts.map((artifact) => escapeHtml(artifact.source_type)).join("<br />")}</strong>
      </div>
      <div class="detail-stat">
        <span>Validation failures</span>
        <strong>${(validation?.failure_messages ?? []).length}</strong>
      </div>
    </div>
  `;

  summaryMarkdown.textContent = detail.summary_markdown ?? "No flagship summary available.";
  failureMarkdown.textContent = detail.failure_appendix_markdown ?? "No failure appendix available.";

  memoTabs.innerHTML = "";
  const memoIds = Object.keys(detail.memos ?? {});
  if (!memoIds.length) {
    memoContent.textContent = "No memo selected.";
    return;
  }
  if (!state.selectedMemoId || !detail.memos[state.selectedMemoId]) {
    state.selectedMemoId = memoIds[0];
  }
  for (const memoId of memoIds) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = memoId;
    button.className = memoId === state.selectedMemoId ? "active" : "";
    button.addEventListener("click", () => {
      state.selectedMemoId = memoId;
      renderStudyDetail(detail);
    });
    memoTabs.appendChild(button);
  }
  memoContent.textContent = detail.memos[state.selectedMemoId] ?? "No memo selected.";
}

function renderJob(job) {
  updateJobStatus(job.status);
  writeJobLog(
    `${job.status} · ${job.message}${job.error ? `\n${job.error}` : ""}`
  );
}

function updateJobStatus(value) {
  const pill = document.getElementById("job-status-pill");
  if (pill) {
    pill.textContent = value;
  }
}

function writeJobLog(text) {
  const container = document.getElementById("job-log");
  if (!container) {
    return;
  }
  container.innerHTML = `<div class="job-log-entry"><p>${escapeHtml(text).replace(/\n/g, "<br />")}</p></div>`;
}

function formatState(value) {
  if (value === true) {
    return "pass";
  }
  if (value === false) {
    return "fail";
  }
  return "pending";
}

function formatNumber(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return "—";
  }
  return Number(value).toFixed(2);
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}
