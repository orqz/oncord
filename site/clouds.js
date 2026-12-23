// The menu and the clouds of every page.
(() => {
  const menu = document.getElementById("menu"), nav = document.getElementById("nav");
  const open = (on) => { nav.classList.toggle("open", on); menu.setAttribute("aria-expanded", on); };
  menu.addEventListener("click", () => open(!nav.classList.contains("open")));
  document.addEventListener("click", (e) => { if (!e.target.closest(".top")) open(false); });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && nav.classList.contains("open")) { open(false); menu.focus(); }
  });
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const moods = ["wave", "cool", "vibe", "love", "lol", "party", "sleep", "nom", "wink", "hype", "dance", "bruh"];
  const folder = new URL("assets/bunnies/", document.currentScript.src).href;
  const file = (mood) => `${folder}${mood}.webp`;
  // the clouds slide along as you scroll; the bunnies come up at the very end
  const clouds = document.getElementById("clouds");
  const slide = () => {
    const left = document.documentElement.scrollHeight - innerHeight - scrollY;
    clouds.classList.toggle("end-of-page", left < 8);
    if (still) return;
    clouds.querySelector(".back").style.marginLeft = `${-(scrollY * 0.25) % 720}px`;
    clouds.querySelector(".front").style.marginLeft = `${-(scrollY * 0.5) % 720}px`;
  };
  addEventListener("scroll", slide, { passive: true });
  addEventListener("resize", slide);
  slide();
  // every few seconds one bunny ducks into the clouds and another one comes up
  let turn = 0;
  const swap = async () => {
    const row = clouds.querySelector(".bunnies");
    if (document.hidden || getComputedStyle(row).transform !== "none") return;
    const all = [...row.querySelectorAll("img")], one = all[turn++ % all.length];
    const shown = [...all, document.getElementById("bunny")].filter(Boolean);
    const free = moods.filter((mood) => !shown.some((img) => img.src.endsWith(file(mood))));
    const next = new Image();
    next.src = file(free[Math.floor(Math.random() * free.length)]);
    try { await next.decode(); } catch { return; }
    one.parentElement.classList.add("down");
    setTimeout(() => { one.src = next.src; one.parentElement.classList.remove("down"); }, 450);
  };
  if (!still) setInterval(swap, 2500);
})();
