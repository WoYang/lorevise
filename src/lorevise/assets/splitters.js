"use strict";

const widthGroups = {
  list: [[270, 320], "Resize list and reader", "调整列表与阅读区宽度"],
  preview: [[540, 244], "Resize matrix and preview", "调整矩阵与预览区宽度"],
  matrix: [[200, 154], "Resize matrix columns", "调整矩阵列宽"],
  notes: [[360, 246], "Resize note and references", "调整正文与参考信息宽度"],
  versions: [[185], "Resize revision comparison", "调整版本对照宽度"],
  evidence: [[230], "Resize target evidence", "调整各目标验证依据宽度"],
  paths: [[140], "Resize evidence paths", "调整证据路径列宽"],
  graph: [[120], "Resize relationship columns", "调整关联图列宽"],
  indirect: [[120], "Resize indirect references", "调整间接引用列宽"],
};
const widthMemory = new Map();

function readWidths(key, count) {
  if (!widthMemory.has(key)) {
    let saved;
    try {
      saved = JSON.parse(localStorage.getItem(key));
    } catch {
      saved = null;
    }
    const valid =
      Array.isArray(saved) &&
      saved.length === count &&
      saved.every((value) => Number.isFinite(value) && value > 0 && value < 1) &&
      Math.abs(saved.reduce((sum, value) => sum + value, 0) - 1) < 0.0001;
    widthMemory.set(key, valid ? saved : null);
  }
  return widthMemory.get(key);
}

function saveWidths(key, ratios) {
  widthMemory.set(key, ratios);
  try {
    if (ratios) localStorage.setItem(key, JSON.stringify(ratios));
    else localStorage.removeItem(key);
  } catch {
    return;
  }
}

function fitWidths(ratios, minimum, total, firstLimit) {
  let remaining = total;
  let reserved = minimum.reduce((sum, value) => sum + value, 0);
  return ratios.map((ratio, index) => {
    reserved -= minimum[index];
    const desired = index === ratios.length - 1 ? remaining : ratio * total;
    const limit = index === 0 ? firstLimit : total;
    const width = Math.max(minimum[index], Math.min(desired, remaining - reserved, limit));
    remaining -= width;
    return width;
  });
}

function columnSizer(root, kind) {
  const [limits, english, translated] = widthGroups[kind];
  const headers = root.tHead ? Array.from(root.tHead.rows[0].cells) : null;
  const handles = [];
  let widths, minimum, firstLimit, total, key, drag;

  function apply(next) {
    widths = next;
    if (headers) {
      headers.forEach((cell, index) => (cell.style.width = `${widths[index]}px`));
      root.style.setProperty("--pinned-width", `${widths[0]}px`);
    } else {
      root.style.gridTemplateColumns = widths.map((value) => `minmax(0, ${value}fr)`).join(" ");
    }
    updateValues();
  }

  function maximum(index, values) {
    const available = values[index] + values[index + 1] - minimum[index + 1];
    return index === 0 ? Math.min(available, firstLimit) : available;
  }

  function updateValues() {
    handles.forEach((handle, index) => {
      handle.setAttribute("aria-valuemin", Math.round(minimum[index]));
      handle.setAttribute("aria-valuemax", Math.round(maximum(index, widths)));
      handle.setAttribute("aria-valuenow", Math.round(widths[index]));
      handle.setAttribute("aria-valuetext", `${Math.round(widths[index])} px`);
      handle.dataset.widths = `${Math.round(widths[index])} / ${Math.round(widths[index + 1])} px`;
    });
  }

  function move(index, start, delta) {
    const next = [...start];
    const change = Math.max(
      minimum[index] - start[index],
      Math.min(delta, maximum(index, start) - start[index]),
    );
    next[index] += change;
    next[index + 1] -= change;
    apply(next);
  }

  function commit() {
    saveWidths(
      key,
      widths.map((value) => value / total),
    );
    if (headers) fitRowContext();
  }

  function cancel(handle) {
    const pointer = drag.pointer;
    drag = null;
    handle.classList.remove("dragging");
    if (handle.hasPointerCapture(pointer)) handle.releasePointerCapture(pointer);
    measure();
  }

  function reset() {
    saveWidths(key, null);
    measure();
    if (headers) fitRowContext();
  }

  function makeHandle(index) {
    const handle = element("span", "splitter");
    handle.tabIndex = 0;
    handle.setAttribute("role", "separator");
    handle.setAttribute("aria-orientation", "vertical");
    if (kind === "list") handle.setAttribute("aria-controls", "results reader");
    if (kind === "preview") handle.setAttribute("aria-controls", "results proof");
    if (!headers) handle.style.gridColumn = `${index + 1} / ${index + 2}`;
    handle.onpointerdown = (event) => {
      if (event.button !== 0 || drag) return;
      event.preventDefault();
      handle.focus({ preventScroll: true });
      handle.setPointerCapture(event.pointerId);
      drag = { pointer: event.pointerId, start: event.clientX, widths };
      handle.classList.add("dragging");
    };
    handle.onpointermove = (event) => {
      if (drag?.pointer === event.pointerId && (event.clientX !== drag.start || drag.widths !== widths))
        move(index, drag.widths, event.clientX - drag.start);
    };
    handle.onpointerup = (event) => {
      if (drag?.pointer !== event.pointerId) return;
      if (drag.widths !== widths) commit();
      drag = null;
      handle.classList.remove("dragging");
    };
    handle.onlostpointercapture = (event) => {
      if (drag?.pointer === event.pointerId) cancel(handle);
    };
    handle.ondblclick = reset;
    handle.onkeydown = (event) => {
      if (event.altKey || event.ctrlKey || event.metaKey || event.isComposing) return;
      if (drag) {
        if (event.key === "Escape") cancel(handle);
        else return;
      } else if (event.key === "Enter") reset();
      else {
        const step = event.shiftKey ? 48 : 12;
        const shifts = { ArrowLeft: -step, ArrowRight: step, Home: -total, End: total };
        if (!Object.hasOwn(shifts, event.key)) return;
        move(index, widths, shifts[event.key]);
        commit();
      }
      event.preventDefault();
    };
    return handle;
  }

  function measure() {
    if (drag) return;
    if (headers) {
      for (const cell of headers) cell.style.removeProperty("width");
      root.style.removeProperty("--pinned-width");
    } else root.style.removeProperty("grid-template-columns");
    const style = getComputedStyle(root);
    widths = headers
      ? headers.map((cell) => cell.getBoundingClientRect().width)
      : style.gridTemplateColumns
          .split(" ")
          .map(parseFloat)
          .filter((width) => width > 0);
    const count = widths.length;
    while (handles.length > Math.max(0, count - 1)) handles.pop().remove();
    if (count < 2) return;
    key = `lorevise.widths.1.${document.body.dataset.view}.${kind}.${count}`;
    total = widths.reduce((sum, value) => sum + value, 0);
    minimum = widths.map((width, index) => limits[index] ?? limits.at(-1));
    if (kind === "preview") {
      const [decision, target] = widthGroups.matrix[0];
      minimum[0] = Math.max(minimum[0], decision + data.targets.length * target);
    }
    if (minimum.reduce((sum, value) => sum + value, 0) > total)
      minimum = widths.map((width, index) => Math.min(width, minimum[index]));
    firstLimit = headers ? Math.max(minimum[0], root.parentElement.clientWidth - minimum[1]) : total;
    const gap = parseFloat(style.columnGap) || 0;
    for (let index = 0; index < count - 1; index++) {
      const handle = (handles[index] ??= makeHandle(index));
      const parent = headers ? headers[index] : root;
      if (!headers) handle.style.right = kind === "preview" ? "-12px" : `${-6 - gap / 2}px`;
      if (handle.parentElement !== parent) parent.append(handle);
      const suffix = count > 2 ? ` ${index + 1} / ${index + 2}` : "";
      const name = tr(english, translated) + suffix;
      handle.setAttribute("aria-label", name);
      handle.title = name + tr(" · Drag to resize, double-click to reset", " · 拖动调整，双击恢复默认");
    }
    const saved = readWidths(key, count);
    if (saved || widths[0] > firstLimit || widths.some((width, index) => width < minimum[index])) {
      const ratios = saved ?? widths.map((width) => width / total);
      apply(fitWidths(ratios, minimum, total, firstLimit));
    } else updateValues();
  }

  return measure;
}

const columnObservers = new WeakMap();
const widthChanges =
  window.ResizeObserver &&
  new ResizeObserver((entries) => {
    for (const { target, contentRect } of entries) {
      if (!target.isConnected) {
        widthChanges.unobserve(target);
        columnObservers.delete(target);
        continue;
      }
      const entry = columnObservers.get(target);
      if (!entry || entry.width === contentRect.width) continue;
      entry.width = contentRect.width;
      if (entry.width) entry.measure();
    }
  });

function resizeColumns(root, kind) {
  if (!root) return;
  let entry = columnObservers.get(root);
  if (!entry) {
    entry = { measure: columnSizer(root, kind) };
    columnObservers.set(root, entry);
    if (!root.tHead) widthChanges?.observe(root);
  }
  entry.measure();
}
