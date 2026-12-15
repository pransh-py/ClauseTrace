"use strict";

(() => {
  function sections(rows) {
    const active = rows.filter(row => !row.history);
    const ready = active.filter(row => row.after.ready);
    const missing = active.filter(row => !row.after.ready);
    const history = rows.filter(row => row.history);
    return {active, ready, missing, history};
  }

  function reason(row) {
    const a = row.after;
    if (row.history) {
      if (a.route === "Prior written consent") return "Verify the assumed consent against the original file, recipient and date.";
      if (a.missing.includes("late")) return "The share predates closing. Check for prior written consent.";
      return "Check the evidence that applied on the day of the share.";
    }
    if (a.ready) {
      if (a.route === "Prior written consent") return "Check the assumed consent for this file and recipient.";
      if (!row.revisited) return "";
      return row.before.ready && row.changed ? "Verify the changed evidence." : "";
    }
    if (a.missing.includes("late")) return "The filing came later. Check for separate prior written consent.";
    const steps = {
      closing:"confirm the closing date",
      role:"verify the recipient’s role", purpose:"confirm why the recipient needs this file"
    };
    const actions = a.missing.map(key => steps[key]).filter(Boolean);
    if (!actions.length) return "Open the source trail for review.";
    const line = actions.join(" and ");
    return line[0].toUpperCase() + line.slice(1) + ".";
  }

  function group(title, rows) {
    if (!rows.length) return "";
    const items = rows.map(row => {
      const next = reason(row);
      const earlier = row.before.label === row.after.label ? "" : esc(row.before.label) + " → ";
      return '<button type="button" class="brief-entry" data-brief-row="' + esc(row.id) + '">' +
        '<span class="brief-id">' + esc(row.id) + '</span><span class="brief-body"><b>' + esc(row.recipient) +
        '</b><span>' + esc(row.file) + ' / ' + dateLabel(row.date_on) + '</span><span class="brief-status">' +
        earlier + esc(row.after.label) + '</span>' + (next ? '<span>' + esc(next) + '</span>' : '') + '</span>' +
        icon("arrow-right") + '</button>';
    }).join("");
    return '<section class="brief-group"><h3>' + esc(title) + '</h3>' + items + '</section>';
  }

  function showBrief() {
    if (!data || locked || busy) return;
    const {active,ready,missing,history} = sections(data.rows);
    const scope = same(data.trial,data.evidence) ? "Saved revision " + data.version :
      "Preview against revision " + data.version;
    const advance = data.newly_ready.length;
    const back = data.lost.length;
    const moved = (advance ? " " + advance + " newly ready." : "") +
                  (back ? " " + back + " returned to review." : "");
    openDialog("Review brief",
      '<div class="brief"><p class="note">' + scope + '</p><p class="brief-tally"><strong>' +
      ready.length + ' of ' + active.length + ' open requests</strong> are ready for counsel.' + moved + '</p>' +
      '<button type="button" id="prepare-note" class="btn alt">' + icon("file-text") + 'Prepare counsel note</button>' +
      group("Missing proof",missing) +
      group(history.length===1 ? "Prior disclosure" : history.length + " prior disclosures",history) +
      group("Ready for counsel",ready) + '</div>');
  }

  function restoreHistory() {
    if (!data?.archived_paths) return;
    const byId = new Map(data.rows.map(row => [row.id, row]));
    for (const entry of data.history) {
      entry.rows = entry.rows.map(ref => ({
        ...byId.get(ref.id), changed:true,
        before:data.archived_paths[ref.before], after:data.archived_paths[ref.after]
      }));
    }
    delete data.archived_paths;
  }

  function sync() {
    restoreHistory();
    if (modal.open && modal.querySelector(".brief")) modal.close();
    const tray = main.querySelector(".choicescope");
    if (!tray || !data || locked || tray.querySelector("#read-brief")) return;
    const {active,history} = sections(data.rows);
    const trigger = document.createElement("button");
    trigger.type = "button";
    trigger.className = "plain";
    trigger.id = "read-brief";
    trigger.setAttribute("aria-haspopup","dialog");
    trigger.textContent = "Review brief";
    trigger.addEventListener("click",showBrief);
    tray.append(trigger);
    const count = main.querySelector(".queue .counter");
    if (count) count.textContent = active.length + " open / " + history.length + " past";
    const summary = main.querySelector(".summary .flex span");
    if (summary) summary.setAttribute("aria-live","polite");

  }

  modal.addEventListener("click", event => {
    const chosen = event.target.closest("[data-brief-row]");
    if (!chosen || busy || locked || !data) return;
    const id = chosen.dataset.briefRow;
    if (!data.rows.some(row => row.id === id)) return;
    modal.close();
    reviewQueue.reset();
    selected = id;
    mode = "list";
    render();
    showTrail();
    void update("activity").catch(problem);
  });
  new MutationObserver(sync).observe(main,{childList:true});
  sync();
})();
