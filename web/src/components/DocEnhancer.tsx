"use client";

import { useEffect } from "react";

/** Adds a copy button to every highlighted code block of the chapter (progressive enhancement). */
export function DocEnhancer() {
  useEffect(() => {
    const figures = document.querySelectorAll<HTMLElement>(".prose-doc figure[data-rehype-pretty-code-figure]");
    const added: HTMLButtonElement[] = [];
    figures.forEach((fig) => {
      if (fig.querySelector(".copy-code")) return;
      const button = document.createElement("button");
      button.type = "button";
      button.className = "copy-code";
      button.textContent = "کپی";
      button.setAttribute("aria-label", "کپی کد");
      button.addEventListener("click", async () => {
        const code = fig.querySelector("pre")?.innerText ?? "";
        try {
          await navigator.clipboard.writeText(code);
          button.textContent = "کپی شد";
        } catch {
          button.textContent = "کپی نشد";
        }
        window.setTimeout(() => (button.textContent = "کپی"), 1600);
      });
      fig.appendChild(button);
      added.push(button);
    });
    return () => added.forEach((b) => b.remove());
  }, []);
  return null;
}
