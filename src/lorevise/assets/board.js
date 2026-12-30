"use strict";

const get = (id) => document.getElementById(id);
const data = JSON.parse(get("dataset").textContent);
const records = data.records;
const byId = new Map(records.map((record) => [record.decision.id, record]));
const tasksByDecision = auditGroups(data.audit.tasks);
const checksByDecision = auditGroups(data.audit.checks);
const missingRecords = data.audit.tasks.filter((task) => !byId.has(task.decision));
const rulesByDecision = auditGroups(data.audit.rules);
const rulesById = new Map(data.audit.rules.map((rule) => [rule.id, rule]));
const reverse = new Map();
const reviewRequests = new Map();
for (const { decision } of records) {
  if (decision.reassesses) {
    if (!reviewRequests.has(decision.reassesses)) reviewRequests.set(decision.reassesses, []);
    reviewRequests.get(decision.reassesses).push(decision.id);
  }
  for (const source of new Set([...decision.depends_on, ...decision.supersedes])) {
    if (!reverse.has(source)) reverse.set(source, []);
    reverse.get(source).push(decision.id);
  }
}
let chinese = document.documentElement.lang === "zh-CN";
const tr = (english, translated) => (chinese ? translated : english);
const pages = [
  [
    "Architecture constraints",
    "架构约束",
    "Accepted decisions only. Text checks are not test results.",
    "仅展示已采纳的决策。文本规则检查不等于测试通过。",
    "M3 8h18M3 20h18M5 11v6m7-6v6m7-6v6M3 8l9-5 9 5",
  ],
  [
    "Decision catalog",
    "决策目录",
    "Read, cite or propose a decision. Only a human can accept a proposal.",
    "查阅、引用或提出决策。提案由人评审和采纳。",
    "M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z",
  ],
  [
    "Timeline",
    "演进时间线",
    "Compare explicit replacements. Note dates are not deployment dates.",
    "按明确的取代关系对照前后决策。记录时间不代表部署时间。",
    "M12 7v5l4 2M21 12a9 9 0 1 1-9-9 9 9 0 0 1 9 9Z",
  ],
  [
    "Alternatives",
    "避坑依据",
    "Find the conditions behind discarded options. Reconsider them when assumptions change.",
    "追溯备选方案被放弃的原因。原前提变化时，应重新评估。",
    "M5 4v5a3 3 0 0 0 3 3h8a3 3 0 0 1 3 3v5M5 20v-5a3 3 0 0 1 3-3M16 4h5m-5 5 5-5",
  ],
  [
    "Target parity",
    "跨端一致性",
    "Compare declared links, not behavioral equivalence. A missing target is unknown, not a failure.",
    "对照各端声明与证据。相同状态不能证明行为一致，未声明的目标显示为未知。",
    "M2 4h13v13H2zM6 20h5M18 8h4v12h-4z",
  ],
  [
    "Impact",
    "影响分析",
    "Explore declared links, not a code dependency graph. Follow a node to review its neighbors.",
    "仅展示决策声明的关系，不推断代码依赖。选择节点可继续追踪。",
    "M9 3h6v5H9zM2 16h6v5H2zM16 16h6v5h-6zM12 8v4m-7 4v-4h14v4",
  ],
  [
    "Decision health",
    "决策健康度",
    "Audit tasks grouped by decision. Filter by owner or select a severity.",
    "按决策汇总审计任务，可筛选负责人和严重程度。",
    "M2 12h5l3-8 4 16 3-8h5",
  ],
];
const labels = new Map(
  Object.entries({
    accepted: "已采纳",
    proposed: "提议中",
    rejected: "已否决",
    archived: "已归档",
    superseded: "已被取代",
    high: "高风险",
    critical: "关键风险",
    normal: "一般",
    unknown: "未知",
    planned: "待实现",
    located: "已定位",
    "not-applicable": "不适用",
    review: "待复核",
    missing: "缺文件",
    linked: "仅关联测试",
    unverified: "未验证",
    unbound: "未绑定",
    stale: "证据已变化",
    "reported-passed": "报告称通过",
    "reported-failed": "报告称失败",
    "reported-blocked": "报告称受阻",
    "reported-skipped": "报告称跳过",
    unmapped: "未映射",
    "unmapped-behavior": "行为缺少用例映射",
    skipped: "跳过",
    passed: "通过",
    failed: "失败",
    blocked: "受阻",
    "no-targets": "无目标关联",
    "no-tests": "未关联测试",
    "broken-reference": "无效引用",
    "missing-link": "文件缺失",
    "missing-decision": "缺少决策正文",
    "ambiguous-decision": "存在多段决策正文",
    "missing-status": "缺少状态声明",
    "unknown-status": "尚未识别的状态",
    "ambiguous-status": "存在多处状态声明",
    "no-successor": "未注明后继",
    "inactive-dependency": "依赖非现行决策",
    "multiple-successors": "存在多条替代记录",
    "unreliable-dependency": "关联依据待复核",
    error: "错误",
    warning: "提醒",
    info: "跟进",
    unassigned: "未分配",
    clean: "未见违规",
    violated: "规则违规",
    unmatched: "零匹配",
    inactive: "未执行",
    "rule-violation": "违反规则",
    "unmatched-rule": "规则未匹配文件",
    "inactive-rule": "决策未生效，规则已跳过",
    "open-proposal": "待评审提案",
    "open-reassessment": "待处理复核请求",
    "source-changed": "关联源码已变更",
    "scope-reduced": "验证范围变更",
    "contract-changed": "验证契约已变更",
    "exception-expired": "例外已到期",
    "not-checked": "本次未检查",
    open: "待处理",
    fixed: "已修复，待复验",
    acknowledged: "已确认",
    exception: "临时例外",
    expired: "例外已到期",
    revalidated: "复验通过",
    reopened: "再次出现",
    "first-failure": "首次观测到失败",
    "new-failure": "新增失败",
    persistent: "持续失败",
    completed: "验证完成",
    incomplete: "验证不完整",
    "cold-start": "首次采样",
    unavailable: "历史不可用",
    "not-compared": "未比较历史",
    withdrawn: "验证项缺失",
    changed: "需复核契约",
    case: "用例",
    rule: "规则",
    manual: "人工报告",
    context: "背景",
    decision: "决策",
    alternatives: "备选方案",
    consequences: "后果",
    assumptions: "成立前提",
    "revisit when": "重评条件",
  }),
);
function label(key, localized = chinese) {
  if (localized && labels.has(key)) return labels.get(key);
  if (key === "linked") return "Tests linked";
  if (key === "no-tests") return "No tests linked";
  return key.replaceAll("-", " ").replace(/^./, (letter) => letter.toUpperCase());
}
function element(tag, className = "", text = "") {
  const node = document.createElement(tag);
  if (className) node.className = className;
  node.textContent = text;
  return node;
}

const paths = {
  moon: "M20 15A9 9 0 0 1 9 4a9 9 0 1 0 11 11Z",
  sun: "M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0",
  search: "M17 10.5a6.5 6.5 0 1 1-13 0 6.5 6.5 0 1 1 13 0ZM15.5 15.5l5 5",
  globe: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M3 12h18M12 3c-5 5-5 13 0 18 5-5 5-13 0-18Z",
  keyboard: "M2 5h20v14H2zM6 9h.1M10 9h.1M14 9h.1M18 9h.1M6 12h.1M10 12h.1M14 12h.1M18 12h.1M8 15h8",
  filter:
    "M3 7h4m4 0h10M3 17h10m4 0h4M11 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0M17 17a2 2 0 1 1-4 0 2 2 0 1 1 4 0",
  sort: "M7 20V4L3 8m4-4 4 4m6-4v16l-4-4m4 4 4-4",
  up: "m6 15 6-6 6 6",
  down: "m6 9 6 6 6-6",
  right: "m9 6 6 6-6 6",
  arrow: "M4 12h16m-6-6 6 6-6 6",
  back: "M20 12H4m6-6-6 6 6 6",
  close: "m6 6 12 12M6 18 18 6",
  expand: "M14 4h6v6m0-6-6 6M4 14v6h6m-6 0 6-6",
  shrink: "M20 10h-6V4m0 6 6-6M4 14h6v6m0-6-6 6",
  copy: "M8 8h12v13H8zM4 16H3V3h12v1",
  accepted: "M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0M8 12l3 3 5-6",
  rejected: "M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0M9 9l6 6M9 15l6-6",
  proposed: "M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0M12 7v5l3 2",
  archived: "M3 4h18v4H3zM5 8v12h14V8M10 12h4",
  superseded: "M4 7h16l-4-4m4 14H4l4 4",
  alert:
    "M10.4 4.5a1.85 1.85 0 0 1 3.2 0l8 14a1.7 1.7 0 0 1-1.6 2.5H4a1.7 1.7 0 0 1-1.6-2.5zM12 9v4m0 3v.2",
  person: "M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21c0-9 16-9 16 0",
  date: "M4 5h16v16H4zM8 3v4m8-4v4M4 10h16",
  file: "M6 3h8l5 5v13H6zM14 3v6h5M9 13h7m-7 4h5",
  info: "M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0M12 11v5m0-9v.3",
  folder: "M3 5h7l2 3h9v12H3z",
  device: "M3 4h18v13H3zM8 21h8m-4-4v4",
  list: "M9 5h11M9 12h11M9 19h11M4 5h.1M4 12h.1M4 19h.1",
};
function icon(name, size = 16) {
  const shape = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  const path = document.createElementNS(shape.namespaceURI, "path");
  for (const [key, value] of Object.entries({
    width: size,
    height: size,
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    "stroke-width": 1.8,
    "stroke-linecap": "round",
    "stroke-linejoin": "round",
    "aria-hidden": true,
  }))
    shape.setAttribute(key, value);
  path.setAttribute("d", paths[name] || name);
  shape.append(path);
  return shape;
}
function group(style, ...children) {
  const row = element("div", style);
  row.append(...children);
  return row;
}
function button(text, handler, style = "") {
  const node = element("button", style, text);
  node.type = "button";
  node.onclick = handler;
  return node;
}
function nameControl(node, text) {
  node.setAttribute("aria-label", text);
  node.title = text;
}
function iconControl(node, symbol, text) {
  node.replaceChildren(icon(symbol, 17));
  nameControl(node, text);
}
function pill(key) {
  const node = element("span", "pill " + key, label(key));
  if (["accepted", "proposed", "superseded", "rejected", "archived"].includes(key))
    node.prepend(icon(key, 14));
  if (["normal", "high", "critical"].includes(key)) node.prepend(element("span", "signal"));
  return node;
}
const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
const darkMode = matchMedia("(prefers-color-scheme: dark)");
let themeOverride;
function showTheme() {
  const dark = themeOverride ?? darkMode.matches;
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  iconControl(
    get("theme"),
    dark ? "sun" : "moon",
    dark ? tr("Use light theme", "切换浅色主题") : tr("Use dark theme", "切换深色主题"),
  );
}
const jumpKeys = /Mac/.test(navigator.platform) ? "⌘ K" : "Ctrl K";
const allAreas = [...new Set(records.map(({ decision }) => decision.area))].sort();
const areaColors = new Map(allAreas.map((area, index) => [area, "area-dot color-" + (index % 6)]));
const searchable = new Map(
  records.map(({ decision, findings }) => [
    decision.id,
    [
      decision.id,
      decision.title,
      decision.area,
      decision.owner,
      decision.source,
      decision.reassesses,
      ...decision.supersedes,
      ...decision.depends_on,
      ...decision.tags,
      ...Object.values(decision.sections),
      ...(decision.invariants || []).flatMap((rule) => [rule.id, rule.description]),
      ...Object.keys(decision.targets),
      ...Object.values(decision.targets).flatMap((link) => [
        ...link.sources,
        ...link.tests,
        ...(link.cases || []),
        link.evidence?.report,
      ]),
      ...findings.map((issue) => issue.code),
    ]
      .join(" ")
      .toLowerCase(),
  ]),
);
const auditSearch = new Map();
for (const record of records) {
  const fields = [];
  for (const task of tasksFor(record)) {
    fields.push(task.owner, task.rule, task.target, task.detail);
    if (task.owner === "unassigned") fields.push(labels.get(task.owner));
    for (const key of [task.code, task.severity]) fields.push(key, label(key, false), labels.get(key));
  }
  for (const rule of rulesFor(record)) fields.push(rule.id, rule.target, rule.status, labels.get(rule.status));
  for (const check of checksByDecision.get(record.decision.id) || [])
    fields.push(check.id, check.name, check.state, labels.get(check.state), check.change, labels.get(check.change));
  if (fields.length) auditSearch.set(record.decision.id, fields.join(" ").toLowerCase());
}
function matches(record, terms, withAudit = false) {
  const id = record.decision.id;
  let text = searchable.get(id);
  if (withAudit && terms.length && auditSearch.has(id)) text += " " + auditSearch.get(id);
  return terms.every((term) => text.includes(term));
}
function words(text) {
  return text.trim().toLowerCase().split(/\s+/).filter(Boolean);
}
function impacts(id) {
  const found = new Set([id]);
  for (const key of found) for (const child of reverse.get(key) || []) found.add(child);
  found.delete(id);
  return Array.from(found);
}
const sets = pages.map((_, index) =>
  records.filter((record) => {
    if (index === 0) return record.effective === "accepted";
    if (index === 3) return record.decision.sections.alternatives || record.effective === "rejected";
    if (index === 6) return tasksFor(record).length;
    return true;
  }),
);
const defaults = ["risk", "id", "date", "id", "id", "reach", "severity"];
const freshFilters = () => ({ area: "", status: "", risk: "", owner: "", flagged: false });
const views = pages.map((_, index) => ({
  filters: freshFilters(),
  query: "",
  sort: defaults[index],
  selected: "",
  scope: "all",
  proof: undefined,
  choices: new Map(),
  top: 0,
}));
let view = 0;
let items = [];
let active;
let tab = "overview";
const trail = [];
const state = () => views[view];
const listButtons = new Map();
const entryTabs = ["overview", "overview", "evolution", "rationale", "evidence", "relations", "evidence"];
const initialTab = () => entryTabs[view];
const pageName = (index) => pages[index][chinese ? 1 : 0];
const findingsText = (count) =>
  tr(`${count} ${count === 1 ? "finding" : "findings"}`, `${count} 项待复核`);
function dateText(date) {
  if (!date) return "";
  return new Date(date + "T00:00:00Z").toLocaleDateString(chinese ? "zh-CN" : "en-US", {
    year: "numeric",
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  });
}
function setOptions(id, options, selected) {
  const field = get(id);
  field.replaceChildren(...options.map(([value, title]) => new Option(title, value)));
  field.value = selected;
}
function openFilters() {
  const filters = state().filters;
  const statuses = [...new Set(sets[view].map((record) => record.effective))].sort();
  get("statusField").hidden = view === 0;
  get("ownerField").hidden = view !== 6;
  if (view === 6) {
    const owners = [...new Set(data.audit.tasks.map((task) => task.owner))].sort();
    setOptions(
      "owner",
      [["", tr("All owners", "所有负责人")], ...owners.map((owner) => [owner, ownerName(owner)])],
      filters.owner,
    );
  }
  get("flagged").parentElement.hidden = view === 6;
  get("flagged").checked = filters.flagged;
  setOptions(
    "area",
    [["", tr("All areas", "所有领域")], ...allAreas.map((area) => [area, area])],
    filters.area,
  );
  setOptions(
    "status",
    [["", tr("All states", "所有状态")], ...statuses.map((status) => [status, label(status)])],
    filters.status,
  );
  setOptions(
    "risk",
    [
      ["", tr("All levels", "所有风险等级")],
      ...["critical", "high", "normal"].map((risk) => [risk, label(risk)]),
    ],
    filters.risk,
  );
  get("refine").showModal();
}
function renderFilters() {
  const chips = [];
  for (const [key, value] of Object.entries(state().filters)) {
    if (!value) continue;
    let text = value;
    if (key === "flagged") text = tr("With findings", "有待复核项");
    else if (key === "owner") text = ownerName(value);
    else if (key !== "area") text = label(value);
    const chip = button(
      text,
      () => {
        state().filters[key] = freshFilters()[key];
        renderList();
        get("filters").focus();
      },
      "filter-chip",
    );
    chip.append(icon("close", 13));
    nameControl(chip, tr("Remove filter: ", "移除筛选：") + text);
    chips.push(chip);
  }
  get("filters").replaceChildren(icon("filter"), tr("Filter", "筛选"));
  get("filters").classList.toggle("filtered", chips.length > 0);
  if (chips.length) get("filters").append(element("span", "counter", chips.length));
  get("applied").hidden = !chips.length;
  get("applied").replaceChildren(
    ...chips,
    button(
      tr("Clear filters", "清空筛选"),
      () => {
        state().filters = freshFilters();
        renderList();
        get("filters").focus();
      },
      "subtle",
    ),
  );
  for (const entry of get("areaLinks").children)
    entry.setAttribute("aria-pressed", entry.dataset.area === state().filters.area);
}
function filterPredicate(destination) {
  const { query, filters } = destination;
  const terms = words(query);
  const constraints = destination === views[0];
  return (record) => {
    const note = record.decision;
    return (
      (!filters.area || note.area === filters.area) &&
      (!filters.status || record.effective === filters.status) &&
      (!filters.risk || note.risk === filters.risk) &&
      (!filters.owner || tasksFor(record).some((task) => task.owner === filters.owner)) &&
      (!filters.flagged || (constraints ? constraintIssues(record) : record.findings.length)) &&
      matches(record, terms, constraints || destination === views[6])
    );
  };
}
function filterItems() {
  const { sort } = state();
  const priorities = ["critical", "high", "normal"];
  const result = sets[view].filter(filterPredicate(state()));
  const reach = new Map();
  if (sort === "reach")
    for (const { decision } of result) reach.set(decision.id, impacts(decision.id).length);
  return result.sort(({ decision: left }, { decision: right }) => {
    if (sort === "severity") {
      const rank = { error: 0, warning: 1, info: 2 };
      const first = rank[tasksByDecision.get(left.id)[0].severity];
      const second = rank[tasksByDecision.get(right.id)[0].severity];
      return first - second || priorities.indexOf(left.risk) - priorities.indexOf(right.risk);
    }
    if (sort === "reach") return reach.get(right.id) - reach.get(left.id);
    if (sort === "risk") return priorities.indexOf(left.risk) - priorities.indexOf(right.risk);
    if (sort === "date") return right.date.localeCompare(left.date);
    if (sort === "title") return left.title.localeCompare(right.title);
    return left.id.localeCompare(right.id, undefined, { numeric: true });
  });
}
function listTab() {
  return trail.length || view === 6 || state().scope === "rules" ? initialTab() : tab;
}
function listButton(record) {
  const note = record.decision;
  const control = button("", () => selectRecord(record, listTab()), "result");
  const header = group("record-line", element("span", "code", note.id));
  const auxiliary = element("span", "record-meta");
  if (view === 0) header.append(pill(note.risk));
  else header.append(pill(record.effective));
  if (view === 2)
    header.prepend(element("time", "", dateText(note.date) || tr("Undated", "未注明日期")));
  control.append(header, element("span", "record-title", note.title));
  if (view === 0 && note.sections.decision)
    control.append(element("span", "row-context excerpt", note.sections.decision));
  if (view === 3)
    control.append(element("span", "excerpt", note.sections.alternatives || note.sections.decision));
  if (view !== 6) auxiliary.append(element("span", areaColors.get(note.area)), element("span", "", note.area));
  if (view === 6) {
    const tasks = scopedTasks(record, state().scope);
    const first = tasks[0];
    const symbol = first.severity === "info" ? "info" : "alert";
    control.append(group("task-kind " + first.severity, icon(symbol, 14), label(first.code)));
    auxiliary.append(
      element("span", "task-owner", ownerName(first.owner)),
      element("span", "side-info", taskCount(tasks.length)),
    );
  } else if (view === 0 && rulesFor(record).length) {
    const count = rulesFor(record).length;
    const issues = constraintIssues(record);
    const caption = tr(`${count} ${count === 1 ? "rule" : "rules"}`, `${count} 条规则`);
    const status = element("span", "side-info", caption);
    if (issues) status.append(element("span", "issue-count", findingsText(issues)));
    auxiliary.append(status);
  } else if (note.reassesses && (view === 1 || view === 2)) {
    auxiliary.append(element("span", "side-info", tr("Review · ", "复核 · ") + note.reassesses));
  } else if (view === 5) {
    const count = impacts(note.id).length;
    auxiliary.append(element("span", "side-info", tr(`${count} reachable`, `${count} 条关联`)));
  } else if (view === 2 && record.successors.length) {
    auxiliary.append(element("span", "side-info", "→ " + record.successors.join(", ")));
  } else if (view === 2 && note.supersedes.length) {
    auxiliary.append(element("span", "side-info", "← " + note.supersedes.join(", ")));
  } else if (record.findings.length) {
    const alert = element("span", "side-info issue-count", findingsText(record.findings.length));
    alert.prepend(icon("alert", 14));
    auxiliary.append(alert);
  } else if (view === 1 && note.owner) auxiliary.append(element("span", "side-info", note.owner));
  else if (view !== 2 && note.date) auxiliary.append(element("span", "side-info", dateText(note.date)));
  control.append(auxiliary);
  listButtons.set(note.id, control);
  const row = element("article", view === 2 ? "timeline" : "");
  row.append(control);
  return row;
}
function appendRun(container, observation, link, record, target) {
  const run = observation.run;
  if (run?.revision)
    container.append(element("p", "muted", [run.revision, run.environment, run.observed].join(" · ")));
  for (const name of link.cases || []) {
    const outcome = Object.hasOwn(observation.cases, name) ? observation.cases[name] : "unknown";
    container.append(element("p", "muted", `${name} · ${label(outcome)}`));
  }
  for (const [key, rule] of Object.entries(record.behaviors || {})) {
    const title = `${key} · ${rule.description}`;
    container.append(group("behavior-row", pill(rule.targets[target]), element("strong", "", title)));
    if (Object.keys(record.behaviors).length > 1 && Object.hasOwn(rule.tests, target))
      container.append(element("p", "muted", rule.tests[target].join(" · ")));
  }
}
function badges(observation) {
  const row = group("badges", pill(observation?.implementation || "unknown"));
  if (observation && observation.verification !== "not-applicable")
    row.append(pill(observation.verification));
  return row;
}
function targetTable() {
  const table = element("table");
  const header = table.createTHead().insertRow();
  for (const name of [tr("Decision", "决策"), ...data.targets]) {
    const heading = element("th", "", name);
    heading.scope = "col";
    heading.setAttribute("aria-label", name);
    header.append(heading);
  }
  const body = table.createTBody();
  for (const record of items) {
    const row = body.insertRow();
    const note = record.decision;
    const entry = button(note.title, () => selectRecord(record), "matrix-title");
    entry.prepend(
      group("record-line", element("span", "code", note.id), pill(record.effective), pill(note.risk)),
    );
    const metadata = [note.area, note.owner, note.date].filter(Boolean).join(" · ");
    entry.append(element("span", "row-context matrix-meta", metadata));
    listButtons.set(note.id, entry);
    const heading = element("th");
    heading.scope = "row";
    heading.append(entry);
    row.append(heading);
    for (const target of data.targets) row.insertCell().append(matrixCell(record, target));
  }
  return table;
}
function emptyList() {
  const filtered =
    state().query || state().scope !== "all" || Object.values(state().filters).some(Boolean);
  const healthy = view === 6 && records.length && !sets[view].length && !missingRecords.length;
  const noTargets = view === 4 && !data.targets.length;
  const title = !records.length
    ? tr("No decisions in this snapshot", "这份快照中没有决策")
    : noTargets
      ? tr("No targets declared", "工作区未声明目标")
      : healthy
        ? tr("No audit tasks", "没有待处理的审计任务")
        : tr("No matching decisions", "没有匹配的决策");
  const hint = healthy
    ? tr("This does not establish runtime behavior.", "没有待复核项不代表运行行为已经验证。")
    : filtered && !noTargets
      ? tr("Try a different keyword or remove filters.", "试试其他关键词，或清除筛选条件。")
      : tr("Check the source records and regenerate this snapshot.", "请核对原始记录并重新生成看板。");
  const panel = group(
    "empty",
    icon(healthy ? "accepted" : "search", 27),
    element("h2", "", title),
    element("p", "", hint),
  );
  if (!filtered && view !== 1)
    panel.append(button(tr("Browse decision catalog", "进入决策目录"), () => showView(1), "control"));
  if (filtered && !noTargets)
    panel.append(
      button(
        tr("Clear search and filters", "清空搜索与筛选"),
        () => {
          state().filters = freshFilters();
          state().scope = "all";
          state().query = "";
          get("query").value = "";
          renderList();
          get("query").focus();
        },
        "control",
      ),
    );
  return panel;
}
function fitRowContext() {
  const results = get("results");
  results.classList.remove("show-context");
  if (!items.length || (view !== 0 && view !== 4)) return;
  if (!results.clientHeight || results.scrollHeight > results.clientHeight) return;
  results.classList.add("show-context");
  if (results.scrollHeight > results.clientHeight) results.classList.remove("show-context");
}
if (window.ResizeObserver)
  new ResizeObserver(() => {
    if (view === 4) resizeColumns(get("results").querySelector("table"), "matrix");
    fitRowContext();
  }).observe(get("results"), { box: "border-box" });

const inspectorWidth = 1120 + Math.max(0, data.targets.length - 3) * 280;
const sidePreview = matchMedia(`(min-width: ${inspectorWidth}px)`);
function placePreview() {
  get("workbench").classList.toggle("with-inspector", view === 4 && sidePreview.matches);
  resizeColumns(get("proof").parentElement, "preview");
}
sidePreview.addEventListener("change", placePreview);

function renderList(restore = false) {
  const results = get("results");
  items = scopedItems(filterItems());
  listButtons.clear();
  trail.length = 0;
  renderFilters();
  const empty = !items.length || (view === 4 && !data.targets.length);
  const bench = get("workbench");
  const split = !empty && view !== 4;
  bench.classList.toggle("wide", !split);
  bench.classList.remove("expanded");
  resizeColumns(bench, "list");
  const total = sets[view].length;
  get("count").textContent = items.length === total ? String(total) : `${items.length} / ${total}`;
  get("count").setAttribute(
    "aria-label",
    tr(`${items.length} of ${total} decisions`, `${total} 条决策中显示 ${items.length} 条`),
  );
  results.replaceChildren();
  get("proof").hidden = true;
  get("proof").replaceChildren();
  placePreview();
  const removed = view === 6 && missingRecords.length;
  if (removed) {
    const missing = group("removed-records", element("strong", "", tr("Outside current records", "当前目录之外的任务")));
    for (const task of missingRecords)
      missing.append(element("div", "", `${task.decision} · ${task.owner} · ${label(task.code)} · ${task.detail}`));
    results.append(missing);
  }
  if (empty) {
    if (!removed) results.append(emptyList());
  }
  else if (view === 4) {
    results.append(targetTable());
    restoreProof();
    resizeColumns(results.querySelector("table"), "matrix");
  } else {
    for (const record of items) results.append(listButton(record));
  }
  active = items.find((record) => record.decision.id === state().selected) || items[0];
  get("reader").hidden = !split;
  if (split) selectRecord(active);
  fitRowContext();
  results.scrollTop = restore ? state().top : 0;
  if (!restore && split) scrollToSelection();
}

let feedbackTimer;
function previewText(title, hint, value) {
  const dialog = get("preview");
  const options = get("previewOptions");
  options.hidden = true;
  options.replaceChildren();
  get("previewTitle").textContent = title;
  get("previewHint").textContent = hint;
  get("previewText").value = value;
  get("previewCopy").textContent = tr("Copy text", "复制文本");
  get("previewCopy").onclick = () => copyValue(value);
  dialog.showModal();
  get("previewText").focus();
  get("previewText").scrollTop = 0;
}
get("preview").onclose = () => {
  get("previewText").value = "";
  get("previewOptions").replaceChildren();
  get("previewCopy").onclick = null;
  get("downloadDraft").hidden = true;
  get("downloadDraft").onclick = null;
};
function recordActions(record) {
  const note = record.decision;
  const embedded = Object.hasOwn(data.sourceTexts, note.id);
  const source = button(embedded ? tr("View source", "查看原文") : tr("Source path", "原文路径"), () => {
    const hint = embedded
      ? tr("Markdown snapshot · ", "Markdown 原文快照 · ") + note.source
      : tr(
          "Open this path in your checkout. Only use --include-source if all notes can be shared.",
          "请在本地项目中打开此路径。仅在可分享全部原文时，用 --include-source 重新生成看板。",
        );
    previewText(note.id, hint, embedded ? data.sourceTexts[note.id] : note.source);
  });
  source.id = "viewSource";
  source.prepend(icon("file", 14));
  const actions = get("recordActions");
  nameControl(actions, tr("Decision actions", "决策操作"));
  const cite = button(tr("Copy citation", "复制引用"), () => copyValue(citation(record)));
  cite.id = "copyCitation";
  cite.prepend(icon("copy", 14));
  const agent = button(tr("Copy for Agent", "复制给 Agent"), () => referencePreview(record));
  agent.id = "copyAgent";
  agent.setAttribute("aria-haspopup", "dialog");
  actions.replaceChildren(cite, agent, source);
  if (record.effective === "accepted") {
    actions.append(proposalButton("reassess", record), proposalButton("replace", record));
  }
}
async function copyValue(value) {
  const toast = get("toast");
  try {
    await navigator.clipboard.writeText(value);
    toast.textContent = tr("Copied", "已复制");
  } catch {
    if (!get("preview").open)
      previewText(tr("Manual copy", "手动复制"), tr("Use Ctrl+C or ⌘C.", "按 Ctrl+C 或 ⌘C 复制。"), value);
    get("previewText").select();
    toast.textContent = tr(
      "Copy unavailable. Select the text to copy it.",
      "无法自动复制，请选择文本后手动复制。",
    );
  }
  const parent = document.querySelector("#preview[open]") || document.querySelector("dialog[open]") || document.body;
  parent.append(toast);
  clearTimeout(feedbackTimer);
  feedbackTimer = setTimeout(() => {
    toast.textContent = "";
  }, 2000);
}
function sourceRow(path) {
  const copy = button("", () => copyValue(path), "icon-button");
  iconControl(copy, "copy", tr("Copy path", "复制路径"));
  return group("source-row", icon("file"), element("code", "", path), copy);
}
function reviewGroups(record) {
  const note = record.decision;
  return [
    [tr("Decision under review", "复核对象"), note.reassesses ? [note.reassesses] : []],
    [tr("Review requests", "复核记录"), reviewRequests.get(note.id) || []],
  ].filter(([, ids]) => ids.length);
}
function relationGroups(record) {
  const note = record.decision;
  const incoming = (reverse.get(note.id) || []).filter((id) => !record.successors.includes(id));
  const direct = new Set(reverse.get(note.id));
  const downstream = impacts(note.id).filter((id) => !direct.has(id));
  return [
    [tr("Depends on", "依赖"), note.depends_on],
    [tr("Replaces or proposes to replace", "取代或提议取代"), note.supersedes],
    [tr("Replaced by", "后继决策"), record.successors],
    [tr("Incoming references", "直接引用此决策"), incoming],
    [tr("Indirect impact", "间接影响"), downstream],
    ...reviewGroups(record),
  ].filter(([, ids]) => ids.length);
}
function visit(id, destinationTab = "overview") {
  trail.push({ record: active, tab, offset: get("reading").scrollTop });
  active = byId.get(id);
  tab = destinationTab;
  renderReader();
  get("back").focus({ preventScroll: true });
}
function goBack() {
  const previous = trail.pop();
  active = previous.record;
  tab = previous.tab;
  renderReader();
  get("reading").scrollTop = previous.offset;
  get("tabs").querySelector('[aria-selected="true"]').focus({ preventScroll: true });
}
function relations() {
  const panel = get("detail");
  const groups = relationGroups(active);
  if (view === 5 && groups.length) {
    panel.append(relationshipMap(active));
    appendRelations(panel, reviewGroups(active));
    return;
  }
  if (!groups.length)
    panel.append(
      element(
        "p",
        "muted",
        tr("This decision has no recorded relationships.", "此决策暂未记录关联关系。"),
      ),
    );
  appendRelations(panel, groups);
}
function appendRelations(panel, groups) {
  for (const [title, ids] of groups) {
    panel.append(element("h3", "", title));
    const links = element("div", "links");
    for (const id of ids) {
      const destination = byId.get(id);
      if (!destination) {
        links.append(element("p", "missing-id", `${id} · ${label("broken-reference")}`));
        continue;
      }
      const link = button("", () => visit(id), "chip");
      link.append(
        element("span", "code", id),
        element("span", "", destination.decision.title),
        pill(destination.effective),
        icon("right"),
      );
      links.append(link);
    }
    panel.append(links);
  }
}
function evidence() {
  const panel = get("detail");
  if (view === 6 && scopedTasks(active, state().scope).length) panel.append(diagnosticQueue(active));
  else if (active.findings.length) {
    panel.append(element("h3", "", findingsText(active.findings.length)));
    const issues = element("div", "issues");
    for (const issue of active.findings) {
      const meta = [issue.target, issue.detail].filter(Boolean).join(" · ");
      issues.append(
        group(
          "finding " + issue.severity,
          icon("alert"),
          group("", element("strong", "", label(issue.code)), element("p", "", meta)),
        ),
      );
    }
    panel.append(issues);
  }
  panel.append(element("h3", "", tr("Evidence by target", "各目标验证依据")));
  const targets = Object.entries(active.decision.targets);
  if (!targets.length) {
    panel.append(
      element("p", "muted", tr("No targets declared for this decision.", "本决策没有声明目标。")),
    );
    return;
  }
  const grid = group("target-grid");
  for (const [target, link] of targets) {
    const observation = active.observations[target];
    const card = group(
      "target-card",
      group("target-header", icon("device"), element("strong", "", target), badges(observation)),
      element("p", "muted", tr("Target root: ", "目标根目录：") + data.targetRoots[target]),
    );
    card.id = "target-" + target;
    for (const [title, names] of [
      [tr("Source", "源码"), link.sources],
      [tr("Tests", "测试"), link.tests],
    ]) {
      if (names.length) card.append(element("div", "eyebrow", title));
      for (const path of names) card.append(sourceRow(path));
    }
    if (link.evidence) {
      const report = link.evidence;
      card.append(
        element("div", "eyebrow", tr("Report", "报告")),
        sourceRow(report.report),
        element("p", "muted", [report.observed, report.environment].join(" · ")),
      );
    }
    appendRun(card, observation, link, active, target);
    grid.append(card);
  }
  panel.append(grid);
}
function appendSections(container, note, keys) {
  for (const key of keys) {
    const text = note.sections[key];
    if (text) container.append(element("h3", "", label(key)), element("p", "prose", text));
  }
}
function rationale() {
  const note = active.decision;
  const panel = get("detail");
  if (note.sections.alternatives || active.effective === "rejected") panel.append(journalReading(active));
  else appendSections(panel, note, ["revisit when"]);
  appendSections(panel, note, ["context", "assumptions", "consequences"]);
  if (note.sections.verification)
    panel.append(
      element("h3", "", tr("Verification notes · not test results", "验证说明 · 不代表测试结果")),
      element("p", "prose", note.sections.verification),
    );
  if (!panel.childElementCount)
    panel.append(element("p", "muted", tr("No rationale recorded. Consult the author before inferring a reason.", "未记录决策依据。请向作者核实，不推断原因。")));
}
function evolution() {
  const note = active.decision;
  const panel = get("detail");
  const state = group(
    "life-state",
    element("span", "", tr("Declared", "原始声明")), pill(note.status),
    icon("arrow", 14), element("span", "", tr("Effective", "当前状态")), pill(active.effective),
  );
  panel.append(state, revisionComparison(active));
  appendRelations(panel, reviewGroups(active));
  if (!panel.querySelector(".versions")) {
    appendSections(panel, note, ["decision", "revisit when"]);
    panel.append(element("p", "muted", tr("No replacement links recorded.", "未记录替代关系。")));
  }
  panel.append(element("p", "muted", tr("Only explicit links are shown. A proposal does not retire an existing decision.", "仅展示明确记录的关系。提案不会使现行决策失效。")));
}
function overview() {
  const note = active.decision;
  const panel = get("detail");
  if (active.findings.length) {
    const issues = new Set(active.findings.map((issue) => label(issue.code)));
    const summary = button("", () => switchTab("evidence", true), "alert-row");
    summary.append(
      icon("alert", 18),
      element("strong", "", findingsText(active.findings.length)),
      element("span", "", [...issues].join(" · ")),
      element("b", "", tr("Inspect", "查看依据")),
      icon("arrow"),
    );
    panel.append(summary);
  }
  if (active.effective !== note.status)
    panel.append(element("p", "muted", tr("Originally declared: ", "原始声明：") + label(note.status)));
  if (active.effective !== "accepted") {
    const message = active.effective !== "proposed"
      ? tr("Historical reference only, not a current constraint.", "仅供追溯，不是现行约束。")
      : note.reassesses
        ? tr("Review the question and record the outcome. This request cannot become a constraint.", "核实问题后记录结论并归档或否决。复核请求本身不能成为约束。")
        : tr("For human review. This proposal is not an active constraint.", "等待人工评审，提案尚未成为现行约束。");
    panel.append(element("p", "muted", message));
  }
  if (note.reassesses) {
    appendRelations(panel, reviewGroups(active));
    appendSections(panel, note, ["context"]);
  }
  const requests = reviewRequests.get(note.id) || [];
  const pending = (reverse.get(note.id) || []).filter((id) => {
    const other = byId.get(id);
    return other.effective === "proposed" && other.decision.supersedes.includes(note.id);
  });
  if (requests.length || pending.length || note.supersedes.length) {
    const caption = [
      requests.length && tr(`${requests.length} review request(s)`, `${requests.length} 条复核记录`),
      pending.length && tr(`${pending.length} proposed successor(s)`, `${pending.length} 条替代提案`),
      tr("Inspect evolution", "查看演进记录"),
    ].filter(Boolean).join(" · ");
    const open = button(caption, () => switchTab("evolution", true), "inline-link");
    open.append(icon("arrow", 14));
    panel.append(open);
  }
  for (const id of active.successors) {
    const next = button(tr("Replaced by ", "已被取代：") + id, () => visit(id), "inline-link");
    next.append(icon("arrow"));
    panel.append(next);
  }
  const layout = group("note-layout");
  const body = group("note-text");
  appendSections(body, note, ["decision"]);
  if (view === 0 && active.effective === "accepted" && data.audit.rules.length)
    body.append(ruleResults(active));
  appendSections(body, note, ["revisit when"]);
  if (!note.sections.decision)
    body.prepend(element("p", "muted", tr("Decision text not recorded.", "未记录决策正文。")));
  if (note.invariants?.length) {
    body.append(element("h3", "", tr("Behavioral contracts", "行为契约")));
    for (const rule of note.invariants)
      body.append(element("p", "prose", `${rule.id} · ${rule.description}`));
  }
  layout.append(body);
  if (Object.keys(note.targets).length) layout.append(constraintPreview(active));
  const reference = group("note-reference");
  if (note.tags.length)
    reference.append(group("tags", ...note.tags.map((tag) => element("span", "", tag))));
  reference.append(element("h3", "", tr("Source note", "原始记录")), sourceRow(note.source));
  if (note.metadata_source)
    reference.append(element("h3", "", tr("ADR metadata", "决策元数据")), sourceRow(note.metadata_source));
  layout.append(reference);
  panel.append(layout);
}
function switchTab(key, focus = false) {
  tab = key;
  for (const control of get("tabs").children) {
    const selected = control.id === "tab-" + tab;
    control.tabIndex = selected ? 0 : -1;
    control.setAttribute("aria-selected", String(selected));
    if (selected && focus) control.focus({ preventScroll: true });
  }
  get("detail").setAttribute("aria-labelledby", "tab-" + tab);
  get("detail").replaceChildren();
  if (tab === "evidence") evidence();
  else if (tab === "relations") relations();
  else if (tab === "rationale") rationale();
  else if (tab === "evolution") evolution();
  else overview();
  const detail = get("detail");
  if (tab === "evidence" || tab === "evolution" || (view === 5 && tab === "relations"))
    appendChecks(detail, active);
  resizeColumns(detail.querySelector(".note-layout"), "notes");
  resizeColumns(detail.querySelector(".version-pair"), "versions");
  resizeColumns(detail.querySelector(".target-grid"), "evidence");
  resizeColumns(detail.querySelector(".graph"), "graph");
  get("reading").scrollTop = 0;
}
function renderReader() {
  const note = active.decision;
  const index = items.indexOf(active);
  get("detailId").textContent = note.id;
  get("detailId").title = note.id;
  renderLenses(active);
  get("detailTitle").textContent = note.title;
  get("position").textContent = index < 0 ? tr("Related", "关联决策") : `${index + 1} / ${items.length}`;
  get("previous").hidden = get("next").hidden = index < 0;
  get("back").hidden = trail.length === 0;
  get("previous").disabled = index <= 0;
  get("next").disabled = index < 0 || index >= items.length - 1;
  const metadata = get("metadata");
  metadata.replaceChildren(pill(active.effective), pill(note.risk));
  if (note.level) metadata.append(element("span", "code", note.level));
  recordActions(active);
  for (const [symbol, value] of [
    ["folder", note.area],
    ["person", note.owner],
    ["date", dateText(note.date)],
  ]) {
    if (value) metadata.append(group("property", icon(symbol, 15), element("span", "", value)));
  }
  const controls = get("tabs");
  controls.replaceChildren();
  const issueCount = view === 6 ? scopedTasks(active, state().scope).length : active.findings.length;
  const relationsCount = new Set(relationGroups(active).flatMap(([, ids]) => ids)).size;
  for (const [key, title, count] of [
    ["overview", tr("Overview", "决策概览"), 0],
    ["rationale", tr("Rationale", "决策依据"), 0],
    ["evidence", tr("Implementation & tests", "实现与验证"), issueCount],
    ["relations", tr("Relations", "关联决策"), relationsCount],
    ["evolution", tr("Evolution", "演进记录"), 0],
  ]) {
    const control = button(title, () => switchTab(key));
    control.id = "tab-" + key;
    control.setAttribute("role", "tab");
    control.setAttribute("aria-controls", "detail");
    if (count) control.append(element("span", "counter", count));
    controls.append(control);
  }
  switchTab(tab);
  for (const [id, control] of listButtons) {
    if (id === state().selected) control.setAttribute("aria-current", "true");
    else control.removeAttribute("aria-current");
  }
}
function scrollToSelection() {
  listButtons.get(state().selected)?.scrollIntoView({ block: "nearest", inline: "nearest" });
}
function renderLenses(record) {
  const lens = get("lens");
  const title = tr("View this decision in…", "在其他视图查看此决策");
  nameControl(lens, title);
  get("lensLabel").replaceChildren(icon("list", 15), element("b", "", tr("View in", "切换视图")), icon("down", 13));
  lens.replaceChildren(new Option(title, ""));
  views.forEach((destination, index) => {
    if (index === view) return;
    const eligible = sets[index].includes(record) && (index !== 4 || data.targets.length);
    const visible = eligible && filterPredicate(destination)(record) && scopeMatches(destination.scope, record);
    const reason = !eligible ? tr("Not applicable", "不适用") : tr("Filtered out", "已被筛选隐藏");
    const option = new Option(pageName(index) + (visible ? "" : ` · ${reason}`), String(index));
    option.disabled = !visible;
    lens.append(option);
  });
  lens.onchange = () => {
    if (!lens.value) return;
    const index = Number(lens.value);
    const follow = () => {
      views[index].selected = record.decision.id;
      if (index === 4) views[index].proof = { id: record.decision.id };
      showView(index);
      scrollToSelection();
      if (index === 4) get("results").querySelector('[aria-pressed="true"]').focus();
      else get("lens").focus({ preventScroll: true });
    };
    if (get("drawer").open) {
      get("drawer").addEventListener("close", follow, { once: true });
      get("drawer").close();
    } else follow();
  };
}
function selectRecord(record, preferredTab = initialTab()) {
  active = record;
  state().selected = record.decision.id;
  trail.length = 0;
  tab = preferredTab;
  const reader = get("reader");
  reader.hidden = false;
  renderReader();
  if (view === 4 && !get("drawer").open) {
    get("drawer").append(reader);
    get("drawer").showModal();
    get("close").focus();
  }
}
function step(offset) {
  const index = items.indexOf(active);
  if (index < 0 || !items[index + offset]) return;
  selectRecord(items[index + offset], listTab());
  scrollToSelection();
}
function setExpanded(value) {
  get("workbench").classList.toggle("expanded", value);
  resizeColumns(get("workbench"), "list");
  iconControl(
    get("expand"),
    value ? "shrink" : "expand",
    value ? tr("Show list", "显示列表") : tr("Expand reading pane", "展开阅读区"),
  );
  if (!value) scrollToSelection();
}
function showView(index, reset = false) {
  state().top = get("results").scrollTop;
  view = index;
  if (reset) {
    state().top = 0;
    state().filters = freshFilters();
    state().query = "";
    state().selected = "";
    state().scope = "all";
    state().proof = undefined;
  }
  get("menu").close();
  document.body.dataset.view = [
    "constraints",
    "catalog",
    "timeline",
    "journal",
    "matrix",
    "impact",
    "health",
  ][view];
  get("heading").textContent = pageName(view);
  get("newDecision").hidden = view !== 1;
  get("newDecision").textContent = tr("+ New proposal", "+ 新建决策");
  get("intro").textContent = pages[view][chinese ? 3 : 2];
  if (!data.audit.rules.length && (view === 0 || view === 6)) {
    if (view === 0) get("intro").textContent = tr("Accepted decisions only.", "仅展示已采纳的决策。");
    get("intro").textContent += tr(" Rules not run · export with --rules PATH.", " 未执行规则检查，导出时可指定 --rules PATH。");
  }
  if (view === 6 && data.audit.since)
    get("intro").textContent += tr(" Changes since ", " 变更基准：") + data.audit.since.slice(0, 10);
  get("query").placeholder = view === 6
    ? tr("Find by owner, rule or task…", "按负责人、规则或任务查找…")
    : tr("Search this view…", "搜索当前视图…");
  get("query").value = state().query;
  for (const list of [nav, get("directory")]) {
    list.querySelector("[aria-current]")?.removeAttribute("aria-current");
    list.children[view].setAttribute("aria-current", "page");
  }
  moveHighlight(nav.children[view]);
  const choices = [
    ["risk", tr("Risk level", "风险优先")],
    ["id", tr("Decision ID", "决策编号")],
    ["date", tr("Newest first", "最新优先")],
    ["title", tr("Title", "标题")],
  ];
  if (view === 5) choices.push(["reach", tr("Most impact", "影响范围")]);
  if (view === 6) choices.unshift(["severity", tr("Severity", "严重程度")]);
  setOptions("sort", choices, state().sort);
  get("sortLabel").replaceChildren(
    icon("sort"),
    get("sort").selectedOptions[0].textContent,
    icon("down", 14),
  );
  renderList(true);
  iconControl(get("expand"), "expand", tr("Expand reading pane", "展开阅读区"));
}
const nav = get("nav");
const liquid = element("span", "liquid");
liquid.setAttribute("aria-hidden", "true");
let glide;
function moveHighlight(target) {
  if (liquid.parentElement === target) return;
  const from = liquid.isConnected ? liquid.getBoundingClientRect() : null;
  glide?.cancel();
  target.prepend(liquid);
  if (!from || reducedMotion.matches || !liquid.animate) return;
  const to = target.getBoundingClientRect();
  if (!to.width || !to.height) return;
  const distance = (from.top + from.height / 2 - to.top - to.height / 2) / to.height;
  const stretch = Math.min(1.1, Math.abs(distance) * 0.48);
  const rebound = Math.sign(distance) * stretch;
  const frame = (offset, shift, width, height) => ({
    offset,
    transform: `translateY(${shift * 100}%) scale(${width}, ${height})`,
  });
  glide = liquid.animate(
    [
      frame(0, distance, from.width / to.width, from.height / to.height),
      frame(0.29, distance * 0.68, 0.86, 1 + stretch),
      frame(0.58, distance * 0.08, 0.94, 1 + stretch * 0.42),
      frame(0.75, -rebound * 0.065, 1.055, 0.92),
      frame(0.9, rebound * 0.018, 0.98, 1.035),
      frame(1, 0, 1, 1),
    ],
    { duration: 410 + stretch * 95, easing: "cubic-bezier(0.34, 0.02, 0.44, 1)" },
  );
}
reducedMotion.addEventListener("change", () => glide?.cancel());
nav.addEventListener("focusin", (event) =>
  nav.classList.toggle("keyboard", event.target.matches(":focus-visible")),
);
for (const event of ["focusout", "pointerover"])
  nav.addEventListener(event, () => nav.classList.remove("keyboard"));
nav.onkeydown = (event) => {
  if (event.altKey || event.ctrlKey || event.metaKey || event.isComposing) return;
  const controls = Array.from(nav.children);
  const current = controls.indexOf(event.target);
  if (current < 0) return;
  const destinations = {
    ArrowDown: (current + 1) % controls.length,
    ArrowUp: (current + controls.length - 1) % controls.length,
    Home: 0,
    End: controls.length - 1,
  };
  if (!Object.hasOwn(destinations, event.key)) return;
  event.preventDefault();
  controls[destinations[event.key]].focus({ preventScroll: true });
};
function renderNav() {
  const directory = get("directory");
  nav.setAttribute("aria-label", tr("Board views", "看板视图"));
  nav.replaceChildren();
  directory.replaceChildren();
  pages.forEach((page, index) => {
    const open = () => showView(index);
    const item = button("", open, "dock-item");
    item.append(icon(page[4], 23), element("span", "dock-label", pageName(index)));
    item.setAttribute("aria-label", pageName(index));
    nav.append(item);
    const control = button("", open, "nav-item");
    control.append(icon(page[4], 18), element("span", "", pageName(index)));
    const style = index === 6 && sets[index].length ? "counter warning" : "counter";
    control.append(element("span", style, sets[index].length));
    directory.append(control);
  });
  get("areas").hidden = !allAreas.length;
  get("areasTitle").replaceChildren(tr("Areas", "决策领域"), icon("down", 13));
  get("areaLinks").replaceChildren();
  allAreas.forEach((area) => {
    const link = button(
      "",
      () => {
        const clear = state().filters.area === area && view === 1;
        showView(1, true);
        if (!clear) {
          state().filters.area = area;
          renderList();
        }
      },
      "nav-item area-link",
    );
    link.dataset.area = area;
    link.append(element("span", areaColors.get(area)), element("span", "", area));
    nameControl(link, tr("Browse area: ", "查看领域：") + area);
    get("areaLinks").append(link);
  });
}

let candidates = [];
let choice = 0;
function highlight(index) {
  choice = index;
  const rows = get("matches").children;
  for (const row of rows) row.setAttribute("aria-selected", "false");
  const current = rows[choice];
  current.setAttribute("aria-selected", "true");
  get("lookup").setAttribute("aria-activedescendant", current.id);
  current.scrollIntoView({ block: "nearest" });
}
function jumpTo(record) {
  get("palette").close();
  showView(1, true);
  selectRecord(record);
  scrollToSelection();
  listButtons.get(record.decision.id).focus({ preventScroll: true });
}
function updatePalette() {
  const terms = words(get("lookup").value);
  candidates = records.filter((record) => matches(record, terms));
  const options = get("matches");
  options.replaceChildren();
  get("lookup").removeAttribute("aria-activedescendant");
  if (!candidates.length) {
    options.append(element("p", "muted", tr("No matching decisions.", "没有匹配的决策。")));
    return;
  }
  candidates.forEach((record, index) => {
    const item = group(
      "option",
      icon(record.effective, 17),
      element("span", "code", record.decision.id),
      element("span", "option-title", record.decision.title),
      pill(record.effective),
    );
    item.id = `option-${index}`;
    item.setAttribute("role", "option");
    item.onclick = () => jumpTo(record);
    options.append(item);
  });
  highlight(0);
}
function openPalette() {
  get("lookup").value = "";
  get("palette").showModal();
  get("lookup").focus();
  updatePalette();
}
function setup() {
  document.documentElement.lang = chinese ? "zh-CN" : "en";
  showTheme();
  document.title = data.name + " · Lorevise";
  get("project").textContent = data.name;
  get("menuTitle").textContent = tr("Views and areas", "视图与领域");
  nameControl(get("toggle"), `${data.name} · ${get("menuTitle").textContent}`);
  get("language").replaceChildren(icon("globe"), chinese ? "English" : "中文");
  const offline = get("offline");
  if (data.ci) {
    const { status, history, count, generated } = data.ci;
    const baseline = history === "compared" ? tr(`${count} prior`, `对比 ${count} 版`) : label(history);
    offline.dataset.status = status;
    const stamp = [tr("Snapshot", "快照"), data.revision.slice(0, 8), label(status)].join(" · ");
    offline.replaceChildren(stamp, element("span", "baseline", `· ${baseline}`));
    offline.title = `${data.revision} · ${generated} · ${baseline}`;
  } else {
    offline.replaceChildren(element("span", "dot"), tr("Offline snapshot", "离线快照"));
    offline.title = tr("Regenerate the board after each change.", "内容变更后请重新生成看板。");
  }
  get("disclaimer").replaceChildren(
    icon("info", 15),
    element(
      "span",
      "",
      tr(
        "Snapshot only. Linked tests are not results. A matching fingerprint does not verify a live deployment.",
        "仅为离线快照。关联测试不等于测试通过，指纹匹配也不能证明当前部署已验证。",
      ),
    ),
  );
  get("magnifier").replaceChildren(icon("search", 18));
  get("query").placeholder = tr("Search this view…", "搜索当前视图…");
  nameControl(get("query"), tr("Search this view", "搜索当前视图"));
  nameControl(get("sort"), tr("Sort by", "排序方式"));
  get("jump").replaceChildren(
    icon("search", 17),
    element("span", "", tr("Jump to decision", "快速定位决策")),
    element("kbd", "", jumpKeys),
  );
  nameControl(get("jump"), tr("Jump to decision", "快速定位决策"));
  get("jumpIcon").replaceChildren(icon("search", 21));
  get("jumpHelp").textContent = tr(
    "All decisions, including history   ·   ↑ ↓ Navigate   ↵ Open   Esc Close",
    "全部决策（含历史）  ·  ↑ ↓ 选择   ↵ 打开   Esc 关闭",
  );
  get("lookup").placeholder = tr("Find by ID, title, tag or file…", "搜索编号、标题、标签或文件…");
  nameControl(get("lookup"), tr("Search all decisions, including history", "搜索全部决策（含历史）"));
  for (const [id, text] of Object.entries({
    filterTitle: tr("Filter decisions", "筛选决策"),
    areaLabel: tr("Area", "领域"),
    statusLabel: tr("Status", "决策状态"),
    ownerLabel: tr("Task owner", "任务负责人"),
    riskLabel: tr("Risk level", "风险等级"),
    flagLabel: tr("Only decisions with findings", "只看有待复核项的决策"),
    clear: tr("Clear filters", "清空筛选"),
    apply: tr("Apply filters", "应用筛选"),
    helpTitle: tr("Keyboard shortcuts", "键盘快捷键"),
  }))
    get(id).textContent = text;
  for (const [id, symbol, text] of [
    ["close", "close", tr("Close reader", "关闭阅读区")],
    ["back", "back", tr("Back to previous decision", "返回上条决策")],
    ["previous", "up", tr("Previous result", "上一条结果")],
    ["next", "down", tr("Next result", "下一条结果")],
    ["copyId", "copy", tr("Copy decision ID", "复制决策编号")],
  ])
    iconControl(get(id), symbol, text);
  nameControl(get("tabs"), tr("Decision details", "决策详情"));
  for (const control of document.querySelectorAll(".dismiss"))
    iconControl(control, "close", tr("Close", "关闭"));
  get("shortcuts").replaceChildren(
    icon("keyboard", 17),
    element("span", "", get("helpTitle").textContent),
    element("kbd", "", "?"),
  );
  get("keys").replaceChildren();
  for (const [keys, text] of [
    [jumpKeys, tr("Jump to any decision", "快速定位任意决策")],
    ["/", tr("Search this view", "搜索当前视图")],
    ["↑ ↓", tr("Previous or next decision in the reader", "在阅读区切换上一条或下一条决策")],
    ["← ↑ ↓ →", tr("Move between focused matrix cells", "在证据矩阵单元格间移动")],
    ["← →", tr("Switch focused tab", "切换已聚焦的页签")],
    ["↑ ↓  Enter", tr("Focus and open a dock view", "在左侧停靠栏选择并打开视图")],
    [
      "← →",
      tr(
        "Resize adjacent columns (Shift for larger steps)",
        "聚焦分隔条后调整列宽，按住 Shift 加大步幅",
      ),
    ],
    ["Enter", tr("Reset focused column group", "恢复当前分栏的默认宽度")],
    ["Esc", tr("Cancel drag, close dialog or exit expanded view", "取消拖动、关闭弹窗或退出展开阅读")],
    ["?", get("helpTitle").textContent],
  ])
    get("keys").append(group("help-row", element("span", "", text), element("kbd", "", keys)));
  renderNav();
  showView(view);
}
get("jump").onclick = openPalette;
get("lookup").oninput = updatePalette;
get("lookup").onkeydown = (event) => {
  if (event.isComposing || !candidates.length) return;
  if (event.key === "Enter") {
    event.preventDefault();
    jumpTo(candidates[choice]);
  }
  if (["ArrowDown", "ArrowUp"].includes(event.key)) {
    event.preventDefault();
    highlight((choice + (event.key === "ArrowDown" ? 1 : -1) + candidates.length) % candidates.length);
  }
};
get("toggle").onclick = () => {
  get("menu").showModal();
  get("toggle").setAttribute("aria-expanded", "true");
  get("directory").children[view].focus();
};
get("menu").onclose = () => get("toggle").setAttribute("aria-expanded", "false");
get("shortcuts").onclick = () => get("help").showModal();
darkMode.addEventListener("change", showTheme);
get("theme").onclick = () => {
  themeOverride = document.documentElement.dataset.theme !== "dark";
  showTheme();
};
get("language").onclick = () => {
  const current = {
    tab,
    active,
    trail: [...trail],
    offset: get("reading").scrollTop,
    expanded: get("workbench").classList.contains("expanded"),
  };
  chinese = !chinese;
  setup();
  if (!get("reader").hidden) {
    active = current.active;
    tab = current.tab;
    trail.push(...current.trail);
    renderReader();
    if (current.expanded) setExpanded(true);
    get("reading").scrollTop = current.offset;
  }
};
get("filters").onclick = openFilters;
get("newDecision").onclick = () => openDraft("new");
get("filterForm").onsubmit = (event) => {
  event.preventDefault();
  state().filters = {
    area: get("area").value,
    status: get("status").value,
    owner: view === 6 ? get("owner").value : "",
    risk: get("risk").value,
    flagged: get("flagged").checked,
  };
  get("refine").close();
  renderList();
};
get("clear").onclick = () => {
  state().filters = freshFilters();
  get("refine").close();
  renderList();
};
get("sort").onchange = () => {
  state().sort = get("sort").value;
  get("results").scrollTop = 0;
  showView(view);
  scrollToSelection();
};
get("query").oninput = () => {
  state().query = get("query").value;
  renderList();
};
get("results").onkeydown = moveBetweenCells;
get("copyId").onclick = () => copyValue(active.decision.id);
get("back").onclick = goBack;
get("next").onclick = () => step(1);
get("previous").onclick = () => step(-1);
get("expand").onclick = () => setExpanded(!get("workbench").classList.contains("expanded"));
get("close").onclick = () => get("drawer").close();
get("drawer").onclose = () => {
  get("workbench").append(get("reader"));
  get("reader").hidden = view === 4 || !items.length;
  if (!get("reader").hidden) renderReader();
};
for (const control of document.querySelectorAll(".dismiss"))
  control.onclick = () => control.closest("dialog").close();
for (const dialog of document.querySelectorAll("dialog"))
  dialog.addEventListener("click", (event) => {
    const bounds = dialog.getBoundingClientRect();
    if (
      event.target === dialog &&
      (event.clientX < bounds.left ||
        event.clientX > bounds.right ||
        event.clientY < bounds.top ||
        event.clientY > bounds.bottom)
    )
      dialog.close();
  });
get("tabs").onkeydown = (event) => {
  if (!["ArrowLeft", "ArrowRight"].includes(event.key)) return;
  event.preventDefault();
  const keys = Array.from(get("tabs").children, (control) => control.id.slice(4));
  const offset = event.key === "ArrowRight" ? 1 : -1;
  switchTab(keys[(keys.indexOf(tab) + offset + keys.length) % keys.length], true);
};
document.addEventListener("keydown", (event) => {
  if (event.isComposing || event.altKey || event.defaultPrevented) return;
  if (document.querySelector("dialog[open]:not(#drawer)")) return;
  const modal = get("drawer").open;
  if (event.ctrlKey || event.metaKey) {
    if (!modal && event.key.toLowerCase() === "k") {
      event.preventDefault();
      openPalette();
    }
    return;
  }
  if (event.target.matches("select,input,textarea")) {
    if (event.target === get("query") && event.key === "Enter" && listButtons.size) {
      event.preventDefault();
      const first = listButtons.values().next().value;
      first.focus();
      first.click();
    }
    return;
  }
  if (!modal && event.key === "/") {
    event.preventDefault();
    if (get("workbench").classList.contains("expanded")) setExpanded(false);
    get("query").focus();
    get("query").select();
  } else if (!modal && event.key === "?") get("help").showModal();
  else if (!modal && event.key === "Escape" && get("workbench").classList.contains("expanded"))
    setExpanded(false);
  else if (
    ["ArrowUp", "ArrowDown"].includes(event.key) &&
    !get("reader").hidden &&
    items.includes(active)
  ) {
    event.preventDefault();
    const focusRow = event.target.closest(".result");
    step(event.key === "ArrowDown" ? 1 : -1);
    if (focusRow) listButtons.get(state().selected).focus({ preventScroll: true });
  }
});
setup();
