"use strict";

function auditGroups(entries, field = "decision") {
  const groups = new Map();
  for (const entry of entries) {
    const key = entry[field];
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(entry);
  }
  return groups;
}

function tasksFor(record) {
  return tasksByDecision.get(record.decision.id) || [];
}

function rulesFor(record) {
  return rulesByDecision.get(record.decision.id) || [];
}

function appendChecks(panel, record, target) {
  const checks = (checksByDecision.get(record.decision.id) || []).filter(
    (check) => !target || check.target === target,
  );
  if (!checks.length) return;
  const section = element("section", "verification-log");
  section.append(element("h3", "", tr("Verification history", "验证历史") + ` · ${checks.length}`));
  for (const check of checks) {
    const item = element("details");
    const title = element("summary");
    const context = [check.target, check.behavior || label(check.kind)].join(" · ");
    title.append(element("strong", "", context), pill(check.outcome));
    const status = check.change && ["open", "reopened"].includes(check.state) ? check.change : check.state;
    if (status !== "observed") title.append(pill(status));
    title.append(element("code", "check-name", check.name));
    item.append(title, element("code", "check-id", check.id));
    for (const sample of [...check.history, { revision: data.audit.revision, outcome: check.outcome }]) {
      item.append(group("sample", element("code", "", sample.revision), pill(sample.outcome)));
    }
    const review = check.resolution;
    if (review) {
      const provenance = [review.revision, label(review.state), review.reviewer, review.reference];
      if (review.expires) provenance.push(tr("Expires ", "到期 ") + review.expires);
      item.append(element("p", "muted", provenance.join(" · ")), element("p", "", review.reason));
    }
    section.append(item);
  }
  panel.append(section);
}

function ownerName(owner) {
  return owner === "unassigned" ? label(owner) : owner;
}

function taskCount(count) {
  return tr(`${count} ${count === 1 ? "task" : "tasks"}`, `${count} 项任务`);
}

function scopedTasks(record, scope) {
  const tasks = tasksFor(record);
  return scope === "all" ? tasks : tasks.filter((task) => task.severity === scope);
}

function constraintIssues(record) {
  return tasksFor(record).filter((task) => task.severity !== "info").length;
}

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
  if (scope === "issues") return constraintIssues(record) > 0;
  if (scope === "rules") return rulesFor(record).length > 0;
  if (["error", "warning", "info"].includes(scope)) return scopedTasks(record, scope).length > 0;
  if (scope === "diff") return differsByTarget(record);
  if (scope === "missing") return record.findings.some((issue) => issue.code === "no-tests");
  return true;
}

function scopedItems(filtered) {
  const bar = get("scopes");
  bar.replaceChildren();
  bar.classList.toggle("diagnostic-summary", view === 6);
  bar.hidden = !sets[view].length || !(view === 0 || view === 6 || (view === 4 && data.targets.length));
  if (bar.hidden) return filtered;
  bar.setAttribute(
    "aria-label",
    view === 6 ? tr("Audit tasks by severity", "按严重程度筛选审计任务") : tr("Review focus", "复核范围"),
  );
  const choices = [["all", view === 6 ? tr("Tasks", "任务") : tr("All", "全部")]];
  if (view === 6) {
    for (const severity of ["error", "warning", "info"]) choices.push([severity, label(severity)]);
  } else if (view === 0) {
    choices.push(
      ["risk", tr("High + critical", "高及关键风险")],
      ["issues", tr("Findings", "待复核")],
    );
    if (data.audit.rules.length) choices.push(["rules", tr("Rules", "有规则")]);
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
    const count = view === 6
      ? matches.reduce((total, record) => total + scopedTasks(record, key).length, 0)
      : matches.length;
    if (view === 6 && key === "all") choice.classList.add("diagnostic-count");
    choice.append(" ", element("span", "", count));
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

function matchedFiles(rule) {
  return tr(`${rule.matched} ${rule.matched === 1 ? "file" : "files"}`, `${rule.matched} 个文件`);
}

function taskChoice(scope) {
  return `finding:${scope}`;
}

function ruleResults(record) {
  const rules = rulesFor(record);
  const section = element("section", "rule-results");
  section.append(element("h3", "", tr("Rule results", "规则执行结果")));
  if (!rules.length) {
    section.append(element("p", "muted", tr("No rule for this decision.", "本次检查没有关联此决策的规则。")));
    return section;
  }
  const health = views[6];
  const visible = filterPredicate(health)(record);
  const failures = auditGroups(tasksFor(record), "rule");
  const positions = new Map(scopedTasks(record, health.scope).map((task, index) => [task, index]));
  const list = group("proof-list");
  for (const rule of rules) {
    const tasks = failures.get(rule.id) || [];
    const first = tasks[0];
    const clean = rule.status === "clean";
    const row = button("", () => {
      if (clean) {
        switchTab("evidence", true);
        focusTarget(rule.target);
        return;
      }
      health.selected = record.decision.id;
      health.choices.set(`${taskChoice(health.scope)}:${health.selected}`, positions.get(first));
      showView(6);
      scrollToSelection();
      get("detail").querySelector('.finding[aria-pressed="true"]').focus();
    }, "proof-link rule-result");
    row.dataset.rule = rule.id;
    const title = group("rule-name", element("strong", "", rule.id), element("span", "", rule.target));
    if (tasks.length > 1) title.append(element("span", "", taskCount(tasks.length)));
    if (first) title.append(element("code", "", first.detail));
    row.append(title, element("span", "file-count", matchedFiles(rule)), pill(rule.status));
    if (!clean && (!visible || !positions.has(first))) {
      row.disabled = true;
      row.append(element("span", "muted", tr("Filtered out in health", "任务已被健康度筛选隐藏")));
    } else {
      row.title = clean ? tr("Inspect target", "查看目标依据") : tr("Open audit task", "查看审计任务");
      row.append(icon("right"));
    }
    list.append(row);
  }
  section.append(list);
  return section;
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
  appendChecks(proof, record, target);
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

function nextCheck(task) {
  switch (task.code) {
    case "scope-reduced":
      return tr(task.action, "恢复原验证范围或评审变更原因。移除验证项不能代替复验。");
    case "contract-changed":
      return tr(task.action, "请单独评审新契约，不能用新契约的结果关闭旧问题。");
    case "exception-expired":
      return tr(task.action, "重新评审例外原因，并收集新的验证证据。");
    case "open-proposal":
      return tr(task.action, "先核对设计依据与备选方案，再由团队决定采纳或否决。");
    case "open-reassessment":
      return tr(task.action, "核对原决策，在复核请求中记录结论。复核本身不会撤销原决策。");
    case "source-changed":
      return tr(task.action, "对照决策核查源码变更。文件改动不表示已经违反约束。");
    case "rule-violation":
      return tr(task.action, "结合代码上下文核对文本匹配，修复实现或提议调整规则。");
    case "unmatched-rule":
      return tr(task.action, "没有文件被检查。核对目标目录、Git 跟踪范围和匹配模式。");
    case "inactive-rule":
      return tr(task.action, "核实决策状态，移除旧规则或明确改绑。不会自动转移给后继决策。");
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
  const tasks = scopedTasks(record, state().scope);
  const queue = group("issues review-queue");
  const detail = group("review-step");
  detail.setAttribute("aria-live", "polite");
  function choose(index) {
    const issue = tasks[index];
    const rule = rulesById.get(issue.rule);
    const trigger = [issue.target, issue.rule, issue.code].filter(Boolean).join(" · ");
    const meta = group("task-meta", icon("person", 15), element("span", "", ownerName(issue.owner)));
    if (rule) {
      meta.append(pill(rule.status));
      if (rule.status !== "inactive") meta.append(element("span", "", matchedFiles(rule)));
    }
    detail.replaceChildren(
      meta,
      element("strong", "", trigger),
      element("p", "muted", issue.code === "inactive-rule" ? label(issue.detail) : issue.detail),
      element("p", "", nextCheck(issue)),
    );
    if (issue.code === "open-proposal") {
      detail.append(button(tr("Read proposal", "查看提案"), () => switchTab("overview", true), "inspect"));
    } else if (issue.target && observationFor(record, issue.target)) {
      const inspect = button(
        tr("Inspect target", "查看目标依据"),
        () => focusTarget(issue.target),
        "inspect",
      );
      inspect.append(icon("arrow", 15));
      detail.append(inspect);
    } else if (!rule && byId.has(issue.detail)) {
      detail.append(button(tr("Open reference", "查看关联决策"), () => visit(issue.detail), "inspect"));
    }
    if (record.effective === "accepted") {
      const review = button(
        tr("Request review", "针对该项提出复核"),
        () => openDraft("reassess", record, trigger),
        "inline-link",
      );
      review.id = "reviewFinding";
      detail.append(review);
    }
  }
  for (const issue of tasks) {
    const row = button("", null, "finding " + issue.severity);
    const context = [issue.target, issue.rule].filter(Boolean).join(" · ");
    row.append(
      icon(issue.severity === "info" ? "info" : "alert"),
      element("strong", "", context || record.decision.id),
      element("span", "", label(issue.code)),
      element("span", "severity", label(issue.severity)),
    );
    if (["source-changed", "rule-violation"].includes(issue.code))
      row.append(element("code", "task-path", issue.detail));
    queue.append(row);
  }
  bindChoices(queue, taskChoice(state().scope), choose);
  return group(
    "diagnostic-queue",
    element("h3", "", tr(`Audit tasks · ${tasks.length}`, `审计任务 · ${tasks.length}`)),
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
