(function () {
  'use strict';

  // ---- TOAST ----
  function showToast(msg, ms) {
    ms = ms || 4000;
    var t = document.getElementById('sim-toast');
    t.textContent = msg;
    t.classList.add('show');
    setTimeout(function () { t.classList.remove('show'); }, ms);
  }

  // ---- TAB SWITCHER ----
  window.switchTab = function (btn, groupPrefix, targetId) {
    var parent = btn.closest('.panel-body');
    parent.querySelectorAll('.hex-tab, .cell-tab').forEach(function (b) { b.classList.remove('active'); });
    parent.querySelectorAll('.hex-content, .cell-content').forEach(function (c) { c.classList.remove('active'); });
    btn.classList.add('active');
    document.getElementById(targetId).classList.add('active');
  };

  // ---- NAND GRID INIT ----
  function initGrid(arch) {
    var grid = document.getElementById(arch + '-nand-grid');
    if (!grid) return;
    grid.innerHTML = '';
    var count = (arch === 'tlc') ? 96 : 128;
    for (var i = 0; i < count; i++) {
      var d = document.createElement('div');
      d.className = 'nand-block b-clean-' + arch;
      grid.appendChild(d);
    }
  }

  document.addEventListener('DOMContentLoaded', function () {
    initGrid('tlc');
    initGrid('qlc');
  });

  // ---- REPAIR TIER MAPPING ----
  function actionToTierIndex(action) {
    if (!action) return -1;
    var a = action.toLowerCase();
    if (a.indexOf('proofreading') !== -1) return 0;
    if (a.indexOf('hamming') !== -1) return 1;
    if (a.indexOf('excision') !== -1) return 2;
    if (a.indexOf('ldpc') !== -1 || a.indexOf('reed') !== -1) return 3;
    if (a.indexOf('homologous') !== -1 || a.indexOf('recombination') !== -1) return 4;
    return 5;
  }

  // ---- NAND GRID ANIMATION ----
  function animateGrid(arch, affectedCount, score) {
    var grid = document.getElementById(arch + '-nand-grid');
    var blocks = Array.prototype.slice.call(grid.querySelectorAll('.nand-block'));
    blocks.forEach(function (b) { b.className = 'nand-block b-clean-' + arch; });
    var errCount  = Math.min(affectedCount, blocks.length);
    var repCount  = Math.max(1, Math.floor(errCount * 0.7));
    var critCount = score > 0.7 ? Math.floor(errCount * 0.3) : 0;
    var indices   = blocks.map(function (_, i) { return i; }).sort(function () { return Math.random() - 0.5; });
    var ptr = 0;
    for (var i = 0; i < critCount && ptr < indices.length; i++, ptr++) {
      blocks[indices[ptr]].className = 'nand-block b-err-' + arch;
    }
    for (var j = 0; j < (errCount - critCount) && ptr < indices.length; j++, ptr++) {
      blocks[indices[ptr]].className = 'nand-block b-warn-' + arch;
    }
    setTimeout(function () {
      indices.slice(0, repCount).forEach(function (idx) {
        blocks[idx].className = 'nand-block b-rep-' + arch;
      });
    }, 800);
  }

  // ---- LEVEL COLOR ----
  function levelColor(level, maxLevel) {
    var pct = level / maxLevel;
    if (pct < 0.33) return '#2e7d6f';
    if (pct < 0.66) return '#b87c2a';
    return '#c0392b';
  }

  // ---- BUILD TLC TABLE ----
  function buildTlcTable(tableId, rows) {
    var tbl = document.getElementById(tableId);
    if (!tbl) return;
    var tbody = tbl.querySelector('tbody');
    tbody.innerHTML = '';
    if (!rows || rows.length === 0) {
      tbody.innerHTML = '<tr><td colspan="4" style="text-align:center;color:var(--text-muted);padding:16px;">No data.</td></tr>';
      return;
    }
    rows.forEach(function (r) {
      var tr = document.createElement('tr');
      var color = levelColor(r.level, 7);
      tr.innerHTML =
        '<td>' + r.symbol + '</td>' +
        '<td><span style="font-family:var(--ff-mono);letter-spacing:.12em;">' + r.bits + '</span></td>' +
        '<td><span class="level-badge" style="background:' + color + '22;color:' + color + ';border:1px solid ' + color + '44;">L' + r.level + '</span></td>' +
        '<td style="color:' + color + ';font-weight:600;">' + r.state + '</td>';
      tbody.appendChild(tr);
    });
  }

  // ---- BUILD QLC TABLE ----
  function buildQlcTable(tableId, rows) {
    var tbl = document.getElementById(tableId);
    if (!tbl) return;
    var tbody = tbl.querySelector('tbody');
    tbody.innerHTML = '';
    if (!rows || rows.length === 0) {
      tbody.innerHTML = '<tr><td colspan="3" style="text-align:center;color:var(--text-muted);padding:16px;">No data.</td></tr>';
      return;
    }
    rows.forEach(function (r) {
      var tr = document.createElement('tr');
      var color = levelColor(r.level, 15);
      tr.innerHTML =
        '<td>' + r.cell + '</td>' +
        '<td><span style="font-family:var(--ff-mono);letter-spacing:.12em;">' + r.bits + '</span></td>' +
        '<td><span class="level-badge" style="background:' + color + '22;color:' + color + ';border:1px solid ' + color + '44;">L' + r.level + '</span></td>';
      tbody.appendChild(tr);
    });
  }

  // ---- MAIN UI UPDATE ----
  function updatePredictor(arch, data) {
    var score  = data.risk_score;
    var isCrit = data.critical;

    // AI JSON display
    var jsonStr = JSON.stringify({
      "risk_score": Number(score.toFixed(3)),
      "action": data.repair_action,
      "confidence": Number((data.confidence || 0.94).toFixed(2)),
      "error_type": data.error_type
    }, null, 2);
    document.getElementById(arch + '-json-display').textContent = jsonStr;

    // Gauge
    var fill = document.getElementById(arch + '-gauge-fill');
    fill.style.width = Math.round(score * 100) + '%';
    fill.style.background = score < 0.4 ? '#2e7d6f' : score < 0.75 ? '#b87c2a' : '#c0392b';
    var lbl = document.getElementById(arch + '-gauge-label');
    lbl.textContent = 'Score: ' + score.toFixed(2);
    lbl.style.color = fill.style.background;

    // Repair tiers
    for (var t = 0; t <= 5; t++) {
      document.getElementById(arch + '-tier-' + t).className = 'repair-tier';
    }
    var tIdx = actionToTierIndex(data.repair_action);
    if (tIdx >= 0) {
      document.getElementById(arch + '-tier-' + tIdx).classList.add(isCrit ? 'active-critical' : 'active-repair');
    }

    // 4-stage pipeline
    document.getElementById(arch + '-raw-data').textContent  = data.hex_raw;
    document.getElementById(arch + '-enc-data').textContent  = data.hex_encoded;
    document.getElementById(arch + '-cell-states').textContent = 'Voltage Lvl: ' + data.cell_states;
    document.getElementById(arch + '-cor-data').textContent  = data.hex_corrupted;
    var repEl = document.getElementById(arch + '-rep-data');
    repEl.textContent  = data.hex_repaired;
    repEl.style.color  = (data.recovery_success >= 1.0) ? 'var(--tlc)' : 'var(--risk-high)';

    // Mathematical Diffs Render 
    if (data.metrics) {
      document.getElementById(arch + '-diff-logical').textContent = data.metrics.original_bytes.toLocaleString() + ' Bytes';
      document.getElementById(arch + '-diff-cells').textContent = data.metrics.cells_used.toLocaleString() + ' Cells';
      document.getElementById(arch + '-diff-damage').textContent = data.metrics.byte_diffs.toLocaleString() + ' Byte Diffs';
      document.getElementById(arch + '-diff-unrecovered').textContent = data.metrics.unrecovered_bytes.toLocaleString() + ' Unrecovered Bytes';
      
      // NEW METRICS RENDER
      var recRate = data.metrics.recovery_rate.toFixed(1);
      document.getElementById(arch + '-diff-recovery').textContent = recRate + '% Fixed';
      
      var acc = data.metrics.overall_accuracy.toFixed(2);
      document.getElementById(arch + '-diff-accuracy').textContent = acc + '% Intact';
      
      // Color-code the accuracy
      var accEl = document.getElementById(arch + '-diff-accuracy');
      if (data.metrics.overall_accuracy < 90) {
          accEl.style.color = 'var(--risk-high)';
      } else if (data.metrics.overall_accuracy < 100) {
          accEl.style.color = 'var(--risk-mid)';
      } else {
          accEl.style.color = 'var(--tlc)';
      }
    }

    // Hex previews
    if (data.hex_previews) {
      document.getElementById(arch + '-hexblock-orig').textContent = data.hex_previews.original  || '—';
      document.getElementById(arch + '-hexblock-corr').textContent = data.hex_previews.corrupted || '—';
      document.getElementById(arch + '-hexblock-rep').textContent  = data.hex_previews.repaired  || '—';
    }

    // Text Previews
    if (data.text_previews) {
      document.getElementById(arch + '-textblock-orig').textContent = data.text_previews.original  || '—';
      document.getElementById(arch + '-textblock-corr').textContent = data.text_previews.corrupted || '—';
      document.getElementById(arch + '-textblock-rep').textContent  = data.text_previews.repaired  || '—';
    }

    // Cell voltage tables
    if (arch === 'tlc' && data.tlc_tables) {
      buildTlcTable('tlc-tbl-orig', data.tlc_tables.original);
      buildTlcTable('tlc-tbl-rep',  data.tlc_tables.repaired);
    }
    if (arch === 'qlc' && data.qlc_tables) {
      buildQlcTable('qlc-tbl-orig', data.qlc_tables.original);
      buildQlcTable('qlc-tbl-rep',  data.qlc_tables.repaired);
    }

    animateGrid(arch, data.affected_blocks, score);
  }

  // ---- RUN SIMULATION ----
  function runSimulation(arch) {
    var fileInput     = document.getElementById(arch + '-file-input');
    var healthInput   = document.getElementById(arch + '-health-input');
    var backupInput   = document.getElementById(arch + '-backup-input');
    var replicasInput = document.getElementById(arch + '-replicas-input');
    var corruptionEl  = document.getElementById(arch + '-corruption');
    var runBtn        = document.getElementById(arch + '-run-btn');

    var file       = (fileInput     && fileInput.files.length > 0)     ? fileInput.files[0]     : null;
    var healthFile = (healthInput   && healthInput.files.length > 0)   ? healthInput.files[0]   : null;
    var backupFile = (backupInput   && backupInput.files.length > 0)   ? backupInput.files[0]   : null;
    var corruption = corruptionEl ? corruptionEl.value : '';

    runBtn.disabled  = true;
    runBtn.innerHTML = '<span class="spin">⟳</span> Running...';

    var fetchOptions = { method: 'POST' };

    if (file) {
      var formData = new FormData();
      formData.append('file', file);
      formData.append('architecture', arch.toUpperCase());
      formData.append('corruption_type', corruption);
      if (healthFile) {
        formData.append('health_metrics_file', healthFile);
      }
      if (backupFile) {
        formData.append('backup_file', backupFile);
      }
      if (replicasInput && replicasInput.files.length > 0) {
        for (var i = 0; i < replicasInput.files.length; i++) {
          formData.append('replica_files', replicasInput.files[i]);
        }
      }
      fetchOptions.body = formData;
    } else {
      fetchOptions.headers = { 'Content-Type': 'application/json' };
      fetchOptions.body = JSON.stringify({ architecture: arch.toUpperCase(), corruption_type: corruption });
    }

    fetch('/simulate', fetchOptions)
      .then(function (response) {
        if (!response.ok) { return response.json().then(function (e) { throw new Error(e.error || 'Server error'); }); }
        return response.json();
      })
      .then(function (data) {
        if (data.error) { showToast('Pipeline error: ' + data.error); return; }
        updatePredictor(arch, data);
      })
      .catch(function (err) { showToast('Simulation error: ' + err.message); })
      .finally(function () {
        runBtn.disabled  = false;
        runBtn.innerHTML = '▶ Run Pipeline';
      });
  }

  document.addEventListener('DOMContentLoaded', function () {
    document.getElementById('tlc-run-btn').addEventListener('click', function () { runSimulation('tlc'); });
    document.getElementById('qlc-run-btn').addEventListener('click', function () { runSimulation('qlc'); });
  });

})();
