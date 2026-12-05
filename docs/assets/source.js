// Each "Source: ... · tests: ... · feature `x`" line under a heading becomes a small "Source"
// Git-icon dropdown right after that heading's title. The markdown keeps the plain line (docs.py checks its
// links, and it reads the same without JavaScript).
function sourceDropdowns() {
  for (const p of document.querySelectorAll(".md-content article > p")) {
    if (!p.textContent.startsWith("Source:")) continue;
    const heading = p.previousElementSibling;
    if (!heading || !/^H[12]$/.test(heading.tagName)) continue;
    const list = document.createElement("ul");
    let group = "";
    for (const node of p.childNodes) {
      if (node.nodeType === Node.TEXT_NODE) {
        const text = node.textContent;
        if (/tests:/.test(text)) group = "test";
        else if (/feature/.test(text)) group = "feature";
        continue;
      }
      const item = document.createElement("li");
      if (group) item.className = group;
      if (node.tagName === "CODE" && group === "feature") {
        item.append(node.cloneNode(true));
      } else if (node.tagName === "A") {
        item.append(node.cloneNode(true));
      } else continue;
      list.append(item);
    }
    const details = document.createElement("details");
    details.className = "kit-source";
    const summary = document.createElement("summary");
    summary.title = "Source on GitHub";
    summary.setAttribute("aria-label", "Source on GitHub");
    // The Git logo, as in the site header: Font Awesome Free 7.3.1 by @fontawesome - https://fontawesome.com License - https://fontawesome.com/license/free (Icons: CC BY 4.0, Fonts: SIL OFL 1.1, Code: MIT License) Copyright 2026 Fonticons, Inc.
    summary.innerHTML =
      '<svg aria-hidden="true" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 448 512"><path fill="currentColor" d="M439.6 236.1 244 40.5c-5.4-5.5-12.8-8.5-20.4-8.5s-15 3-20.4 8.4L162.5 81l51.5 51.5c27.1-9.1 52.7 16.8 43.4 43.7l49.7 49.7c34.2-11.8 61.2 31 35.5 56.7-26.5 26.5-70.2-2.9-56-37.3L240.3 199v121.9c25.3 12.5 22.3 41.8 9.1 55-6.4 6.4-15.2 10.1-24.3 10.1s-17.8-3.6-24.3-10.1c-17.6-17.6-11.1-46.9 11.2-56v-123c-20.8-8.5-24.6-30.7-18.6-45L142.6 101 8.5 235.1C3 240.6 0 247.9 0 255.5s3 15 8.5 20.4l195.6 195.7c5.4 5.4 12.7 8.4 20.4 8.4s15-3 20.4-8.4l194.7-194.7c5.4-5.4 8.4-12.8 8.4-20.4s-3-15-8.4-20.4"/></svg>';
    details.append(summary, list);
    const link = heading.querySelector(".headerlink");
    heading.insertBefore(details, link);
    p.remove();
  }
}

// The Elements page: an element's name opens its code in a dialog; ×, Escape or a click beside
// it closes it.
document.addEventListener("click", (e) => {
  const show = e.target.closest?.(".wa-docs-show");
  if (show) {
    show.parentElement.querySelector("dialog.wa-docs-dialog").showModal();
    return;
  }
  const dialog = e.target.closest?.("dialog.wa-docs-dialog");
  if (dialog && (e.target === dialog || e.target.closest(".wa-docs-close"))) dialog.close();
});

document.addEventListener("click", (e) => {
  for (const open of document.querySelectorAll("details.kit-source[open]")) {
    if (!open.contains(e.target)) open.open = false;
  }
});

// The rules between <!-- agents --> and <!-- /agents --> (the part tools/kit/AGENTS.md is
// generated from) fold into a closed "Implementation details" bar: people read the page above.
function agentRules() {
  const article = document.querySelector(".md-content article");
  if (!article) return;
  const walker = document.createTreeWalker(article, NodeFilter.SHOW_COMMENT);
  const starts = [];
  while (walker.nextNode()) {
    if (/^\s*agents\b/.test(walker.currentNode.data)) starts.push(walker.currentNode);
  }
  for (const start of starts) {
    const box = document.createElement("details");
    box.className = "note kit-agents";
    const summary = document.createElement("summary");
    summary.textContent = "Implementation details";
    box.append(summary);
    let node = start.nextSibling;
    while (node && !(node.nodeType === Node.COMMENT_NODE && /^\s*\/agents/.test(node.data))) {
      const next = node.nextSibling;
      box.append(node);
      node = next;
    }
    start.replaceWith(box);
  }
}

// Screenshots: small on the page, a click opens the picture at full size over it.
function zoomableShots() {
  for (const img of document.querySelectorAll(".md-content article p > img")) {
    if (img.classList.contains("kit-zoomable")) continue;
    img.classList.add("kit-zoomable");
    img.addEventListener("click", () => {
      const dialog = document.createElement("dialog");
      dialog.className = "kit-zoom";
      const big = document.createElement("img");
      big.src = img.src;
      big.alt = img.alt;
      const caption = document.createElement("p");
      caption.textContent = img.alt;
      dialog.append(big, caption);
      dialog.addEventListener("click", () => dialog.close());
      dialog.addEventListener("close", () => dialog.remove());
      document.body.append(dialog);
      dialog.showModal();
    });
  }
}

function enhance() {
  sourceDropdowns();
  agentRules();
  zoomableShots();
}

if (typeof document$ !== "undefined") document$.subscribe(enhance);
else document.addEventListener("DOMContentLoaded", enhance);
