const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...children) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
};

const COLOURS = { diabetes: "#c2452a", ckd: "#7a4ba8", lipids: "#1f6cb3", asthma: "#b0327a", copd: "#4a6072" };
const calm = matchMedia("(prefers-reduced-motion: reduce)");
const wide = matchMedia("(min-width: 861px)");
const inColour = (id, node) => { node.style.setProperty("--c", COLOURS[id]); return node; };

let setup, guidelines, current = null, previous = null, busy = false;

/* ---------- Guideline viewer ---------- */

const loader = new IntersectionObserver((entries) => {
  for (const { isIntersecting, target } of entries) {
    if (!isIntersecting || target.dataset.loaded) continue;
    target.dataset.loaded = "1";
    target.prepend(el("img", {
      src: `/page/${target.dataset.doc}/${target.dataset.page}.jpg`,
      alt: `Page ${+target.dataset.page + 1}`,
    }));
  }
}, { root: $("pages"), rootMargin: "900px 0px" });

function openGuideline(id) {
  introduce(false);
  if (current === id) return;
  current = id;
  const g = guidelines[id];
  loader.disconnect();
  $("pages").replaceChildren(...g.sizes.map(([w, h], n) => {
    const sheet = el("div", { className: "sheet" });
    sheet.style.aspectRatio = `${w} / ${h}`;
    Object.assign(sheet.dataset, { doc: id, page: n });
    loader.observe(sheet);
    return sheet;
  }));
  $("pages").scrollTop = 0;
  $("title").textContent = `${g.title}, ${g.date}`;
  $("total").textContent = `of ${g.sizes.length}`;
  $("page").max = g.sizes.length;
  $("page").value = 1;
  $("pdf").href = `/pdf/${id}.pdf`;
  inColour(id, document.querySelector(".about"));
  for (const tab of $("tabs").children) tab.setAttribute("aria-current", tab.dataset.id === id);
}

/** Show or hide the opening view: the five covers. */
function introduce(on) {
  document.body.classList.toggle("introducing", on);
  if (!on) return;
  clearSource();
  current = null;
  for (const tab of $("tabs").children) tab.setAttribute("aria-current", false);
}

function scrollToSpot(page, y, center) {
  const box = $("pages"), sheet = box.children[page];
  const top = sheet.offsetTop + y * sheet.offsetHeight - (center ? box.clientHeight * 0.3 : 12);
  // For a long jump, skip most of the way and glide the last stretch.
  const away = top - box.scrollTop, glide = box.clientHeight * 0.9;
  if (Math.abs(away) > glide * 2) box.scrollTop = top - Math.sign(away) * glide;
  box.scrollTo({ top, behavior: calm.matches ? "instant" : "smooth" });
}

function clearSource() {
  document.querySelectorAll(".mark").forEach((m) => m.remove());
  document.querySelectorAll(".cite.on").forEach((c) => c.classList.remove("on"));
  $("thread").classList.remove("show", "draw");
}

/** Open the guideline at the exact words behind a link and mark them. */
function showSource(link, node) {
  document.body.classList.add("reading");
  openGuideline(link.doc);
  clearSource();
  node?.classList.add("on");
  link.boxes.forEach((b, n) => {
    const mark = el("div", { className: "mark" });
    const pad = 0.0015;
    mark.style.setProperty("--n", n);
    mark.style.left = `${(b.x - pad) * 100}%`;
    mark.style.top = `${(b.y - pad) * 100}%`;
    mark.style.width = `${(b.w + pad * 2) * 100}%`;
    mark.style.height = `${(b.h + pad * 2) * 100}%`;
    $("pages").children[b.page].append(mark);
  });
  scrollToSpot(link.page, link.boxes[0]?.y ?? 0, true);
  $("page").value = link.page + 1;
  void $("thread").getBoundingClientRect(); // restart the drawing animation
  $("thread").classList.add("draw");
  drawThread();
}

/** Join the chosen phrase to its sentence, while both are on screen. */
function drawThread() {
  const thread = $("thread"), from = document.querySelector(".cite.on"), to = document.querySelector(".mark");
  const log = $("log").getBoundingClientRect(), desk = $("pages").getBoundingClientRect();
  const lines = from?.getClientRects(), a = lines?.[lines.length - 1];
  // The mark grows from zero width as it is drawn, but its left edge and height are already right.
  const b = to?.getBoundingClientRect();
  const on = a && b && a.bottom > log.top + 4 && a.bottom < log.bottom && b.top > desk.top && b.bottom < desk.bottom;
  thread.classList.toggle("show", Boolean(on));
  if (!on) return;
  // Stop in the page margin, so the line never covers a recommendation's number.
  const sheet = to.parentElement.getBoundingClientRect();
  const y1 = a.bottom + 1, x2 = Math.min(b.left - 9, sheet.left + sheet.width * 0.1), y2 = b.top + b.height / 2;
  const edge = Math.max(log.right - 34, a.right), bend = (x2 - edge) / 2;
  const d = `M${a.right - 2} ${y1}H${edge}C${edge + bend} ${y1} ${x2 - bend} ${y2} ${x2} ${y2}`;
  thread.querySelectorAll("path").forEach((p) => p.setAttribute("d", d));
  thread.querySelector("circle").setAttribute("cx", x2);
  thread.querySelector("circle").setAttribute("cy", y2);
}
for (const side of ["log", "pages"]) $(side).addEventListener("scroll", drawThread, { passive: true });
addEventListener("resize", drawThread);

$("pages").addEventListener("scroll", () => {
  const box = $("pages"), line = box.scrollTop + box.clientHeight * 0.4;
  let lo = 0, hi = box.children.length - 1;
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1;
    if (box.children[mid].offsetTop <= line) lo = mid; else hi = mid - 1;
  }
  if (document.activeElement !== $("page")) $("page").value = lo + 1;
}, { passive: true });

function goToPage(event) {
  event.preventDefault();
  const n = Math.min(Math.max(1, parseInt($("page").value, 10) || 1), +$("page").max);
  $("page").value = n;
  scrollToSpot(n - 1, 0, false);
}
$("goto").addEventListener("submit", goToPage);
$("page").addEventListener("change", goToPage);
$("back").addEventListener("click", () => document.body.classList.remove("reading"));

/* ---------- Chat ---------- */

function sourceLink(link, className, ...children) {
  const a = el("a", {
    className, href: `/pdf/${link.doc}.pdf#page=${link.page + 1}`,
    title: `${guidelines[link.doc].short}, page ${link.page + 1}: “${link.quote}”`,
  }, ...children);
  a.addEventListener("click", (e) => {
    if (e.metaKey || e.ctrlKey || e.shiftKey) return; // let people open the PDF in a new tab
    e.preventDefault();
    // A source card uses the phrase it belongs to, so the line still has somewhere to start.
    showSource(link, className === "cite" ? a : a.closest(".answer")?.querySelector(`.cite[href="${a.getAttribute("href")}"]`));
  });
  return a;
}

function renderPoint(point) {
  const p = el("p");
  for (const s of point.segments) {
    const text = s.text.replace(/(\d)([–-])(?=\d)/g, "$1\u2060$2\u2060"); // keep a range like 7.0–8.5% on one line
    p.append(s.link ? sourceLink(s.link, "cite", text) : text);
  }
  if (point.unproven_figures.length) {
    p.append(el("span", {
      className: "figure",
      textContent: `Check this against the guideline: ${point.unproven_figures.join(", ")} is not in the quoted text.`,
    }));
  }
  return p;
}

function renderSources(points) {
  const seen = new Map();
  for (const { link } of points.flatMap((p) => p.segments)) {
    if (link && !seen.has(link.doc + link.where)) seen.set(link.doc + link.where, link);
  }
  return el("ul", { className: "sources" }, ...[...seen.values()].map((link) => {
    return inColour(link.doc, el("li", {}, sourceLink(link, "",
      el("span", { className: "tab", textContent: guidelines[link.doc].short }),
      el("b", { textContent: link.where }),
      el("span", { className: "where" },
        el("span", { textContent: `Page ${link.page + 1}` }), el("span", { textContent: link.grade ?? "" })))));
  }));
}

function checkedLine(r) {
  const parts = [];
  const links = r.points.flatMap((p) => p.segments).filter((s) => s.link).length;
  if (r.status === "answered" || r.status === "partly_answered") {
    parts.push(`${links === 1 ? "The quote behind this link was" : links === 2 ? "Both quotes were" : `All ${links} quotes were`} found word for word in the guideline${new Set(r.points.flatMap((p) => p.segments).map((s) => s.link?.doc).filter(Boolean)).size > 1 ? "s" : ""}.`);
  }
  if (r.withheld) {
    parts.push(`${r.withheld} statement${r.withheld > 1 ? "s were" : " was"} left out because the quote could not be found.`);
  }
  if (r.usage?.cost != null) parts.push(`Cost: $${r.usage.cost.toFixed(r.usage.cost < 0.01 ? 4 : 3)}.`);
  return parts.join(" ");
}

function renderReply(r) {
  const out = [];
  const plain = (text) => el("p", { textContent: text });
  if (r.status === "not_in_guidelines") {
    out.push(el("div", { className: "reply" },
      plain("These five guidelines don’t answer that. They are my only source, so I won’t guess.")));
  } else {
    const verbatim = r.status === "passages_only" || r.status === "could_not_verify";
    if (r.status === "could_not_verify") {
      out.push(plain("I wrote an answer, but its quotes could not be found in the guidelines, so I left it out. These are the closest passages, word for word."));
    }
    if (r.points.length) {
      out.push(el("div", { className: verbatim ? "reply passages" : "reply" }, ...r.points.map(renderPoint)));
      if (r.not_covered) out.push(el("p", { className: "gap", textContent: `Not covered in these guidelines: ${r.not_covered}` }));
      out.push(renderSources(r.points));
    } else {
      out.push(plain("No passages matched those words. Try naming the condition or drug."));
    }
  }
  const line = checkedLine(r);
  if (line) {
    const note = el("p", { className: "checked" });
    if (r.points.length && r.status !== "could_not_verify") note.innerHTML = '<svg viewBox="0 0 20 20" aria-hidden="true"><path d="m4 10.5 4 4 8-9"/></svg>';
    note.append(el("span", { textContent: line }));
    out.push(note);
  }
  return out;
}

/** Read a reply that arrives as one JSON object per line. */
async function* readLines(res) {
  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
  let rest = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    const lines = (rest + value).split("\n");
    rest = lines.pop();
    for (const line of lines) yield JSON.parse(line);
  }
}

async function* send(question) {
  const res = await fetch("/api/ask", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, previous }),
  });
  if (!res.ok) throw new Error("That question could not be sent. Shorten it and ask again.");
  yield* readLines(res);
}

/** Ask a question. The tour passes a saved reply, which is shown the same way without sending anything. */
async function ask(question, saved) {
  question = question.trim();
  if (busy || question.length < 3) return;
  busy = true;
  $("composer").querySelector("button").disabled = $("how").disabled = true;
  $("log").querySelector(".start")?.remove();
  clearSource();
  $("restart").hidden = false;
  $("question").value = "";
  resize();

  const asked = el("p", { className: "asked", textContent: question });
  const waiting = el("p", { className: "waiting" }, el("i", { textContent: "Searching five guidelines" }));
  const slot = el("div", { className: "answer" }, waiting);
  $("log").append(asked, slot);
  asked.scrollIntoView({ block: "start" });
  const chat = $("log").dataset.chat;
  try {
    let body = null;
    for await (const step of saved ?? send(question)) {
      if (step.error) throw new Error(step.error);
      if (step.result) body = step.result;
      if (step.found) {
        const names = Object.keys(step.found).map((d) => guidelines[d].short);
        const total = Object.values(step.found).reduce((a, b) => a + b, 0);
        waiting.firstChild.textContent = `Reading ${total} passages from ${new Intl.ListFormat("en").format(names)}`;
      }
    }
    if (!body) throw new Error("The answer stopped before it finished. Ask again.");
    if ($("log").dataset.chat !== chat) return; // the chat was restarted while waiting
    slot.replaceChildren(...renderReply(body));
    asked.scrollIntoView({ block: "start" }); // there is only room to scroll this far once the reply is in
    previous = question;
    // Bring up the source straight away, except on narrow screens where it would cover the answer.
    const first = body.points.flatMap((p) => p.segments).findIndex((s) => s.link);
    if (first >= 0 && wide.matches && !saved) slot.querySelector(".cite").click();
  } catch (e) {
    if ($("log").dataset.chat !== chat) return;
    const message = e instanceof TypeError ? "The app isn’t responding. Check that it is still running in the terminal." : e.message;
    slot.replaceChildren(el("p", { className: "error", textContent: message }));
    $("question").value = question;
    resize();
  } finally {
    busy = false;
    $("composer").querySelector("button").disabled = $("how").disabled = false;
  }
}

function startScreen() {
  previous = null;
  $("restart").hidden = true;
  $("log").dataset.chat = Date.now();
  const names = { "Type 2 diabetes": "Type 2 diabetes", "Other guidelines": "Other guidelines", "Should refuse": "Trick questions" };
  const cards = el("div", { className: "cards" });
  const show = (group, button) => {
    for (const b of groups.children) b.setAttribute("aria-pressed", b === button);
    cards.replaceChildren(...setup.questions.filter((q) => q.group === group).map((q) => {
      const b = el("button", { type: "button" }, el("span", { textContent: q.question }));
      if (group === "Other guidelines") {
        b.append(inColour(q.doc, el("span", { className: "from" }, el("span", { className: "dot" }), guidelines[q.doc].short)));
      } else if (group === "Should refuse") b.append(el("span", { className: "from", textContent: "Not covered, so it should say so" }));
      b.addEventListener("click", () => ask(q.question));
      return b;
    }));
  };
  const groups = el("div", { className: "groups" }, ...Object.entries(names).map(([group, name]) => {
    const b = el("button", { type: "button", textContent: name });
    b.addEventListener("click", () => show(group, b));
    return b;
  }));
  $("log").replaceChildren(el("div", { className: "start" },
    el("h1", {}, el("span", { textContent: "Ask a question." }), el("span", {}, "See the ", el("em", { textContent: "source." }))),
    el("p", { className: "lede", textContent: "Answers come only from five clinical guidelines. Click any yellow words to open the page they came from." }),
    groups, cards));
  show("Type 2 diabetes", groups.firstChild);
  $("log").scrollTop = 0;
  introduce(true);
}

function resize() {
  const box = $("question");
  box.style.height = "auto";
  box.style.height = `${box.scrollHeight}px`;
}

$("question").addEventListener("input", resize);
$("question").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); ask($("question").value); }
});
$("composer").addEventListener("submit", (e) => { e.preventDefault(); ask($("question").value); });
if (!wide.matches) $("question").placeholder = "Ask a question";
$("restart").addEventListener("click", startScreen);
$("how").addEventListener("click", () => startTour());

(async () => {
  setup = await (await fetch("/api/setup")).json();
  guidelines = Object.fromEntries(setup.guidelines.map((g) => [g.id, g]));
  $("tabs").append(...setup.guidelines.map((g) => {
    const tab = inColour(g.id, el("button", { type: "button", textContent: g.short }));
    tab.dataset.id = g.id;
    tab.addEventListener("click", () => openGuideline(g.id));
    return tab;
  }));
  if (setup.mode === "passages_only") {
    $("notice").hidden = false;
    $("notice").textContent = "No OpenAI key yet, so replies are the closest guideline passages word for word, not summaries.";
  }
  $("covers").append(...setup.guidelines.map((g) => {
    const cover = inColour(g.id, el("button", { type: "button" },
      el("span", {}, el("img", { src: `/page/${g.id}/0.jpg`, alt: "" })), g.short));
    cover.addEventListener("click", () => openGuideline(g.id));
    return cover;
  }));
  startScreen();
  startTour();
})();
