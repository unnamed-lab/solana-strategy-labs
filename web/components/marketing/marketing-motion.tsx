"use client";

import { useEffect } from "react";
import { usePathname } from "next/navigation";

import { formatPercent, formatUsd } from "@/lib/format";

export function MarketingMotion(): null {
  const pathname = usePathname();

  useEffect(() => {
    const root = document.querySelector<HTMLElement>(".marketing");
    if (root === null) return;
    const media = window.matchMedia("(prefers-reduced-motion: reduce)");
    let disposed = false;
    let generation = 0;
    let revert: (() => void) | undefined;
    const restoreCounts = (): void => {
      root!.querySelectorAll<HTMLElement>("[data-count-up]").forEach((element) => {
        if (element.dataset.countFinal !== undefined) element.textContent = element.dataset.countFinal;
        delete element.dataset.countAnimated;
      });
    };

    async function configure(): Promise<void> {
      const current = ++generation;
      revert?.();
      revert = undefined;
      restoreCounts();
      const reduced = media.matches || document.documentElement.classList.contains("reduce-motion");
      root!.dataset.motion = reduced ? "reduced" : "loading";
      if (reduced || disposed) return;

      try {
        const [{ gsap }, { ScrollTrigger }] = await Promise.all([import("gsap"), import("gsap/ScrollTrigger")]);
        if (disposed || current !== generation) return;
        gsap.registerPlugin(ScrollTrigger);
        const context = gsap.context(() => {
          const hero = root!.querySelector(".m-hero-copy, .m-page-hero .m-wrap");
          if (hero !== null) {
            const intro = gsap.timeline({ defaults: { ease: "power3.out" } });
            intro.fromTo(hero.children, { y: 16, autoAlpha: 0 }, {
              y: 0, autoAlpha: 1, duration: 0.7, stagger: 0.09, clearProps: "transform,opacity,visibility",
            });
          }
          const product = root!.querySelector(".m-hero [data-testid='product-preview']");
          if (product !== null) gsap.fromTo(product, { y: 18, autoAlpha: 0 }, {
            y: 0, autoAlpha: 1, duration: 0.85, delay: 0.1, ease: "power3.out", clearProps: "transform,opacity,visibility",
          });
          const workflow = root!.querySelector(".m-workflow");
          const track = root!.querySelector(".m-workflow-progress");
          if (workflow !== null && track !== null) gsap.fromTo(track,
            { scaleX: 0, transformOrigin: "left center" },
            { scaleX: 1, ease: "none", scrollTrigger: { trigger: workflow, start: "top 82%", end: "bottom 35%", scrub: 0.4 } });

          root!.querySelectorAll<SVGPathElement>("[data-market-ridge-path]").forEach((ridge) => {
            gsap.fromTo(ridge, { strokeDasharray: "1 1", strokeDashoffset: 1 }, {
              strokeDashoffset: 0,
              duration: 1.15,
              ease: "power2.out",
              clearProps: "strokeDasharray,strokeDashoffset",
              scrollTrigger: { trigger: ridge, start: "top 84%", once: true },
            });
          });
        }, root!);

        const observedCharts = new WeakSet<HTMLElement>();
        const observedCounts = new WeakSet<HTMLElement>();
        const frameRequests = new Set<number>();
        const chartObserver = new IntersectionObserver((entries) => {
          for (const entry of entries) {
            if (!entry.isIntersecting || !(entry.target instanceof HTMLElement)) continue;
            const chart = entry.target;
            chartObserver.unobserve(chart);
            const firstFrame = requestAnimationFrame(() => {
              const secondFrame = requestAnimationFrame(() => {
                frameRequests.delete(firstFrame);
                frameRequests.delete(secondFrame);
                if (disposed || reduced) return;
                chart.dataset.chartRevealed = "true";
                context.add(() => gsap.fromTo(chart,
                  { clipPath: "inset(0 100% 0 0)" },
                  { clipPath: "inset(0 0 0 0)", duration: 0.82, ease: "power3.out", clearProps: "clipPath" },
                ));
              });
              frameRequests.add(secondFrame);
            });
            frameRequests.add(firstFrame);
          }
        }, { threshold: 0.15 });
        const numberObserver = new IntersectionObserver((entries) => {
          for (const entry of entries) {
            if (!entry.isIntersecting || !(entry.target instanceof HTMLElement)) continue;
            const element = entry.target;
            numberObserver.unobserve(element);
            if (element.dataset.countAnimated === "true") continue;
            const target = Number(element.dataset.countValue);
            const kind = element.dataset.countFormat;
            if (!Number.isFinite(target) || (kind !== "usd" && kind !== "percent" && kind !== "drawdown")) continue;
            element.dataset.countAnimated = "true";
            const value = { current: 0 };
            context.add(() => gsap.to(value, {
              current: target,
              duration: 0.95,
              ease: "power2.out",
              onUpdate: () => { element.textContent = kind === "usd" ? formatUsd(value.current) : formatPercent(value.current); },
              onComplete: () => { element.textContent = element.dataset.countFinal ?? element.textContent; },
            }));
          }
        }, { threshold: 0.4 });

        const observeChart = (element: Element): void => {
          if (!(element instanceof HTMLElement) || !element.matches(".m-chart-shell[data-chart-reveal]")) return;
          if (observedCharts.has(element)) return;
          observedCharts.add(element);
          chartObserver.observe(element);
        };
        const scan = (element: Element): void => {
          if (!(element instanceof HTMLElement)) return;
          observeChart(element);
          element.querySelectorAll(".m-chart-shell[data-chart-reveal]").forEach(observeChart);
          element.querySelectorAll<HTMLElement>("[data-count-up]").forEach((count) => {
            if (observedCounts.has(count)) return;
            observedCounts.add(count);
            numberObserver.observe(count);
          });
        };
        scan(root!);
        const mutations = new MutationObserver((records) => records.forEach((record) => record.addedNodes.forEach((node) => {
          if (node instanceof Element) scan(node);
        })));
        mutations.observe(root!, { childList: true, subtree: true });
        revert = () => {
          mutations.disconnect();
          chartObserver.disconnect();
          numberObserver.disconnect();
          frameRequests.forEach(cancelAnimationFrame);
          frameRequests.clear();
          context.revert();
          restoreCounts();
        };
        root!.dataset.motion = "ready";
      } catch {
        // Animation is progressive enhancement. Failed loading must not hide
        // copy, block navigation, or replace the deterministic replay controls.
        root!.dataset.motion = "unavailable";
      }
    }

    const update = (): void => { void configure(); };
    update();
    media.addEventListener("change", update);
    const preference = new MutationObserver(update);
    preference.observe(document.documentElement, { attributes: true, attributeFilter: ["class"] });
    return () => {
      disposed = true;
      generation += 1;
      media.removeEventListener("change", update);
      preference.disconnect();
      revert?.();
    };
  }, [pathname]);

  return null;
}
