const form = document.getElementById("form");
const urlInput = document.getElementById("url");
const goBtn = document.getElementById("go");
const errorEl = document.getElementById("error");
const statusEl = document.getElementById("status");
const trackEl = document.getElementById("track");
const trackTitle = document.getElementById("trackTitle");
const trackMeta = document.getElementById("trackMeta");
const dl = document.getElementById("dl");

let pollTimer = null;

const STAGE_LABEL = {
  queued: "queued",
  probing: "probing source",
  fetching: "pulling stream",
  encoding: "encoding mp3",
  ready: "ready · pressed",
  error: "fault",
};

function showError(msg) {
  errorEl.textContent = "// " + msg;
  errorEl.hidden = false;
  document.body.classList.remove("working");
  document.body.classList.add("error");
  statusEl.textContent = "fault";
  goBtn.disabled = false;
}

function clearError() {
  errorEl.hidden = true;
  document.body.classList.remove("error");
}

function fmtBytes(n) {
  if (!n) return "—";
  const mb = n / (1024 * 1024);
  return mb >= 1 ? mb.toFixed(2) + " MB" : (n / 1024).toFixed(0) + " KB";
}

function fmtDuration(s) {
  if (!s) return "";
  const m = Math.floor(s / 60);
  const r = Math.round(s % 60).toString().padStart(2, "0");
  return `${m}:${r}`;
}

async function pollStatus(jobId) {
  try {
    const r = await fetch(`/status/${jobId}`);
    if (!r.ok) throw new Error("status check failed");
    const job = await r.json();

    const stage = job.stage || "queued";
    const label = STAGE_LABEL[stage] || stage;
    const pct = job.progress ? Math.round(job.progress) : 0;

    if (stage === "fetching") {
      statusEl.textContent = `${label} · ${pct}%`;
    } else {
      statusEl.textContent = label;
    }

    if (stage === "ready") {
      clearTimeout(pollTimer);
      document.body.classList.remove("working");
      goBtn.disabled = false;

      trackTitle.textContent = job.title || "untitled";
      const bits = [];
      if (job.uploader) bits.push(job.uploader);
      if (job.duration) bits.push(fmtDuration(job.duration));
      bits.push(fmtBytes(job.size));
      trackMeta.textContent = bits.join("  ·  ");
      dl.href = `/download/${jobId}`;
      trackEl.hidden = false;
      return;
    }

    if (stage === "error") {
      clearTimeout(pollTimer);
      showError(job.error || "extraction failed");
      return;
    }

    pollTimer = setTimeout(() => pollStatus(jobId), 700);
  } catch (e) {
    clearTimeout(pollTimer);
    showError(e.message || "lost contact with server");
  }
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const url = urlInput.value.trim();
  if (!url) return;

  clearError();
  trackEl.hidden = true;
  goBtn.disabled = true;
  document.body.classList.add("working");
  statusEl.textContent = "transmitting…";

  try {
    const r = await fetch("/convert", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ url }),
    });
    const data = await r.json();
    if (!r.ok) throw new Error(data.error || "rejected");
    pollStatus(data.job_id);
  } catch (err) {
    showError(err.message);
  }
});

urlInput.addEventListener("input", () => {
  if (!errorEl.hidden) clearError();
});
