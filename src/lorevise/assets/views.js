"use strict";

function observationFor(record, target) {
  return Object.hasOwn(record.observations, target) ? record.observations[target] : null;
}

function differsByTarget(record) {
  const states = data.targets.map((target) => {
    const value = observationFor(record, target);
    return value ? `${value.implementation}:${value.verification}` : "undeclared";
  });
  return new Set(states).size > 1 || Object.values(record.behaviors || {}).some((rule) => rule.different);
}

function scopeMatches(scope, record) {
  if (scope === "risk") return record.decision.risk !== "normal";
  if (scope === "issues") return record.findings.length > 0;
  if (scope === "diff") return differsByTarget(record);
  if (scope === "missing") return record.findings.some((issue) => issue.code === "no-tests");
  return true;
}

function scopedItems(filtered) {
  const bar = get("scopes");
  bar.replaceChildren();
  bar.hidden = !sets[view].length || !(view === 0 || (view === 4 && data.targets.length));
  if (bar.hidden) return filtered;
  bar.setAttribute("aria-label", tr("Review focus", "复核范围"));
  const choices = [["all", tr("All", "全部")]];
  if (view === 0) {
    choices.push(
      ["risk", tr("High + critical", "高及关键风险")],
      ["issues", tr("Findings", "待复核")],
    );
  } else {
    if (data.targets.length > 1)
      choices.push(["diff", tr("Different states", "状态有差异")]);
    choices.push(["missing", tr("No-test alerts", "缺测试告警")]);
  }
  let result = filtered;
  for (const [key, name] of choices) {
    const matches = key === "all" ? filtered : filtered.filter((item) => scopeMatches(key, item));
    if (state().scope === key) result = matches;
    const choice = button(name, () => {
      state().scope = key;
      renderList();
      bar.querySelector('[aria-pressed="true"]').focus({ preventScroll: true });
    });
    choice.append(element("span", "", matches.length));
    choice.dataset.scope = key;
    choice.setAttribute("aria-pressed", String(state().scope === key));
    bar.append(choice);
  }
  return result;
}

function focusTarget(target) {
  const card = get("target-" + target);
  if (!card) return;
  card.tabIndex = -1;
  card.focus({ preventScroll: true });
  card.scrollIntoView({ block: "nearest" });
}

function constraintPreview(record) {
  const block = element("section", "constraint-proof");
  block.append(element("h3", "", tr("Evidence by target", "各目标验证依据")));
  const list = group("proof-list");
  for (const [target, observation] of Object.entries(record.observations)) {
    const link = button(
      "",
      () => {
        switchTab("evidence", true);
        focusTarget(target);
      },
      "proof-link",
    );
    link.append(icon("device"), element("strong", "", target), badges(observation), icon("right"));
    list.append(link);
  }
  block.append(list);
  return block;
}

function matrixCell(record, target) {
  const detail = observationFor(record, target);
  const entry = button("", () => showProof(record, target, entry), "target-button");
  entry.dataset.target = target;
  entry.setAttribute("aria-pressed", "false");
  entry.setAttribute("aria-controls", "proof");
  entry.append(badges(detail));
  const link = detail && record.decision.targets[target];
  if (link) {
    for (const [name, paths] of [
      [tr("Source", "实现"), link.sources],
      [tr("Tests", "测试"), link.tests],
    ]) {
      if (paths.length)
        entry.append(element("span", "row-context matrix-path", `${name} · ${paths.join(", ")}`));
    }
  } else {
    entry.append(element("span", "row-context matrix-meta", tr("Not declared", "未声明该目标")));
  }
  const summary = detail
    ? `${label(detail.implementation)}, ${label(detail.verification)}`
    : tr("Unknown · not declared", "未知 · 未声明");
  nameControl(entry, `${record.decision.id} · ${target}: ${summary}`);
  return entry;
}

function moveBetweenCells(event) {
  if (event.altKey || event.ctrlKey || event.metaKey || event.isComposing) return;
  const cell = event.target.closest("td");
  if (!cell || !["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"].includes(event.key)) return;
  event.preventDefault();
  const row = cell.parentElement.sectionRowIndex;
  const column = cell.cellIndex - 1;
  const horizontal = Number(event.key === "ArrowRight") - Number(event.key === "ArrowLeft");
  const vertical = Number(event.key === "ArrowDown") - Number(event.key === "ArrowUp");
  const record = items[row + vertical];
  const target = data.targets[column + horizontal];
  if (!record || !target) return;
  const nextRow = listButtons.get(record.decision.id).closest("tr");
  const entry = nextRow.cells[column + horizontal + 1].querySelector("button");
  entry.focus({ preventScroll: true });
  showProof(record, target, entry);
}

function restoreProof() {
  const previous = state().proof;
  if (previous === null) return;
  const candidate = items.find((record) => record.decision.id === previous?.id);
  const record =
    candidate ||
    items.find((item) => item.effective === "accepted" && differsByTarget(item)) ||
    items.find((item) => Object.keys(item.observations).length) ||
    items[0];
  const row = listButtons.get(record.decision.id).closest("tr");
  const cells = Array.from(row.querySelectorAll(".target-button"));
  const cell =
    (candidate && cells.find((entry) => entry.dataset.target === previous.target)) ||
    cells.find((entry) => record.findings.some((issue) => issue.target === entry.dataset.target)) ||
    cells.find((entry) => observationFor(record, entry.dataset.target)?.verification === "linked") ||
    cells.find((entry) => observationFor(record, entry.dataset.target)) ||
    cells[0];
  showProof(record, cell.dataset.target, cell);
}

function showProof(record, target, cell) {
  const proof = get("proof");
  const note = record.decision;
  const observation = observationFor(record, target);
  const link = observation ? note.targets[target] : null;
  state().proof = { id: note.id, target };
  get("results").querySelector('[aria-pressed="true"]')?.setAttribute("aria-pressed", "false");
  cell.setAttribute("aria-pressed", "true");
  const close = button(
    "",
    () => {
      state().proof = null;
      proof.hidden = true;
      proof.replaceChildren();
      placePreview();
      cell.setAttribute("aria-pressed", "false");
      cell.focus();
    },
    "icon-button",
  );
  iconControl(close, "close", tr("Close evidence preview", "关闭证据预览"));
  const inspect = button(
    tr("Open decision", "查看决策"),
    () => {
      selectRecord(record, "evidence");
      if (link) focusTarget(target);
    },
    "inspect",
  );
  inspect.append(icon("right", 14));
  const title = `${note.id} · ${target}`;
  proof.setAttribute("aria-label", title);
  proof.hidden = false;
  proof.replaceChildren(
    group("proof-head", element("strong", "", title), badges(observation), inspect, close),
  );
  if (!link || link.state === "not-applicable") {
    proof.append(
      element(
        "p",
        "muted",
        link
          ? tr("Marked not applicable in this note.", "原记录声明此目标不适用。")
          : tr(
              "Not declared in this note. Implementation and results are unknown.",
              "此决策未声明该目标。实现与测试结果均未知。",
            ),
      ),
    );
  } else {
    const columns = group("proof-grid");
    const report = link.evidence;
    for (const [labelText, names, fallback] of [
      [tr("Source", "实现位置"), link.sources, tr("No path declared", "未声明路径")],
      [tr("Tests", "关联测试"), link.tests, tr("No tests linked", "未关联测试")],
      [
        tr("Report", "结果报告"),
        report ? [report.report] : observation.run?.path ? [observation.run.path] : [],
        tr("None · outcome unknown", "未提供，结果未知"),
      ],
    ]) {
      const column = group("", element("div", "eyebrow", labelText));
      for (const name of names) column.append(sourceRow(name));
      if (!names.length) column.append(element("p", "muted", fallback));
      columns.append(column);
    }
    proof.append(columns);
    appendRun(proof, observation, link, record, target);
    if (report) proof.append(element("p", "muted", `${report.observed} · ${report.environment}`));
    if (observation.missing.length)
      proof.append(
        element("p", "missing-paths", label("missing") + ": " + observation.missing.join(", ")),
      );
  }
  if (record.effective === "accepted") {
    const review = button(tr("Review this target", "针对该目标提出复核"), () => openDraft("reassess", record, target), "inline-link");
    review.id = "reviewTarget";
    proof.append(review);
  }
  const context = group("proof-context", element("h3", "", note.title));
  if (note.sections.decision) context.append(element("p", "", note.sections.decision));
  for (const key of ["assumptions", "revisit when"]) {
    if (note.sections[key])
      context.append(element("h3", "", label(key)), element("p", "", note.sections[key]));
  }
  context.append(element("h3", "", tr("Source note", "原始记录")), sourceRow(note.source));
  proof.append(context);
  placePreview();
  resizeColumns(proof.querySelector(".proof-grid"), "paths");
  proof.scrollTop = 0;
  if (cell === document.activeElement) cell.scrollIntoView({ block: "nearest", inline: "nearest" });
}

function diagnosticSummary() {
  const findings = items.flatMap((record) => record.findings);
  const errors = findings.filter((issue) => issue.severity === "error").length;
  const warnings = findings.length - errors;
  const art = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  art.setAttribute("viewBox", "0 0 180 110");
  art.setAttribute("aria-hidden", "true");
  for (let ring = 0; ring < 22; ring++) {
    const path = document.createElementNS(art.namespaceURI, "path");
    path.setAttribute("d", "M 4 82 C -8 28 47 51 88 15 S 180 6 167 56 S 127 78 85 98 S 11 123 4 82 Z");
    path.setAttribute("transform", `translate(${ring * 4.6} ${ring * 1.7}) scale(${1 - ring * 0.04})`);
    art.append(path);
  }
  return group(
    "diagnostic-summary",
    art,
    group(
      "diagnostic-count",
      element("strong", "", findings.length),
      tr(findings.length === 1 ? "finding" : "findings", "项待复核"),
    ),
    element("p", "", `${label("error")} ${errors}  ·  ${label("warning")} ${warnings}`),
  );
}

function nextCheck(code) {
  switch (code) {
    case "no-tests":
    case "unmapped-behavior":
    case "unknown":
    case "reported-skipped":
      return tr(
        "Find a test covering this decision and check its result. A path is not a passing result.",
        "查找覆盖此约束的测试并核对运行结果。仅关联文件不代表测试通过。",
      );
    case "missing-link":
      return tr(
        "Check the target root and the listed paths for missing or empty files.",
        "检查目标根目录和列出的路径，确认文件是否缺失或为空。",
      );
    case "stale":
    case "unbound":
      return tr(
        "Compare the declared inputs with the report. Re-run and review before binding a new result.",
        "比对声明的输入与报告。重新运行并核对结果后再绑定，不能直接更新指纹。",
      );
    case "reported-failed":
    case "reported-blocked":
      return tr(
        "Inspect the report and reproduce the failure or blocker in its recorded environment.",
        "查看报告，在记录的环境中复现失败或受阻原因。",
      );
    case "no-targets":
      return tr(
        "Check which targets apply before linking their implementation paths.",
        "核实决策适用的目标，再关联实际实现路径。",
      );
    case "unknown-status":
    case "ambiguous-status":
    case "missing-status":
      return tr(
        "Confirm one explicit status with the owner. Do not infer approval from prose.",
        "与负责人核对唯一明确的状态声明，不从正文推断已采纳。",
      );
    case "ambiguous-decision":
    case "missing-decision":
      return tr(
        "Check the original note and identify a single agreed decision section.",
        "核对原始记录，确认唯一明确的决策正文。",
      );
    default:
      return tr(
        "Inspect the original reference, its status and replacement history.",
        "核对原始引用、决策状态与取代关系。",
      );
  }
}

function bindChoices(group, kind, render) {
  const memory = state().choices;
  const key = `${kind}:${active.decision.id}`;
  const controls = Array.from(group.children);
  function choose(index) {
    controls.forEach((control, position) =>
      control.setAttribute("aria-pressed", String(position === index)),
    );
    memory.set(key, index);
    render(index);
  }
  controls.forEach((control, index) => {
    control.onclick = () => choose(index);
  });
  choose(memory.get(key) ?? 0);
}

function diagnosticQueue(record) {
  const queue = group("issues review-queue");
  const detail = group("review-step");
  detail.setAttribute("aria-live", "polite");
  function choose(index) {
    const issue = record.findings[index];
    detail.replaceChildren(
      element("strong", "", [issue.target, issue.code].filter(Boolean).join(" · ")),
      element("p", "muted", issue.detail),
      element("p", "", nextCheck(issue.code)),
    );
    if (issue.target) {
      const inspect = button(
        tr("Inspect target", "查看目标依据"),
        () => focusTarget(issue.target),
        "inspect",
      );
      inspect.append(icon("arrow", 15));
      detail.append(inspect);
    } else if (byId.has(issue.detail)) {
      detail.append(button(tr("Open reference", "查看关联决策"), () => visit(issue.detail), "inspect"));
    }
    if (record.effective === "accepted") {
      const trigger = [issue.target, issue.code].filter(Boolean).join(" · ");
      const review = button(tr("Review this finding", "针对该项提出复核"), () => openDraft("reassess", record, trigger), "inline-link");
      review.id = "reviewFinding";
      detail.append(review);
    }
  }
  for (const issue of record.findings) {
    const row = button("", null, "finding " + issue.severity);
    row.append(
      icon("alert"),
      element("strong", "", issue.target || record.decision.id),
      element("span", "", label(issue.code)),
      element("span", "severity", label(issue.severity)),
    );
    queue.append(row);
  }
  bindChoices(queue, "finding", choose);
  return group(
    "diagnostic-queue",
    element("h3", "", findingsText(record.findings.length)),
    queue,
    detail,
  );
}

function directEdges(record) {
  const note = record.decision;
  const edges = [];
  function add(id, incoming, replacement) {
    let caption = incoming ? tr("Depends on this", "依赖本条") : tr("Depends on", "依赖");
    const source = incoming ? byId.get(id) : record;
    const target = incoming ? record : byId.get(id);
    if (replacement) {
      if (target?.successors.includes(source.decision.id))
        caption = incoming ? tr("Replaced by", "后继决策") : tr("Replaces", "已取代");
      else if (source.effective === "proposed")
        caption = incoming ? tr("Proposed successor", "替代提案") : tr("Proposes replacing", "提议取代");
      else caption = tr("Replacement reference", "替代引用");
    }
    edges.push({ id, incoming, replacement, caption });
  }
  for (const id of note.depends_on) add(id, false, false);
  for (const id of note.supersedes) add(id, false, true);
  for (const id of reverse.get(note.id) || []) {
    const related = byId.get(id).decision;
    if (related.depends_on.includes(note.id)) add(id, true, false);
    if (related.supersedes.includes(note.id)) add(id, true, true);
  }
  return edges;
}

function mapNode(id, current = false) {
  const record = byId.get(id);
  if (!record) return element("p", "map-node missing-id", `${id} · ${label("broken-reference")}`);
  const node = button(
    "",
    current ? () => switchTab("overview", true) : () => visit(id, "relations"),
    "map-node",
  );
  node.append(
    element("span", "code", id),
    element("strong", "", record.decision.title),
    pill(record.effective),
  );
  if (current) {
    node.classList.add("center");
    node.append(group("map-action", tr("Overview", "决策概览"), icon("right", 13)));
  }
  return node;
}

function relationshipMap(record) {
  const id = record.decision.id;
  const edges = directEdges(record);
  const upstream = group("branches upstream");
  const downstream = group("branches downstream");
  for (const edge of edges) {
    const marker = group("edge", icon("back", 15), element("span", "", edge.caption));
    const branch = group("branch", marker, mapNode(edge.id));
    if (edge.replacement) branch.classList.add("replacement");
    (edge.incoming ? downstream : upstream).append(branch);
  }
  const graph = group("graph");
  if (upstream.childElementCount) graph.append(upstream);
  graph.append(mapNode(id, true));
  if (downstream.childElementCount) graph.append(downstream);
  const legend = group(
    "map-legend",
    element("span", "", tr("Dependency", "依赖")),
    element("span", "replacement", tr("Replacement link", "取代或提案")),
  );
  const result = group("map-view", legend, graph);
  const neighbors = new Set(edges.map((edge) => edge.id));
  const indirect = impacts(id).filter((key) => !neighbors.has(key));
  if (indirect.length) {
    const details = element("details", "indirect");
    details.append(
      element(
        "summary",
        "",
        tr(`Indirect references · ${indirect.length}`, `间接引用 · ${indirect.length}`),
      ),
    );
    const references = group("indirect-list", ...indirect.map((key) => mapNode(key)));
    details.append(references);
    details.ontoggle = () => {
      if (details.open) resizeColumns(references, "indirect");
    };
    result.append(details);
  }
  return result;
}

function revisionComparison(record) {
  const links = directEdges(record).filter((edge) => edge.replacement);
  const fragment = document.createDocumentFragment();
  if (!links.length) return fragment;
  const section = element("section", "versions");
  section.append(element("h3", "", tr("Compare revisions", "版本对照")));
  const choices = group("version-choices");
  const comparison = group("version-pair");
  comparison.setAttribute("aria-live", "polite");
  function excerpt(item) {
    const note = item.decision;
    const header = group("version-heading", element("strong", "code", note.id), pill(item.effective));
    const block = group("version", header);
    if (note.date) block.append(element("time", "", dateText(note.date)));
    block.append(element("p", "prose", note.sections.decision || note.title));
    if (item !== record) {
      const open = button(tr("Read note", "阅读原记录"), () => visit(note.id), "inspect");
      open.append(icon("arrow", 14));
      block.append(open);
    }
    return block;
  }
  function compare(index) {
    const edge = links[index];
    const other = byId.get(edge.id);
    const related = other
      ? excerpt(other)
      : element("p", "missing-id", `${edge.id} · ${label("broken-reference")}`);
    const selected = excerpt(record);
    comparison.replaceChildren(...(edge.incoming ? [selected, related] : [related, selected]));
    if (comparison.isConnected) resizeColumns(comparison, "versions");
  }
  for (const edge of links) {
    const text = `${edge.caption} · ${edge.id}`;
    choices.append(links.length > 1 ? button(text, null) : element("span", "muted", text));
  }
  if (links.length > 1) bindChoices(choices, "revision", compare);
  else compare(0);
  section.append(choices, comparison);
  fragment.append(section);
  return fragment;
}

function journalReading(record) {
  const note = record.decision;
  const sections = note.sections;
  const journal = element("section", "journal");
  const choices = group("journal-choices");
  const passage = element("p", "prose");
  passage.setAttribute("aria-live", "polite");
  const keys = ["alternatives", "decision"].filter((key) => sections[key]);
  if (keys.length === 2) {
    choices.append(...keys.map((key) => button(label(key), null)));
    bindChoices(choices, "journal", (index) => {
      passage.textContent = sections[keys[index]];
    });
    journal.append(choices, passage);
  } else if (keys.length) {
    passage.textContent = sections[keys[0]];
    journal.append(element("strong", "", label(keys[0])), passage);
  }
  if (sections["revisit when"])
    journal.append(
      group(
        "revisit",
        element("strong", "", label("revisit when")),
        element("p", "prose", sections["revisit when"]),
      ),
    );
  return journal.hasChildNodes() ? journal : document.createDocumentFragment();
}
