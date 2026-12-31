/* A short tour that runs on the real app. It plays when the app opens.
   The answers in it are real ones saved in tour.json, so the tour costs nothing and is the same every time. */

const TOUR = [
  { title: "Ask a question", text: "Type your own, or pick one from the list." },
  { title: "Read the answer", text: "It comes only from the five guidelines, never from the internet." },
  { title: "Check the source", text: "Click any yellow words. The guideline opens at the exact sentence they came from." },
  { title: "Check another fact", text: "Each yellow phrase has its own spot in the guideline." },
  { title: "See how strong the advice is", text: "The cards show the page and the grade. “Weak for” means the guideline suggests it. “Strong for” means it recommends it." },
  { title: "Ask a follow-up", text: "It remembers what you were asking about." },
  { title: "Watch the guideline change", text: "This answer comes from the kidney disease guideline, so that one opens instead." },
];

let touring = null;

async function startTour() {
  if (busy || touring) return;
  const t = touring = { stop: false, hurry: false, wakes: new Set(), light: {}, at: null };
  const make = (html) => {
    const box = document.createElement("div");
    box.innerHTML = html;
    return document.body.appendChild(box.firstElementChild);
  };
  const veil = make(`<svg class="veil" aria-hidden="true">
    <filter id="soft" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="4"/></filter>
    <mask id="holes" maskUnits="userSpaceOnUse" x="0" y="0" width="100%" height="100%"><rect width="100%" height="100%" fill="#fff"/>
      <rect class="a" rx="14" filter="url(#soft)"/><rect class="b" rx="8" filter="url(#soft)"/></mask>
    <g mask="url(#holes)"><rect class="left" height="100%"/><rect class="right" width="100%" height="100%"/></g></svg>`);
  const card = make(`<section class="tour" tabindex="-1" role="dialog" aria-modal="true" aria-labelledby="tour-title" aria-describedby="tour-text">
    <div aria-live="polite"><h2 id="tour-title"></h2><p id="tour-text"></p></div>
    <footer><span class="count"></span><button type="button" class="skip">Skip tour</button><button type="button" class="next"><span></span><i></i></button></footer></section>`);
  const pointer = make(`<svg class="pointer" viewBox="0 0 24 28" aria-hidden="true"><path d="M3 2v20l5.4-4.8L12 26l4-1.7-3.6-8.4H20z" fill="#10292a" stroke="#fff" stroke-width="1.8" stroke-linejoin="round"/></svg>`);
  const ripple = make(`<div class="ripple" aria-hidden="true"></div>`);
  const next = card.querySelector(".next"), sides = document.querySelectorAll(".chat, .viewer");

  // A chat already under way is put back afterwards.
  const chat = $("log").querySelector(".asked") && {
    nodes: [...$("log").childNodes], id: $("log").dataset.chat, scroll: $("log").scrollTop, previous,
  };
  const draft = $("question").value;

  const wake = () => { for (const w of t.wakes) w(); t.wakes.clear(); };
  const skip = () => { t.stop = true; wake(); };
  const onKey = (e) => { if (e.key === "Escape") skip(); };
  card.querySelector(".skip").addEventListener("click", skip);
  next.addEventListener("click", () => { t.hurry = true; wake(); });
  addEventListener("keydown", onKey);

  /** Wait, unless the person has pressed Next or Skip. */
  const beat = (ms) => new Promise((done) => {
    if (t.stop || t.hurry) return done();
    const id = setTimeout(done, ms);
    t.wakes.add(() => { clearTimeout(id); done(); });
  });
  /** Give time to read, shown as a line filling on the Next button. Pointing at the card pauses it. */
  const read = (ms) => new Promise((done) => {
    if (t.stop || t.hurry) return done();
    t.wakes.add(done);
    if (calm.matches || !ms) return; // wait for Next
    const line = next.querySelector("i").animate([{ transform: "scaleX(0)" }, { transform: "scaleX(1)" }], ms);
    if (card.matches(":hover")) line.pause();
    card.onmouseenter = () => line.pause();
    card.onmouseleave = () => line.play();
    line.onfinish = done;
    t.wakes.add(() => line.cancel());
  });
  const say = (n) => {
    t.hurry = false;
    t.wakes.clear();
    card.querySelector("h2").textContent = TOUR[n].title;
    card.querySelector("p").textContent = TOUR[n].text;
    card.querySelector(".count").textContent = `${n + 1} of ${TOUR.length}`;
    next.querySelector("span").textContent = n === TOUR.length - 1 ? "Start asking" : "Next";
    card.querySelector(".skip").hidden = n === TOUR.length - 1;
  };
  /** Glide the pointer to something and press it. */
  const press = async (node, act) => {
    if (!calm.matches && !t.stop && !t.hurry) {
      const r = node.getClientRects()[0], x = r.left + r.width * 0.6, y = r.top + r.height * 0.6;
      pointer.style.transform = `translate(${x - 4}px, ${y - 3}px)`;
      pointer.style.opacity = 1;
      await beat(850);
      ripple.animate([{ opacity: 1, transform: `translate(${x}px, ${y}px) scale(.2)` }, { opacity: 0, transform: `translate(${x}px, ${y}px) scale(1.3)` }], 500);
      await beat(140);
    }
    if (!t.stop) act();
    setTimeout(() => { pointer.style.opacity = 0; }, t.hurry ? 0 : 500);
  };
  const lit = (a, b) => { t.a = a; t.b = b; };

  startScreen();
  document.body.classList.remove("reading");
  $("question").value = "";
  pointer.style.transform = `translate(${innerWidth * 0.5}px, ${innerHeight * 0.6}px)`;
  for (const s of sides) s.inert = true;
  say(0);
  lit(() => [$("composer")]);
  follow(t, veil, card);
  requestAnimationFrame(() => veil.classList.add("show"));
  card.focus({ preventScroll: true });

  try {
    const [first, second] = await (await fetch("tour.json")).json();
    const last = (selector) => [...$("log").querySelectorAll(selector)].pop();
    const marks = () => document.querySelectorAll(".mark");

    /** Type a question into the real box, press Ask, and light up the first statement of the reply. */
    const askFor = async (turn, atPress) => {
      for (let n = 1; n <= turn.question.length; n++) {
        if (t.stop) return;
        $("question").value = turn.question.slice(0, calm.matches || t.hurry ? turn.question.length : n);
        resize();
        await beat(28);
      }
      await read(1800);
      let answered;
      await press($("composer").querySelector("button"), () => {
        atPress?.();
        answered = ask(turn.question, (async function* () {
          await beat(900);
          yield turn.steps[0];
          await beat(1400);
          yield turn.steps[1];
        })());
      });
      if (t.stop) return;
      lit(() => [last(".asked"), last(".waiting i") ?? last(".reply")?.firstChild]);
      await answered;
      t.hurry = false; // Next, pressed while waiting, brings up the answer rather than passing over it
      lit(() => [last(".reply").firstChild]);
    };
    /** Click a yellow phrase and light up the statement it is in and the sentence behind it. */
    const open = async (phrase, turn) => {
      document.body.classList.remove("reading"); // on a phone, go back to the chat first
      clearSource();
      lit(() => [phrase.closest("p")]);
      await beat(1000);
      await press(phrase, () => phrase.click());
      // A recommendation has its grade printed underneath, so make room for it.
      t.foot = turn.steps[1].result.points.flatMap((p) => p.segments).find((s) => s.link?.quote && phrase.title.includes(s.link.quote))?.link.grade ? 19 : 5;
      lit(() => [phrase.closest("p")], marks);
    };

    // 1. Ask a question
    await beat(1100);
    await askFor(first, () => say(1));
    if (t.stop) return;

    // 2. Read the answer
    await read(6000);
    if (t.stop) return;

    // 3 and 4. Check the source, then another
    const phrases = last(".reply").querySelectorAll(".cite");
    for (const n of [0, 1]) {
      say(2 + n);
      await open(phrases[n], first);
      await read(6500);
      if (t.stop) return;
    }

    // 5. The cards. The line drops back, and the grade stays lit on the page.
    say(4);
    document.body.classList.remove("reading");
    veil.classList.add("over");
    last(".sources").scrollIntoView({ block: "nearest" });
    lit(() => [...last(".sources").children], marks);
    await read(8000);
    if (t.stop) return;

    // 6. A follow-up
    say(5);
    lit(() => [$("composer")]);
    await beat(900);
    await askFor(second);
    if (t.stop) return;
    veil.classList.remove("over");
    await read(6000);
    if (t.stop) return;

    // 7. The other guideline
    say(6);
    await open(last(".reply").querySelector(".cite"), second);
    if (!t.hurry) await read(0);
  } catch (e) {
    console.error("The tour stopped early", e);
  } finally {
    t.stop = true;
    wake();
    removeEventListener("keydown", onKey);
    for (const s of sides) s.inert = false;
    for (const n of [card, pointer, ripple]) n.remove();
    veil.classList.remove("show");
    setTimeout(() => veil.remove(), 500);
    document.body.classList.remove("reading");
    startScreen();
    if (chat) {
      $("log").replaceChildren(...chat.nodes);
      $("log").dataset.chat = chat.id;
      $("log").scrollTop = chat.scroll;
      previous = chat.previous;
      $("restart").hidden = false;
    }
    $("question").value = draft;
    resize();
    if (wide.matches) $("question").focus();
    touring = null;
  }
}

/** Each frame, keep the clear areas and the card beside whatever is being explained, even as it scrolls. */
function follow(t, veil, card) {
  const around = (nodes, l, u, r, d) => {
    const rects = [...(nodes ?? [])].filter(Boolean).flatMap((n) => [...n.getClientRects()]);
    if (!rects.length) return null;
    const clip = nodes[0].closest("#log, #pages")?.getBoundingClientRect() ?? { top: 0, bottom: innerHeight };
    const left = Math.min(...rects.map((x) => x.left)), right = Math.max(...rects.map((x) => x.right));
    const top = Math.max(clip.top, Math.min(...rects.map((x) => x.top)));
    const bottom = Math.min(clip.bottom, Math.max(...rects.map((x) => x.bottom)));
    return bottom > top ? [left - l, top - u, right - left + l + r, bottom - top + u + d] : null;
  };
  const set = (node, name, value) => { if (node.getAttribute(name) !== value) node.setAttribute(name, value); };
  let last = performance.now();
  requestAnimationFrame(function step(now) {
    if (t.stop) return; // the tour is over and the screen it was following has gone
    const ease = calm.matches ? 1 : 1 - Math.exp(-(now - last) / 130);
    last = now;
    const split = document.querySelector(".viewer").getBoundingClientRect(), chat = document.querySelector(".chat").getBoundingClientRect();
    set(veil.querySelector(".left"), "width", `${chat.width}`);
    set(veil.querySelector(".right"), "x", `${split.width ? split.left : innerWidth}`);
    // The clear area on the page takes in the recommendation's number and its strength.
    const goal = { a: t.a && around(t.a(), 14, 8, 14, 10), b: t.b && around(t.b(), 34, 5, 14, t.foot) };
    for (const k of ["a", "b"]) {
      const l = t.light[k] ??= { o: 0, at: null }, g = goal[k], hole = veil.querySelector(`.${k}`);
      if (g) l.at = l.at && l.o > 0.05 ? l.at.map((v, n) => v + (g[n] - v) * ease) : g;
      l.o += ((g ? 1 : 0) - l.o) * ease;
      if (!l.at) continue;
      ["x", "y", "width", "height"].forEach((name, n) => set(hole, name, l.at[n].toFixed(1)));
      set(hole, "fill-opacity", l.o.toFixed(2));
    }
    const { offsetWidth: w, offsetHeight: h } = card, by = goal.b ?? goal.a;
    if (by && !t.stop) {
      const under = by[1] + by[3] + 20, fits = under + h + 12 < innerHeight;
      const x = !wide.matches ? 12 : goal.b ? Math.max(by[0], split.left + 28) : split.left + 28;
      const y = goal.b || !wide.matches ? (fits ? under : by[1] - h - 20) : by[1];
      const to = [Math.min(x, innerWidth - w - 12), Math.max(12, Math.min(y, innerHeight - h - 20))];
      t.at = t.at ? t.at.map((v, n) => v + (to[n] - v) * ease) : to;
      card.style.transform = `translate(${t.at[0].toFixed(1)}px, ${t.at[1].toFixed(1)}px)`;
    }
    requestAnimationFrame(step);
  });
}
