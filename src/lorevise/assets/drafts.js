"use strict";

function proposalLabel(kind) {
  if (kind === "reassess") return tr("Request review", "提出复核");
  if (kind === "replace") return tr("Propose replacement", "提出替代");
  return tr("New decision proposal", "新建决策提案");
}

function proposalButton(kind, record) {
  const action = button(proposalLabel(kind), () => openDraft(kind, record));
  action.id = kind;
  action.setAttribute("aria-haspopup", "dialog");
  return action;
}

function proposalMarkdown(kind, original, values) {
  const lines = ["---", `id: ${JSON.stringify(values.id)}`, "status: proposed", "level: L1", `risk: ${values.risk}`];
  if (kind === "reassess") lines.push(`reassesses: ${JSON.stringify(original)}`);
  if (kind === "replace") lines.push(`supersedes: [${JSON.stringify(original)}]`);
  lines.push("---", `# ${values.title}`);
  const reason = values.category ? `${values.category}: ${values.reason}` : values.reason;
  for (const [heading, text] of [
    ["Context", reason],
    ["Decision", values.decision],
    ["Alternatives", values.alternative],
    ["Revisit when", values.revisit],
  ]) {
    if (text) lines.push("", `## ${heading}`, text);
  }
  return lines.join("\n") + "\n";
}

function previewProposal(kind, original, values) {
  const markdown = proposalMarkdown(kind, original, values);
  const hint = tr(
    "L1 draft only. Check the current record, scope and evidence. Save a new file in a native notes folder, run lorevise check and request human review. Close to edit.",
    "仅为 L1 草案。核对现行决策、范围与证据后，在原生决策目录另存新文件，运行 lorevise check 并提交人工评审。关闭预览可继续编辑。",
  );
  previewText(`${proposalLabel(kind)} · ${values.id}`, hint, markdown);
  const download = get("downloadDraft");
  download.hidden = false;
  download.textContent = tr("Download Markdown", "下载 Markdown");
  download.onclick = () => {
    const url = URL.createObjectURL(new Blob([markdown], { type: "text/markdown;charset=utf-8" }));
    const link = element("a");
    link.href = url;
    link.download = `proposal-${values.id}.md`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
}

function validateDraft(field) {
  const text = field.value.trim();
  if (field.required && !text) return tr("Enter a value.", "请填写内容。");
  if (field.name === "id") {
    if (!/^[A-Za-z0-9][A-Za-z0-9._-]{0,95}$/.test(text))
      return tr("Use 1–96 letters or digits, then . _ - as needed.", "使用 1–96 个英文字母、数字、点、下划线或连字符，以字母或数字开头。");
    if (records.some(({ decision }) => decision.id.toLowerCase() === text.toLowerCase()))
      return tr("ID already in this snapshot.", "快照中已存在此编号。");
  }
  if (/[\p{C}\p{Z}]/u.test(text.replace(/[ \n]/g, "")) || /^ {0,3}(?:#{1,2} |```|~~~|---)/m.test(text))
    return tr("Use plain prose without headings, separators, fences or control characters.", "请使用纯文本，不要包含标题、分隔线、代码围栏或控制字符。");
  return "";
}

function openDraft(kind, record, trigger = "") {
  const review = kind === "reassess";
  const note = record?.decision;
  const original = note?.id;
  const dialog = get("draft");
  const fields = get("draftFields");
  const form = get("draftForm");
  fields.replaceChildren();
  get("draftHeading").textContent = proposalLabel(kind);
  get("draftNotice").textContent = tr("Proposed only · No changes saved", "仅生成提案，不写入项目");
  get("draftPreview").textContent = tr("Preview Markdown", "预览 Markdown");
  if (note) {
    const statement = review
      ? tr("Review does not invalidate this decision.", "请求复核不会使原决策失效。")
      : tr("The original remains in effect until human acceptance. No evidence is inherited.", "人工采纳前原决策继续生效，不继承原有验证结果。");
    const origin = group("draft-origin", element("strong", "", `${original} · ${note.title}`), element("p", "muted", statement));
    if (note.sections["revisit when"]) {
      const conditions = element("details");
      conditions.append(element("summary", "", label("revisit when")), element("p", "prose", note.sections["revisit when"]));
      origin.append(conditions);
    }
    fields.append(origin);
  }
  const controls = [];
  function field(name, caption, type = "textarea", required = true) {
    const control = element(type);
    control.name = name;
    control.required = required;
    if (type === "input") control.maxLength = name === "id" ? 96 : 240;
    if (type === "textarea") {
      control.rows = 2;
      control.maxLength = 8000;
    }
    const wrapper = element("label", "draft-" + name);
    wrapper.append(element("span", "", caption), control);
    fields.append(wrapper);
    control.oninput = () => control.setCustomValidity("");
    controls.push(control);
    return control;
  }
  const key = field("id", tr("New ID", "新编号"), "input");
  const risk = field("risk", tr("Risk", "风险等级"), "select");
  for (const item of ["normal", "high", "critical"]) risk.append(new Option(label(item), item));
  risk.value = note?.risk || "normal";
  const title = field("title", tr("Title", "标题"), "input");
  if (review) {
    title.value = tr(`Reassess ${original}`, `复核 ${original}`);
    const category = field("category", tr("Trigger", "复核原因"), "select");
    category.append(new Option(tr("Choose a trigger…", "选择原因…"), ""));
    for (const option of [
      tr("Assumption changed", "成立前提变化"),
      tr("Implementation divergence", "实现与决策偏离"),
      tr("Stale evidence", "验证证据过期"),
      tr("Better alternative", "出现更优方案"),
      tr("Omission", "决策存在遗漏"),
      tr("Other", "其他"),
    ]) category.append(new Option(option, option));
  }
  const reason = field("reason", review ? tr("Observation or counterexample", "观察到的变化或反例") : tr("Why now?", "背景与原因"));
  if (trigger) reason.value = `${original} · ${trigger} — `;
  field("decision", review ? tr("What should be checked?", "建议核对什么？") : tr("Proposed decision", "建议采用的方案"));
  if (!review) {
    field("alternative", tr("Alternatives (optional)", "备选方案及取舍（选填）"), "textarea", false);
    field("revisit", tr("Revisit when (optional)", "重评条件（选填）"), "textarea", false);
  }
  form.onsubmit = (event) => {
    event.preventDefault();
    for (const control of controls) control.setCustomValidity(validateDraft(control));
    if (!form.reportValidity()) return;
    const values = Object.fromEntries(controls.map((control) => [control.name, control.value.trim()]));
    previewProposal(kind, original, values);
  };
  dialog.onclose = () => {
    fields.replaceChildren();
    form.onsubmit = null;
  };
  dialog.showModal();
  key.focus();
}
