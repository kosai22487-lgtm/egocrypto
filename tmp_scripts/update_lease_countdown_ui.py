from pathlib import Path

p = Path("templates/admin.html")
if not p.exists():
    raise FileNotFoundError("templates/admin.html not found")

src = p.read_text(encoding="utf-8")

start_tag = "<!-- === ADMIN LEASE TIMER UI START === -->"
end_tag = "<!-- === ADMIN LEASE TIMER UI END === -->"

if start_tag in src and end_tag in src:
    s_idx = src.index(start_tag)
    e_idx = src.index(end_tag) + len(end_tag)
    src = src[:s_idx] + src[e_idx:]

panel_html = f"""{start_tag}
<div id="admin-lease-panel" class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 mt-4 mb-2">
  <div id="lease-warning-banner" class="hidden mb-3 p-3.5 rounded-xl bg-amber-500/15 border border-amber-400/40 text-amber-200 text-sm flex items-center justify-between gap-3">
    <div>
      <strong>Lease Warning:</strong> <span id="lease-warning-text">Admin lease is expiring soon.</span>
    </div>
    <span class="text-xs px-2.5 py-1 rounded-lg bg-amber-400/20 font-semibold">Expiring Soon</span>
  </div>

  <div class="rounded-2xl bg-slate-900/90 border border-slate-700/80 p-4 text-slate-100 shadow-lg">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div>
        <h3 class="text-sm font-bold tracking-wide text-emerald-300 uppercase">Admin Dashboard Lease Timer</h3>
        <p id="lease-status-summary" class="text-xs text-slate-300 mt-0.5">Loading lease timer status...</p>
      </div>
      <div class="flex items-center gap-2.5">
        <span id="lease-status-badge" class="text-xs px-3 py-1 rounded-full bg-slate-800 border border-slate-600 text-slate-300 font-semibold">Checking...</span>
        <button id="lease-reset-toggle-btn" type="button" onclick="toggleLeaseEditor(true)"
                class="hidden px-3.5 py-1.5 rounded-xl bg-amber-500/20 hover:bg-amber-500/30 border border-amber-400/50 text-amber-200 text-xs font-bold transition">
          Reset
        </button>
      </div>
    </div>

    <div id="lease-countdown-box" class="hidden mt-3 p-3.5 rounded-xl bg-slate-950/90 border border-slate-800 flex flex-wrap items-center justify-between gap-3">
      <div>
        <div class="text-[11px] uppercase tracking-wider text-slate-400">Countdown Remaining</div>
        <div id="lease-live-countdown" class="text-lg sm:text-xl font-mono font-bold text-emerald-300 mt-0.5">--d --h --m --s</div>
      </div>
      <div id="lease-expires-label" class="text-xs text-slate-400"></div>
    </div>

    <div id="lease-editor-box" class="mt-3 pt-3 border-t border-slate-800">
      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2.5 items-end">
        <div>
          <label class="block text-[11px] text-slate-400 mb-1">Lease Days (e.g. 30, 31)</label>
          <input id="lease-days-input" type="number" min="1" max="3650" value="30"
                 class="w-full px-3 py-2 rounded-xl bg-slate-950 border border-slate-700 text-sm text-white focus:outline-none focus:border-emerald-400">
        </div>
        <div>
          <label class="block text-[11px] text-slate-400 mb-1">Warning Days</label>
          <input id="lease-warn-days-input" type="number" min="1" max="365" value="3"
                 class="w-full px-3 py-2 rounded-xl bg-slate-950 border border-slate-700 text-sm text-white focus:outline-none focus:border-emerald-400">
        </div>
        <div class="sm:col-span-2">
          <label class="block text-[11px] text-slate-400 mb-1">Long Lease Password (min 12 chars)</label>
          <input id="lease-password-input" type="password" placeholder="Enter long password (12+ chars)..."
                 class="w-full px-3 py-2 rounded-xl bg-slate-950 border border-slate-700 text-sm text-white focus:outline-none focus:border-emerald-400">
        </div>
        <div class="flex gap-2">
          <button type="button" onclick="submitLeaseTimer('set')"
                  class="flex-1 px-3.5 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold transition">
            Set / Reset
          </button>
          <button id="lease-cancel-edit-btn" type="button" onclick="toggleLeaseEditor(false)"
                  class="hidden px-3 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-600 text-xs font-bold transition">
            Cancel
          </button>
          <button type="button" onclick="submitLeaseTimer('clear')"
                  class="px-3 py-2 rounded-xl bg-slate-800 hover:bg-rose-600 text-slate-200 hover:text-white border border-slate-600 text-xs font-bold transition"
                  title="Clear Lease Timer">
            Clear
          </button>
        </div>
      </div>
    </div>

    <p id="lease-action-msg" class="text-xs mt-2.5 text-slate-400"></p>
  </div>
</div>

<script>
(function() {{
  let currentLease = null;
  let editorUnlocked = false;
  let countdownInterval = null;

  function formatCountdown(remainingSeconds) {{
    const sec = Math.max(0, parseInt(remainingSeconds || 0, 10));
    const days = Math.floor(sec / 86400);
    const hours = Math.floor((sec % 86400) / 3600);
    const mins = Math.floor((sec % 3600) / 60);
    const remSec = sec % 60;
    const pad = (n) => String(n).padStart(2, '0');
    return `${{days}}d ${{pad(hours)}}h ${{pad(mins)}}m ${{pad(remSec)}}s`;
  }}

  function updateLiveCountdownTick() {{
    const cdEl = document.getElementById('lease-live-countdown');
    if (!cdEl || !currentLease || !currentLease.active || !currentLease.expires_at) return;
    const expMs = Date.parse(currentLease.expires_at);
    if (Number.isNaN(expMs)) return;
    const diffSec = Math.max(0, Math.floor((expMs - Date.now()) / 1000));
    cdEl.textContent = formatCountdown(diffSec);
    if (diffSec <= 0 && !currentLease.expired) {{
      currentLease.expired = true;
      renderLeaseStatus(currentLease);
    }}
  }}

  function syncVisibility() {{
    const editorBox = document.getElementById('lease-editor-box');
    const resetBtn = document.getElementById('lease-reset-toggle-btn');
    const cancelBtn = document.getElementById('lease-cancel-edit-btn');
    const countdownBox = document.getElementById('lease-countdown-box');

    const hasActiveTimer = Boolean(currentLease && currentLease.active);

    if (countdownBox) {{
      if (hasActiveTimer) countdownBox.classList.remove('hidden');
      else countdownBox.classList.add('hidden');
    }}

    if (!hasActiveTimer) {{
      if (editorBox) editorBox.classList.remove('hidden');
      if (resetBtn) resetBtn.classList.add('hidden');
      if (cancelBtn) cancelBtn.classList.add('hidden');
      return;
    }}

    if (editorUnlocked) {{
      if (editorBox) editorBox.classList.remove('hidden');
      if (resetBtn) resetBtn.classList.add('hidden');
      if (cancelBtn) cancelBtn.classList.remove('hidden');
    }} else {{
      if (editorBox) editorBox.classList.add('hidden');
      if (resetBtn) resetBtn.classList.remove('hidden');
      if (cancelBtn) cancelBtn.classList.add('hidden');
    }}
  }}

  window.toggleLeaseEditor = function(show) {{
    editorUnlocked = Boolean(show);
    const msgEl = document.getElementById('lease-action-msg');
    if (editorUnlocked && msgEl) {{
      msgEl.textContent = 'Enter your long lease password to set or reset the timer.';
      msgEl.className = 'text-xs mt-2.5 text-amber-300';
    }} else if (msgEl) {{
      msgEl.textContent = '';
    }}
    syncVisibility();
  }};

  function renderLeaseStatus(lease) {{
    currentLease = lease || null;
    const summaryEl = document.getElementById('lease-status-summary');
    const badgeEl = document.getElementById('lease-status-badge');
    const warnBanner = document.getElementById('lease-warning-banner');
    const warnText = document.getElementById('lease-warning-text');
    const warnInput = document.getElementById('lease-warn-days-input');
    const expLabel = document.getElementById('lease-expires-label');

    if (!summaryEl || !badgeEl) return;

    if (!lease || !lease.active) {{
      editorUnlocked = false;
      summaryEl.textContent = 'No active lease timer set (Admin dashboard unrestricted by lease).';
      badgeEl.textContent = 'UNLIMITED';
      badgeEl.className = 'text-xs px-3 py-1 rounded-full bg-slate-800 border border-slate-600 text-slate-300 font-semibold';
      if (warnBanner) warnBanner.classList.add('hidden');
      if (expLabel) expLabel.textContent = '';
      syncVisibility();
      return;
    }}

    if (warnInput && lease.warning_days) {{
      warnInput.value = lease.warning_days;
    }}

    const remDays = lease.remaining_days ?? 0;
    const expStr = lease.expires_at ? new Date(lease.expires_at).toLocaleString() : '';
    if (expLabel) {{
      expLabel.textContent = expStr ? `Expires: ${{expStr}}` : '';
    }}

    if (lease.expired) {{
      summaryEl.textContent = `Lease expired at ${{expStr}}. Admin actions are locked.`;
      badgeEl.textContent = 'EXPIRED';
      badgeEl.className = 'text-xs px-3 py-1 rounded-full bg-rose-500/20 border border-rose-400/50 text-rose-300 font-semibold';
      if (warnBanner) warnBanner.classList.add('hidden');
    }} else if (lease.warning) {{
      summaryEl.textContent = `Remaining: ~${{remDays}} day(s)`;
      badgeEl.textContent = `WARNING (${{remDays}}d left)`;
      badgeEl.className = 'text-xs px-3 py-1 rounded-full bg-amber-500/20 border border-amber-400/50 text-amber-300 font-semibold';
      if (warnBanner && warnText) {{
        warnText.textContent = `Admin lease expires in ~${{remDays}} day(s) (within ${{lease.warning_days}}-day warning window).`;
        warnBanner.classList.remove('hidden');
      }}
    }} else {{
      summaryEl.textContent = `Remaining: ~${{remDays}} day(s)`;
      badgeEl.textContent = `ACTIVE (${{remDays}}d left)`;
      badgeEl.className = 'text-xs px-3 py-1 rounded-full bg-emerald-500/20 border border-emerald-400/50 text-emerald-300 font-semibold';
      if (warnBanner) warnBanner.classList.add('hidden');
    }}

    updateLiveCountdownTick();
    syncVisibility();
  }}

  async function loadLeaseStatus() {{
    try {{
      const res = await fetch('/api/admin/lease-timer');
      const data = await res.json();
      if (data && data.ok) {{
        renderLeaseStatus(data.lease);
      }}
    }} catch (e) {{
      console.error('Failed to load lease timer:', e);
    }}
  }}

  window.submitLeaseTimer = async function(action) {{
    const days = parseInt(document.getElementById('lease-days-input').value || '30', 10);
    const warningDays = parseInt(document.getElementById('lease-warn-days-input').value || '3', 10);
    const leasePassword = document.getElementById('lease-password-input').value || '';
    const msgEl = document.getElementById('lease-action-msg');

    if (msgEl) {{
      msgEl.textContent = 'Processing...';
      msgEl.className = 'text-xs mt-2.5 text-slate-300';
    }}

    try {{
      const res = await fetch('/api/admin/lease-timer', {{
        method: 'POST',
        headers: {{ 'Content-Type': 'application/json' }},
        body: JSON.stringify({{
          action: action,
          days: days,
          warning_days: warningDays,
          lease_password: leasePassword
        }})
      }});
      const data = await res.json();
      if (res.ok && data.ok) {{
        document.getElementById('lease-password-input').value = '';
        editorUnlocked = false;
        if (msgEl) {{
          msgEl.textContent = data.message || 'Updated successfully.';
          msgEl.className = 'text-xs mt-2.5 text-emerald-400 font-semibold';
        }}
        renderLeaseStatus(data.lease);
      }} else {{
        if (msgEl) {{
          msgEl.textContent = data.error || 'Failed to update lease timer.';
          msgEl.className = 'text-xs mt-2.5 text-rose-400 font-semibold';
        }}
      }}
    }} catch (e) {{
      if (msgEl) {{
        msgEl.textContent = 'Network error while updating lease timer.';
        msgEl.className = 'text-xs mt-2.5 text-rose-400 font-semibold';
      }}
    }}
  }};

  document.addEventListener('DOMContentLoaded', function() {{
    loadLeaseStatus();
    if (!countdownInterval) {{
      countdownInterval = setInterval(updateLiveCountdownTick, 1000);
    }}
  }});
}})();
</script>
{end_tag}
"""

if "<body" in src:
    idx = src.find("<body")
    close_idx = src.find(">", idx)
    if close_idx != -1:
        src = src[:close_idx + 1] + "\n" + panel_html + src[close_idx + 1:]
    else:
        src = panel_html + "\n" + src
else:
    src = panel_html + "\n" + src

p.write_text(src, encoding="utf-8")
print("Successfully updated templates/admin.html with countdown and reset-to-reveal UI")
